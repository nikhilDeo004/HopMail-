from urllib.parse import urlencode

import requests
from cryptography.fernet import Fernet, InvalidToken
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import RedirectResponse
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import require_role
from app.db.session import get_db
from app.models.client import AccessRequest, Client, Department
from app.models.user import User

import json

from app.services.audit_service import audit

router = APIRouter(prefix="/oauth", tags=["oauth"])

GOOGLE_AUTHORIZE_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_SCOPES = (
    "https://www.googleapis.com/auth/gmail.modify "
    "https://www.googleapis.com/auth/gmail.send"
)


# A new client connects Gmail during setup, before the Admin approves it
# (approval requires a connected mailbox). The worker only polls Active
# clients, so connecting early does not start reading mail.
CONNECTABLE_STATUSES = ("Pending", "Active", "Denied")


def _state_serializer():
    return URLSafeTimedSerializer(settings.SECRET_KEY, salt="google-oauth-state")


def _frontend_result(result: str, client: Client | None = None, db: Session | None = None):
    # Active clients return to Settings. Clients that already sent their
    # setup request return to the status page; others return to setup.
    page = "/client/settings"
    if client is not None and client.status != "Active":
        submitted = db is not None and db.scalar(
            select(AccessRequest.id)
            .where(
                AccessRequest.client_id == client.id,
                AccessRequest.status == "Pending",
            )
            .limit(1)
        )
        page = "/status" if submitted else "/client/setup"
    return RedirectResponse(
        f"{settings.FRONTEND_URL}{page}?gmail={result}",
        status_code=303,
    )


def _department_frontend_result(result: str):
    return RedirectResponse(
        f"{settings.FRONTEND_URL}/department/settings?gmail={result}",
        status_code=303,
    )


def _fernet():
    if not settings.FERNET_KEY:
        raise HTTPException(status_code=503, detail="FERNET_KEY is not configured")
    try:
        return Fernet(settings.FERNET_KEY.encode())
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=503, detail="FERNET_KEY is invalid") from exc


@router.get("/google/start")
def google_start(
    user: User = Depends(require_role("ClientHead")),
    db: Session = Depends(get_db),
):
    if not settings.GOOGLE_CLIENT_ID or not settings.GOOGLE_CLIENT_SECRET:
        raise HTTPException(
            status_code=503,
            detail="Google OAuth credentials are not configured",
        )

    if not user.client_id:
        raise HTTPException(status_code=400, detail="Your account has no client")

    client = db.query(Client).filter(Client.id == user.client_id).one_or_none()
    if client is None:
        raise HTTPException(status_code=404, detail="Client not found")
    if client.status not in CONNECTABLE_STATUSES:
        raise HTTPException(status_code=403, detail="Client access is not active")
    if client.head_user_id is not None and client.head_user_id != user.id:
        raise HTTPException(status_code=403, detail="Only the client head can connect Gmail")

    state = _state_serializer().dumps(
        {"user_id": user.id, "client_id": client.id}
    )

    params = {
        "client_id": settings.GOOGLE_CLIENT_ID,
        "redirect_uri": settings.GOOGLE_REDIRECT_URI,
        "response_type": "code",
        "scope": GOOGLE_SCOPES,
        "access_type": "offline",
        "prompt": "consent",
        "include_granted_scopes": "true",
        "state": state,
    }

    return {"authorization_url": f"{GOOGLE_AUTHORIZE_URL}?{urlencode(params)}"}


@router.get("/google/callback")
def google_callback(
    code: str | None = Query(default=None),
    state: str | None = Query(default=None),
    error: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    if not state:
        return _frontend_result("error")

    try:
        state_data = _state_serializer().loads(state, max_age=600)
        user_id = int(state_data["user_id"])
    except (BadSignature, SignatureExpired, KeyError, TypeError, ValueError):
        return _frontend_result("error")

    if state_data.get("department_gmail") is True:
        if error or not code:
            return _department_frontend_result("error")
        return _department_google_callback(user_id, code, db)
    if error or not code:
        return _frontend_result("error")
    try:
        client_id = int(state_data["client_id"])
    except (KeyError, TypeError, ValueError):
        return _frontend_result("error")

    client = db.get(Client, client_id)
    if client is None or client.status not in CONNECTABLE_STATUSES:
        return _frontend_result("error", client, db)

    oauth_user = db.get(User, user_id)
    if (
        oauth_user is None
        or not oauth_user.is_active
        or not oauth_user.is_verified
        or oauth_user.role != "ClientHead"
        or oauth_user.client_id != client.id
    ):
        return _frontend_result("error", client, db)

    if client.head_user_id is not None and client.head_user_id != oauth_user.id:
        return _frontend_result("error", client, db)

    if not settings.GOOGLE_CLIENT_ID or not settings.GOOGLE_CLIENT_SECRET:
        return _frontend_result("error", client, db)

    try:
        token_response = requests.post(
            GOOGLE_TOKEN_URL,
            data={
                "code": code,
                "client_id": settings.GOOGLE_CLIENT_ID,
                "client_secret": settings.GOOGLE_CLIENT_SECRET,
                "redirect_uri": settings.GOOGLE_REDIRECT_URI,
                "grant_type": "authorization_code",
            },
            timeout=20,
        )
        token_response.raise_for_status()
        credentials = token_response.json()
    except (requests.RequestException, ValueError):
        return _frontend_result("error", client, db)

    if not credentials.get("access_token"):
        return _frontend_result("error", client, db)

    # Google may omit refresh_token when this account has granted access before.
    # Keep the previously stored refresh token if one exists.
    if not credentials.get("refresh_token") and client.mail_token_enc:
        try:
            old_credentials = _fernet().decrypt(
                client.mail_token_enc.encode()
            ).decode()
            old_refresh_token = json.loads(old_credentials).get("refresh_token")
            if old_refresh_token:
                credentials["refresh_token"] = old_refresh_token
        except (InvalidToken, UnicodeDecodeError, ValueError, HTTPException):
            pass

    if not credentials.get("refresh_token"):
        return _frontend_result("error", client, db)

    encrypted_credentials = _fernet().encrypt(
        json.dumps(credentials).encode()
    ).decode()

    client.mail_provider = "gmail_oauth"
    client.mail_token_enc = encrypted_credentials
    client.gmail_history_id = None
    client.last_error = None

    try:
        db.commit()
    except Exception:
        db.rollback()
        return _frontend_result("error", client, db)

    return _frontend_result("connected", client, db)


def _department_google_callback(user_id: int, code: str, db: Session):
    user = db.get(User, user_id)
    department = db.get(Department, user.department_id) if user and user.department_id else None
    if (
        user is None
        or not user.is_active
        or not user.is_verified
        or user.role != "DeptHead"
        or department is None
        or department.head_user_id != user.id
    ):
        return _department_frontend_result("error")
    try:
        token_response = requests.post(
            GOOGLE_TOKEN_URL,
            data={
                "code": code,
                "client_id": settings.GOOGLE_CLIENT_ID,
                "client_secret": settings.GOOGLE_CLIENT_SECRET,
                "redirect_uri": settings.GOOGLE_REDIRECT_URI,
                "grant_type": "authorization_code",
            },
            timeout=20,
        )
        token_response.raise_for_status()
        credentials = token_response.json()
        if not credentials.get("access_token"):
            return _department_frontend_result("error")
        if not credentials.get("refresh_token") and user.gmail_token_enc:
            try:
                previous = json.loads(
                    _fernet().decrypt(user.gmail_token_enc.encode()).decode()
                )
                credentials["refresh_token"] = previous.get("refresh_token")
            except (InvalidToken, UnicodeDecodeError, ValueError, HTTPException):
                pass
        identity_response = requests.get(
            "https://www.googleapis.com/oauth2/v2/userinfo",
            headers={"Authorization": f"Bearer {credentials['access_token']}"},
            timeout=10,
        )
        identity_response.raise_for_status()
        identity = identity_response.json()
        google_email = identity.get("email", "").strip().casefold()
    except (requests.RequestException, ValueError):
        return _department_frontend_result("error")

    if (
        not credentials.get("refresh_token")
        or identity.get("verified_email") is not True
        or google_email != department.dept_mail.strip().casefold()
        or "https://www.googleapis.com/auth/gmail.modify"
        not in credentials.get("scope", "").split()
    ):
        return _department_frontend_result("error")
    user.gmail_token_enc = _fernet().encrypt(json.dumps(credentials).encode()).decode()
    db.commit()
    return _department_frontend_result("connected")

@router.post("/google/disconnect")
def google_disconnect(
    user: User = Depends(require_role("ClientHead")),
    db: Session = Depends(get_db),
):
    if not user.client_id:
        raise HTTPException(status_code=400, detail="Your account has no client")

    client = db.get(Client, user.client_id)
    if client is None:
        raise HTTPException(status_code=404, detail="Client not found")

    if client.head_user_id is not None and client.head_user_id != user.id:
        raise HTTPException(
            status_code=403,
            detail="Only the client head can disconnect Gmail",
        )

    if client.mail_provider != "gmail_oauth" or not client.mail_token_enc:
        raise HTTPException(status_code=409, detail="Gmail is not connected")

    credentials = {}
    try:
        decrypted = _fernet().decrypt(client.mail_token_enc.encode()).decode()
        parsed = json.loads(decrypted)
        if isinstance(parsed, dict):
            credentials = parsed
    except (InvalidToken, UnicodeDecodeError, ValueError, HTTPException):
        # Clear local credentials even if they can no longer be decrypted.
        pass

    token_to_revoke = (
        credentials.get("refresh_token") or credentials.get("access_token")
    )

    # Remove local access first so the worker stops using the mailbox.
    client.mail_provider = None
    client.mail_token_enc = None
    client.gmail_history_id = None
    client.last_error = None
    db.commit()

    google_revoked = False
    if token_to_revoke:
        try:
            response = requests.post(
                "https://oauth2.googleapis.com/revoke",
                params={"token": token_to_revoke},
                headers={"Content-Type": "application/x-www-form-urlencoded"},
                timeout=10,
            )
            google_revoked = response.status_code == 200
        except requests.RequestException:
            # Local access is already disconnected; Google revocation can be retried manually.
            pass

    audit(
        db,
        user.id,
        "gmail.disconnect",
        client.id,
        "clients",
        client.id,
        old={"mail_provider": "gmail_oauth"},
        new={"mail_provider": None},
    )

    return {
        "connected": False,
        "google_access_revoked": google_revoked,
    }


@router.get("/department/google/status")
def department_google_status(
    user: User = Depends(require_role("DeptHead")),
):
    can_manage_mail = False
    if user.gmail_token_enc:
        try:
            credentials = json.loads(
                _fernet().decrypt(user.gmail_token_enc.encode()).decode()
            )
            can_manage_mail = (
                "https://www.googleapis.com/auth/gmail.modify"
                in credentials.get("scope", "").split()
            )
        except (InvalidToken, UnicodeDecodeError, ValueError, HTTPException):
            pass
    return {
        "connected": bool(user.gmail_token_enc),
        "can_manage_mail": can_manage_mail,
    }


@router.get("/department/google/start")
def department_google_start(
    user: User = Depends(require_role("DeptHead")),
    db: Session = Depends(get_db),
):
    if not settings.GOOGLE_CLIENT_ID or not settings.GOOGLE_CLIENT_SECRET:
        raise HTTPException(status_code=503, detail="Google OAuth credentials are not configured")
    department = db.get(Department, user.department_id) if user.department_id else None
    if department is None or department.head_user_id != user.id:
        raise HTTPException(status_code=403, detail="Department access is not active")
    state = _state_serializer().dumps({"user_id": user.id, "department_gmail": True})
    params = {
        "client_id": settings.GOOGLE_CLIENT_ID,
        "redirect_uri": settings.GOOGLE_REDIRECT_URI,
        "response_type": "code",
        "scope": "openid email https://www.googleapis.com/auth/gmail.modify",
        "access_type": "offline",
        "prompt": "consent",
        "include_granted_scopes": "true",
        "state": state,
    }
    return {"authorization_url": f"{GOOGLE_AUTHORIZE_URL}?{urlencode(params)}"}


@router.post("/department/google/disconnect")
def department_google_disconnect(
    user: User = Depends(require_role("DeptHead")),
    db: Session = Depends(get_db),
):
    if not user.gmail_token_enc:
        raise HTTPException(status_code=409, detail="Department Gmail is not connected")
    credentials = {}
    try:
        credentials = json.loads(_fernet().decrypt(user.gmail_token_enc.encode()).decode())
    except (InvalidToken, UnicodeDecodeError, ValueError, HTTPException):
        pass
    token = credentials.get("refresh_token") or credentials.get("access_token")
    user.gmail_token_enc = None
    db.commit()
    revoked = False
    if token:
        try:
            response = requests.post(
                "https://oauth2.googleapis.com/revoke",
                params={"token": token},
                headers={"Content-Type": "application/x-www-form-urlencoded"},
                timeout=10,
            )
            revoked = response.status_code == 200
        except requests.RequestException:
            pass
    return {"connected": False, "google_access_revoked": revoked}

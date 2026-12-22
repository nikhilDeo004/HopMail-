"""Read only Gmail lookups for a Department Head's connected mailbox."""

import json
from datetime import datetime, timezone

from cryptography.fernet import Fernet
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.user import User

GMAIL_MODIFY_SCOPE = "https://www.googleapis.com/auth/gmail.modify"


def _credentials(db: Session, user: User) -> Credentials:
    if not user.gmail_token_enc:
        raise HTTPException(409, "Connect your Department Gmail account in Settings first")
    if not settings.FERNET_KEY or not settings.GOOGLE_CLIENT_ID or not settings.GOOGLE_CLIENT_SECRET:
        raise HTTPException(503, "Google OAuth is not configured")
    try:
        payload = json.loads(
            Fernet(settings.FERNET_KEY.encode())
            .decrypt(user.gmail_token_enc.encode())
            .decode()
        )
    except Exception as exc:
        raise HTTPException(503, "Stored Department Gmail credentials cannot be read") from exc

    expiry = None
    if payload.get("expires_at"):
        expiry = datetime.fromtimestamp(float(payload["expires_at"]), tz=timezone.utc)
    credentials = Credentials(
        token=payload.get("access_token"),
        refresh_token=payload.get("refresh_token"),
        token_uri="https://oauth2.googleapis.com/token",
        client_id=settings.GOOGLE_CLIENT_ID,
        client_secret=settings.GOOGLE_CLIENT_SECRET,
        scopes=[GMAIL_MODIFY_SCOPE],
        expiry=expiry,
    )
    if not credentials.refresh_token:
        raise HTTPException(503, "Department Gmail authorization has no refresh token")
    if credentials.expired:
        try:
            credentials.refresh(Request())
        except Exception as exc:
            raise HTTPException(503, "Could not refresh Department Gmail authorization") from exc
        payload["access_token"] = credentials.token
        payload["refresh_token"] = credentials.refresh_token or payload["refresh_token"]
        if credentials.expiry:
            payload["expires_at"] = credentials.expiry.timestamp()
        user.gmail_token_enc = Fernet(settings.FERNET_KEY.encode()).encrypt(
            json.dumps(payload).encode()
        ).decode()
        db.commit()
    return credentials


def _find_message(db: Session, user: User, rfc_message_id: str) -> dict | None:
    credentials = _credentials(db, user)
    service = build("gmail", "v1", credentials=credentials, cache_discovery=False)
    result = (
        service.users()
        .messages()
        .list(
            userId="me",
            q=f"in:anywhere rfc822msgid:{rfc_message_id.strip('<>')}",
            maxResults=2,
        )
        .execute()
    )
    messages = result.get("messages") or []
    return messages[0] if messages else None


def find_thread_id(db: Session, user: User, rfc_message_id: str) -> str | None:
    message = _find_message(db, user, rfc_message_id)
    return (message.get("threadId") or message.get("id")) if message else None


def move_message_to_inbox(db: Session, user: User, rfc_message_id: str) -> bool:
    """Remove a forwarded copy from Spam and add it to Inbox, if necessary."""
    message = _find_message(db, user, rfc_message_id)
    if not message:
        return False
    if "SPAM" not in (message.get("labelIds") or []):
        return False

    credentials = _credentials(db, user)
    service = build("gmail", "v1", credentials=credentials, cache_discovery=False)
    try:
        service.users().messages().modify(
            userId="me",
            id=message["id"],
            body={"addLabelIds": ["INBOX"], "removeLabelIds": ["SPAM"]},
        ).execute()
    except HttpError:
        # This may happen until a Department Head reconnects with the expanded
        # Gmail modify permission. Opening the mail still works from its label.
        return False
    return True

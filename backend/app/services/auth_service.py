from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core import security as sec
from app.core.config import settings
from app.db.types import utcnow
from app.models.client import AccessRequest, Client, Department
from app.models.user import PasswordResetToken, RefreshToken, User
from app.schemas.auth import UserOut

from app.services.audit_service import audit
from app.services.settings_service import get_setting

MAX_FAILED = 5
LOCK_MINUTES = 15


def get_user_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email.lower()))


def create_client_head(
    db: Session, name: str, company_name: str, email: str, password: str
) -> User:
    email = email.lower()
    if get_user_by_email(db, email) or db.scalar(
        select(Client.id).where(Client.main_mail == email)
    ):
        raise HTTPException(409, "Email already registered")

    client = Client(
        company_name=company_name.strip(),
        main_mail=email,
        status="Pending",
    )
    db.add(client)
    db.flush()

    user = User(
        name=name.strip(),
        email=email,
        password_hash=sec.hash_password(password),
        role="ClientHead",
        client_id=client.id,
    )
    db.add(user)
    db.flush()
    client.head_user_id = user.id
    db.commit()
    db.refresh(user)
    return user


def client_status(db: Session, user: User) -> str | None:
    """Admin: None. Others: SetupRequired, Pending, Active, Denied or Suspended."""
    if user.role == "Admin" or not user.client_id:
        return None

    client = db.get(Client, user.client_id)
    if client.status == "Pending":
        has_request = db.scalar(
            select(AccessRequest.id)
            .where(AccessRequest.client_id == client.id)
            .limit(1)
        )
        return "Pending" if has_request else "SetupRequired"
    return client.status


def user_out(db: Session, user: User) -> UserOut:
    company = db.get(Client, user.client_id).company_name if user.client_id else None
    dept = db.get(Department, user.department_id).name if user.department_id else None
    return UserOut(
        id=user.id,
        name=user.name,
        email=user.email,
        role=user.role,
        client_id=user.client_id,
        department_id=user.department_id,
        company_name=company,
        department_name=dept,
        client_status=client_status(db, user),
        tutorial_seen=user.tutorial_seen,
        theme_preference=user.theme_preference or "company",
        company_theme_default=get_setting(db, "company_theme_default"),
    )


def authenticate(db: Session, email: str, password: str) -> User:
    user = get_user_by_email(db, email)
    if not user:
        raise HTTPException(401, "Wrong email or password")
    if user.locked_until and user.locked_until > utcnow():
        raise HTTPException(429, "Too many wrong passwords. Try again in a few minutes.")
    if not sec.verify_password(password, user.password_hash):
        user.failed_logins += 1
        if user.failed_logins >= MAX_FAILED:
            user.locked_until = utcnow() + timedelta(minutes=LOCK_MINUTES)
            user.failed_logins = 0
        db.commit()
        raise HTTPException(401, "Wrong email or password")
    if not user.is_verified:
        raise HTTPException(403, "Please verify your email first")
    if not user.is_active:
        raise HTTPException(
            403, "Your account is deactivated. Contact your company head."
        )

    user.failed_logins = 0
    user.locked_until = None
    user.last_login_at = utcnow()
    db.commit()
    return user


def issue_tokens(
    db: Session,
    user: User,
    user_agent: str | None = None,
    ip: str | None = None,
) -> dict:
    raw = sec.new_token()
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=sec.sha256(raw),
            user_agent=(user_agent or "")[:255],
            ip_address=ip,
            expires_at=utcnow() + timedelta(days=settings.REFRESH_TOKEN_DAYS),
        )
    )
    db.commit()
    return {
        "access_token": sec.create_access_token(user),
        "refresh_token": raw,
        "token_type": "bearer",
        "user": user_out(db, user),
    }


def rotate_refresh(
    db: Session,
    raw: str,
    user_agent: str | None = None,
    ip: str | None = None,
) -> dict:
    row = db.scalar(
        select(RefreshToken).where(
            RefreshToken.token_hash == sec.sha256(raw)
        )
    )
    if not row or row.revoked_at or row.expires_at < utcnow():
        raise HTTPException(401, "Session expired. Please sign in again.")

    user = db.get(User, row.user_id)
    if not user or not user.is_active:
        raise HTTPException(401, "Account not available")

    row.revoked_at = utcnow()
    db.commit()
    return issue_tokens(db, user, user_agent, ip)


def revoke_refresh(db: Session, raw: str | None) -> None:
    if not raw:
        return
    db.execute(
        update(RefreshToken)
        .where(
            RefreshToken.token_hash == sec.sha256(raw),
            RefreshToken.revoked_at.is_(None),
        )
        .values(revoked_at=utcnow())
    )
    db.commit()


def _revoke_all_refresh_without_commit(db: Session, user_id: int) -> None:
    db.execute(
        update(RefreshToken)
        .where(
            RefreshToken.user_id == user_id,
            RefreshToken.revoked_at.is_(None),
        )
        .values(revoked_at=utcnow())
    )


def revoke_all_refresh(db: Session, user_id: int) -> None:
    _revoke_all_refresh_without_commit(db, user_id)
    db.commit()


def _expire_reset_links_without_commit(db: Session, user_id: int) -> None:
    """Cancel every unused reset link: once the password changes, old links must not work."""
    db.execute(
        update(PasswordResetToken)
        .where(
            PasswordResetToken.user_id == user_id,
            PasswordResetToken.used_at.is_(None),
        )
        .values(used_at=utcnow())
    )


def create_reset_token(db: Session, user: User) -> str:
    raw = sec.new_token()
    db.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=sec.sha256(raw),
            expires_at=utcnow() + timedelta(minutes=30),
        )
    )
    db.commit()
    return raw


def reset_password(db: Session, raw: str, new_password: str) -> None:
    row = db.scalar(
        select(PasswordResetToken).where(
            PasswordResetToken.token_hash == sec.sha256(raw)
        )
    )
    if not row or row.used_at or row.expires_at < utcnow():
        raise HTTPException(400, "Reset link is invalid or expired")

    user = db.get(User, row.user_id)
    if not user:
        raise HTTPException(400, "Reset link is invalid or expired")

    user.password_hash = sec.hash_password(new_password)
    user.failed_logins = 0
    user.locked_until = None
    row.used_at = utcnow()

    _expire_reset_links_without_commit(db, user.id)
    _revoke_all_refresh_without_commit(db, user.id)
    audit(
        db,
        user.id,
        "auth.password_reset",
        user.client_id,
        "users",
        user.id,
    )


def change_password(db: Session, user: User, old: str, new: str) -> None:
    if not sec.verify_password(old, user.password_hash):
        raise HTTPException(400, "Old password is wrong")

    user.password_hash = sec.hash_password(new)
    user.failed_logins = 0
    user.locked_until = None

    _expire_reset_links_without_commit(db, user.id)
    _revoke_all_refresh_without_commit(db, user.id)
    audit(
        db,
        user.id,
        "auth.password_change",
        user.client_id,
        "users",
        user.id,
    )

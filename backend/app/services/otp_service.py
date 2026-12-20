import hmac
import secrets
from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.security import sha256
from app.db.types import utcnow
from app.models.user import User

OTP_MINUTES = 10
MAX_ATTEMPTS = 5


def generate_code() -> str:
    return f"{secrets.randbelow(10**6):06d}"


def issue_otp(db: Session, user: User) -> str:
    code = generate_code()
    user.otp_code_hash = sha256(code)
    user.otp_expires_at = utcnow() + timedelta(minutes=OTP_MINUTES)
    user.otp_attempts = 0
    db.commit()
    return code


def check_otp(db: Session, user: User, code: str) -> None:
    if user.otp_attempts >= MAX_ATTEMPTS:
        raise HTTPException(429, "Too many wrong codes. Ask for a new code.")
    if (
        not user.otp_code_hash
        or not user.otp_expires_at
        or user.otp_expires_at < utcnow()
    ):
        raise HTTPException(400, "Code expired. Ask for a new code.")
    if not hmac.compare_digest(user.otp_code_hash, sha256(code)):
        user.otp_attempts += 1
        db.commit()
        raise HTTPException(400, "Wrong code")

    user.is_verified = True
    user.otp_code_hash = None
    user.otp_expires_at = None
    user.otp_attempts = 0
    db.commit()
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

import bcrypt
from cryptography.fernet import Fernet
from jose import JWTError, jwt  # noqa: F401 (JWTError is imported by other files)

from app.core.config import settings

ALGO = "HS256"


# ---------- passwords ----------
def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode()[:72], bcrypt.gensalt()).decode()


def verify_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode()[:72], hashed.encode())
    except ValueError:
        return False


# ---------- random tokens (OTP, reset, invite, refresh) ----------
def sha256(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def new_token() -> str:
    return secrets.token_urlsafe(48)


# ---------- JWT ----------
def _encode(payload: dict, minutes: int) -> str:
    exp = datetime.now(timezone.utc) + timedelta(minutes=minutes)
    return jwt.encode({**payload, "exp": exp}, settings.SECRET_KEY, algorithm=ALGO)


def create_access_token(user) -> str:
    return _encode(
        {
            "sub": str(user.id),
            "role": user.role,
            "cid": user.client_id,
            "did": user.department_id,
            "type": "access",
        },
        settings.ACCESS_TOKEN_MINUTES,
    )


def decode_token(token: str) -> dict:
    """Raises JWTError when the token is wrong or expired."""
    return jwt.decode(token, settings.SECRET_KEY, algorithms=[ALGO])


def make_state_token(client_id: int) -> str:
    """Short-lived token that travels through Google OAuth (Part 5)."""
    return _encode({"cid": client_id, "type": "oauth_state"}, 10)


# ---------- Fernet (encrypt Gmail tokens) ----------
def _fernet() -> Fernet:
    if not settings.FERNET_KEY:
        raise RuntimeError("FERNET_KEY is empty in .env")
    return Fernet(settings.FERNET_KEY.encode())


def encrypt_text(text: str) -> str:
    return _fernet().encrypt(text.encode()).decode()


def decrypt_text(text: str) -> str:
    return _fernet().decrypt(text.encode()).decode()
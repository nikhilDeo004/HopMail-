from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.scope import Scope, scope_of
from app.core.security import JWTError, decode_token
from app.db.session import get_db
from app.models.client import Client
from app.models.user import User

bearer = HTTPBearer(auto_error=False)


def get_current_user(
    cred: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    if cred is None:
        raise HTTPException(401, "Not signed in")
    try:
        data = decode_token(cred.credentials)
    except JWTError:
        raise HTTPException(401, "Invalid or expired token")
    if data.get("type") != "access":
        raise HTTPException(401, "Invalid token type")

    user = db.get(User, int(data["sub"]))
    if not user or not user.is_active or not user.is_verified:
        raise HTTPException(401, "User not found or deactivated")
    return user


def require_role(*roles: str):
    """Use as: Depends(require_role("Admin"))"""

    def checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(403, "Not allowed")
        return user

    return checker


def require_active_client(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> User:
    """Require a non-admin user's company to be active."""
    if user.role == "Admin":
        return user
    client = db.get(Client, user.client_id)
    if not client or client.status != "Active":
        raise HTTPException(403, "Your company access is not active yet")
    return user


def get_scope(user: User = Depends(require_active_client)) -> Scope:
    return scope_of(user)
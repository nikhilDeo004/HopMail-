from datetime import timedelta

from sqlalchemy import and_, delete, or_, update
from sqlalchemy.orm import Session

from app.db.types import utcnow
from app.models.client import DeptHeadInvite
from app.models.user import PasswordResetToken, RefreshToken, User


def cleanup_expired_records(db: Session) -> dict[str, int]:
    """Expire invites and remove old authentication records."""
    now = utcnow()
    retention_cutoff = now - timedelta(days=30)

    try:
        expired_invites = db.execute(
            update(DeptHeadInvite)
            .where(
                DeptHeadInvite.status == "Pending",
                DeptHeadInvite.expires_at < now,
            )
            .values(status="Expired")
        ).rowcount or 0

        cleared_otps = db.execute(
            update(User)
            .where(
                User.otp_expires_at.is_not(None),
                User.otp_expires_at < now,
            )
            .values(
                otp_code_hash=None,
                otp_expires_at=None,
                otp_attempts=0,
            )
        ).rowcount or 0

        removed_password_tokens = db.execute(
            delete(PasswordResetToken).where(
                or_(
                    PasswordResetToken.expires_at < retention_cutoff,
                    and_(
                        PasswordResetToken.used_at.is_not(None),
                        PasswordResetToken.used_at < retention_cutoff,
                    ),
                )
            )
        ).rowcount or 0

        removed_refresh_tokens = db.execute(
            delete(RefreshToken).where(
                or_(
                    RefreshToken.expires_at < retention_cutoff,
                    and_(
                        RefreshToken.revoked_at.is_not(None),
                        RefreshToken.revoked_at < retention_cutoff,
                    ),
                )
            )
        ).rowcount or 0

        db.commit()
        return {
            "invites_expired": expired_invites,
            "otps_cleared": cleared_otps,
            "password_tokens_removed": removed_password_tokens,
            "refresh_tokens_removed": removed_refresh_tokens,
        }
    except Exception:
        db.rollback()
        raise
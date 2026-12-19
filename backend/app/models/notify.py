from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.constants import NOTIFY_TYPES
from app.db.base import Base
from app.db.types import BigIntPK, utcnow


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (Index("idx_notif_user", "user_id", "is_read", "created_at"),)

    id: Mapped[int] = mapped_column(
        BigIntPK,
        primary_key=True,
        autoincrement=True,
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE")
    )
    client_id: Mapped[int | None] = mapped_column(ForeignKey("clients.id"))
    type: Mapped[str] = mapped_column(Enum(*NOTIFY_TYPES, name="notify_type"))
    title: Mapped[str] = mapped_column(String(150))
    body: Mapped[str | None] = mapped_column(String(500))
    email_log_id: Mapped[int | None] = mapped_column(BigIntPK)
    link: Mapped[str | None] = mapped_column(String(255))
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    email_delivery_status: Mapped[str] = mapped_column(
        String(20),
        default="NotRequested",
    )
    email_attempts: Mapped[int] = mapped_column(default=0)
    email_last_error: Mapped[str | None] = mapped_column(String(500))
    email_sent_at: Mapped[datetime | None] = mapped_column(DateTime)


class NotificationPrefs(Base):
    __tablename__ = "notification_prefs"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    email_important: Mapped[bool] = mapped_column(Boolean, default=True)
    email_negative: Mapped[bool] = mapped_column(Boolean, default=True)
    inapp_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    digest: Mapped[str] = mapped_column(
        Enum("Off", "Daily", "Weekly", name="digest_freq"),
        default="Daily",
    )
    last_digest_sent_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=utcnow,
        onupdate=utcnow,
    )
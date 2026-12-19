from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Float,
    JSON,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.constants import CLIENT_STATUS, INVITE_STATUS
from app.db.base import Base
from app.db.types import utcnow


class Client(Base):
    __tablename__ = "clients"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_name: Mapped[str] = mapped_column(String(150))
    main_mail: Mapped[str] = mapped_column(String(250), unique=True)
    general_mail: Mapped[str | None] = mapped_column(String(250))
    head_user_id: Mapped[int | None] = mapped_column(Integer)  # soft link to users.id
    status: Mapped[str] = mapped_column(
        Enum(*CLIENT_STATUS, name="client_status"),
        default="Pending",
        index=True,
    )
    mail_provider: Mapped[str | None] = mapped_column(
        Enum("gmail_oauth", "imap", name="mail_provider")
    )
    mail_token_enc: Mapped[str | None] = mapped_column(Text)  # Fernet encrypted
    imap_host: Mapped[str | None] = mapped_column(String(100))
    gmail_history_id: Mapped[str | None] = mapped_column(String(50))
    last_polled_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_error: Mapped[str | None] = mapped_column(String(255))
    dept_confidence_limit: Mapped[float | None] = mapped_column(Float)
    active_profile_id: Mapped[int | None] = mapped_column(
        Integer
    )  # soft link to classification_profiles.id
    timezone: Mapped[str] = mapped_column(String(50), default="Asia/Kolkata")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

    departments: Mapped[list["Department"]] = relationship(
        back_populates="client",
        cascade="all, delete-orphan",
    )


class Department(Base):
    __tablename__ = "departments"
    __table_args__ = (
        UniqueConstraint("client_id", "name", name="uq_dept_client_name"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id"), index=True)
    name: Mapped[str] = mapped_column(String(60))
    description: Mapped[str | None] = mapped_column(String(500))
    routing_keywords: Mapped[list[str] | None] = mapped_column(JSON, default=list)
    dept_mail: Mapped[str] = mapped_column(String(250))
    head_user_id: Mapped[int | None] = mapped_column(Integer)  # soft link to users.id
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    client: Mapped[Client] = relationship(back_populates="departments")


class DeptHeadInvite(Base):
    __tablename__ = "dept_head_invites"
    __table_args__ = (Index("idx_invite_client", "client_id", "status"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id"))
    department_id: Mapped[int] = mapped_column(ForeignKey("departments.id"))
    email: Mapped[str] = mapped_column(String(250))
    name: Mapped[str | None] = mapped_column(String(100))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    status: Mapped[str] = mapped_column(
        Enum(*INVITE_STATUS, name="invite_status"),
        default="Pending",
    )
    invited_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class AccessRequest(Base):
    __tablename__ = "access_requests"
    __table_args__ = (Index("idx_req_status", "status", "requested_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id"))
    status: Mapped[str] = mapped_column(
        Enum("Pending", "Active", "Denied", name="request_status"),
        default="Pending",
    )
    requested_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    decided_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime)
    note: Mapped[str | None] = mapped_column(String(255))

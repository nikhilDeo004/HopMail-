from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.constants import ANALYSIS_STATUS, JOB_STATUS, ROUTING_STATUS, SENTIMENTS
from app.db.base import Base
from app.db.types import BigIntPK, utcnow


class EmailLog(Base):
    __tablename__ = "email_logs"
    __table_args__ = (
        UniqueConstraint(
            "client_id",
            "gmail_message_id",
            name="uq_client_gmail_msg",
        ),
        Index("idx_client_time", "client_id", "received_at"),
        Index("idx_dept_time", "client_id", "department_id", "received_at"),
        Index("idx_sentiment", "client_id", "sentiment", "received_at"),
        Index("idx_importance", "client_id", "importance_level_id", "received_at"),
        Index("idx_analysis", "analysis_status", "processed_at"),
    )

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id"))
    department_id: Mapped[int | None] = mapped_column(ForeignKey("departments.id"))
    message_id: Mapped[str] = mapped_column(String(255))
    gmail_message_id: Mapped[str | None] = mapped_column(String(40))
    gmail_thread_id: Mapped[str | None] = mapped_column(String(40))
    forwarded_message_id: Mapped[str | None] = mapped_column(String(255))
    forward_route_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    subject: Mapped[str | None] = mapped_column(String(255))
    sender: Mapped[str | None] = mapped_column(String(250))
    sender_name: Mapped[str | None] = mapped_column(String(150))
    has_attachments: Mapped[bool] = mapped_column(Boolean, default=False)
    received_at: Mapped[datetime | None] = mapped_column(DateTime)
    processed_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    dept_label: Mapped[str | None] = mapped_column(String(60))
    ai_dept_label: Mapped[str | None] = mapped_column(String(60))
    dept_confidence: Mapped[float | None] = mapped_column(Float)
    dept_reason: Mapped[str | None] = mapped_column(String(500))
    dept_source: Mapped[str | None] = mapped_column(String(40))
    local_dept_confidence: Mapped[float | None] = mapped_column(Float)
    llm_dept_confidence: Mapped[float | None] = mapped_column(Float)
    department_disagreement: Mapped[bool] = mapped_column(Boolean, default=False)
    routing_status: Mapped[str] = mapped_column(Enum(*ROUTING_STATUS, name="routing_status"))
    error_text: Mapped[str | None] = mapped_column(String(255))
    # Automatic forwarding retries made by the worker (see worker/forward_retry.py).
    forward_attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    analysis_status: Mapped[str] = mapped_column(
        Enum(*ANALYSIS_STATUS, name="analysis_status"),
        default="Pending",
    )
    profile_id: Mapped[int | None] = mapped_column(ForeignKey("classification_profiles.id"))
    sentiment: Mapped[str | None] = mapped_column(Enum(*SENTIMENTS, name="sentiment_ai"))
    sentiment_confidence: Mapped[float | None] = mapped_column(Float)
    sentiment_reason: Mapped[str | None] = mapped_column(String(500))
    importance_level_id: Mapped[int | None] = mapped_column(ForeignKey("importance_levels.id"))
    importance_confidence: Mapped[float | None] = mapped_column(Float)
    importance_reason: Mapped[str | None] = mapped_column(String(500))
    is_spam: Mapped[bool] = mapped_column(Boolean, default=False)
    needs_review: Mapped[bool] = mapped_column(Boolean, default=False)
    sentiment_override: Mapped[str | None] = mapped_column(
        Enum(*SENTIMENTS, name="sentiment_human")
    )
    importance_override_id: Mapped[int | None] = mapped_column(
        ForeignKey("importance_levels.id")
    )
    overridden_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    overridden_at: Mapped[datetime | None] = mapped_column(DateTime)
    llm_model: Mapped[str | None] = mapped_column(String(60))


class EmailUserState(Base):
    __tablename__ = "email_user_state"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    email_log_id: Mapped[int] = mapped_column(
        BigIntPK,
        ForeignKey("email_logs.id", ondelete="CASCADE"),
        primary_key=True,
    )
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
    is_starred: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=utcnow,
        onupdate=utcnow,
    )


class MailFeedback(Base):
    __tablename__ = "mail_feedback"
    __table_args__ = (
        Index("idx_fb_client_field", "client_id", "field", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    email_log_id: Mapped[int] = mapped_column(
        BigIntPK,
        ForeignKey("email_logs.id", ondelete="CASCADE"),
    )
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    field: Mapped[str] = mapped_column(
        Enum("department", "sentiment", "importance", name="feedback_field")
    )
    old_value: Mapped[str | None] = mapped_column(String(60))
    new_value: Mapped[str] = mapped_column(String(60))
    subject_snapshot: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class AnalysisJob(Base):
    __tablename__ = "analysis_jobs"
    __table_args__ = (Index("idx_job_client", "client_id", "status"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id"))
    profile_id: Mapped[int] = mapped_column(ForeignKey("classification_profiles.id"))
    scope_from: Mapped[datetime | None] = mapped_column(DateTime)
    scope_to: Mapped[datetime | None] = mapped_column(DateTime)
    status: Mapped[str] = mapped_column(
        Enum(*JOB_STATUS, name="job_status"),
        default="Queued",
    )
    total: Mapped[int] = mapped_column(Integer, default=0)
    done: Mapped[int] = mapped_column(Integer, default=0)
    failed: Mapped[int] = mapped_column(Integer, default=0)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime)

from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.types import utcnow


class ClassificationProfile(Base):
    __tablename__ = "classification_profiles"
    __table_args__ = (
        UniqueConstraint("client_id", "version", name="uq_profile_ver"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id"), index=True)
    version: Mapped[int] = mapped_column()
    general_context: Mapped[str | None] = mapped_column(Text)
    positive_desc: Mapped[str] = mapped_column(Text)
    negative_desc: Mapped[str] = mapped_column(Text)
    neutral_desc: Mapped[str] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False)
    change_note: Mapped[str | None] = mapped_column(String(255))
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    levels: Mapped[list["ImportanceLevel"]] = relationship(
        back_populates="profile",
        order_by="ImportanceLevel.rank_order",
        cascade="all, delete-orphan",
    )


class ImportanceLevel(Base):
    __tablename__ = "importance_levels"
    __table_args__ = (
        UniqueConstraint("profile_id", "name", name="uq_level_name"),
        UniqueConstraint("profile_id", "rank_order", name="uq_level_rank"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    profile_id: Mapped[int] = mapped_column(
        ForeignKey("classification_profiles.id", ondelete="CASCADE")
    )
    name: Mapped[str] = mapped_column(String(40))
    description: Mapped[str] = mapped_column(Text)
    rank_order: Mapped[int] = mapped_column(SmallInteger)
    color: Mapped[str] = mapped_column(String(7), default="#9CA3AF")
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)
    notify: Mapped[bool] = mapped_column(Boolean, default=False)

    profile: Mapped[ClassificationProfile] = relationship(back_populates="levels")
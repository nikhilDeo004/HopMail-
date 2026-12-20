"""store website contact messages for admins

Revision ID: a7d3e9c1f5b2
Revises: f3a1c7d9e2b4
Create Date: 2026-12-06 09:30:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a7d3e9c1f5b2"
down_revision: Union[str, Sequence[str], None] = "f3a1c7d9e2b4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

OLD_TYPES = (
    "ImportantMail",
    "NegativeMail",
    "RequestPending",
    "AccessDecision",
    "Invite",
    "SystemError",
    "JobDone",
)
NEW_TYPES = OLD_TYPES + ("ContactMessage",)


def upgrade() -> None:
    op.create_table(
        "contact_messages",
        sa.Column("id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), primary_key=True, autoincrement=True),
        sa.Column("kind", sa.String(length=20), nullable=False, server_default="contact"),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="New"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("read_at", sa.DateTime(), nullable=True),
        sa.Column("read_by_user_id", sa.Integer(), nullable=True),
    )
    op.create_index("idx_contact_status", "contact_messages", ["status", "created_at"])
    op.create_index("ix_contact_messages_email", "contact_messages", ["email"])
    op.create_index("ix_contact_messages_created_at", "contact_messages", ["created_at"])

    with op.batch_alter_table("notifications") as batch:
        batch.alter_column(
            "type",
            existing_type=sa.Enum(*OLD_TYPES, name="notify_type"),
            type_=sa.Enum(*NEW_TYPES, name="notify_type"),
            existing_nullable=False,
        )


def downgrade() -> None:
    op.execute("DELETE FROM notifications WHERE type = 'ContactMessage'")
    with op.batch_alter_table("notifications") as batch:
        batch.alter_column(
            "type",
            existing_type=sa.Enum(*NEW_TYPES, name="notify_type"),
            type_=sa.Enum(*OLD_TYPES, name="notify_type"),
            existing_nullable=False,
        )
    op.drop_index("ix_contact_messages_created_at", table_name="contact_messages")
    op.drop_index("ix_contact_messages_email", table_name="contact_messages")
    op.drop_index("idx_contact_status", table_name="contact_messages")
    op.drop_table("contact_messages")

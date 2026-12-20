"""track notification email delivery

Revision ID: cf9011d14525
Revises: c391b5e7fa20
Create Date: 2026-11-09 23:17:02.702591
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "cf9011d14525"
down_revision: Union[str, Sequence[str], None] = "c391b5e7fa20"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "notifications",
        sa.Column(
            "email_delivery_status",
            sa.String(length=20),
            nullable=False,
            server_default=sa.text("'NotRequested'"),
        ),
    )
    op.add_column(
        "notifications",
        sa.Column(
            "email_attempts",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
    )
    op.add_column(
        "notifications",
        sa.Column("email_last_error", sa.String(length=500), nullable=True),
    )
    op.add_column(
        "notifications",
        sa.Column("email_sent_at", sa.DateTime(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("notifications", "email_sent_at")
    op.drop_column("notifications", "email_last_error")
    op.drop_column("notifications", "email_attempts")
    op.drop_column("notifications", "email_delivery_status")
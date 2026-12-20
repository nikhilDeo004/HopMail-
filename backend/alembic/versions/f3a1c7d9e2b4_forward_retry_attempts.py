"""count automatic forwarding retries

Revision ID: f3a1c7d9e2b4
Revises: b4ad52c9d731
Create Date: 2026-11-13 23:30:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f3a1c7d9e2b4"
down_revision: Union[str, Sequence[str], None] = "b4ad52c9d731"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "email_logs",
        sa.Column(
            "forward_attempts",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
    )


def downgrade() -> None:
    op.drop_column("email_logs", "forward_attempts")

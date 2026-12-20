"""Persist per-user theme preferences."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b4ad52c9d731"
down_revision: Union[str, Sequence[str], None] = "e8a43b9d2f10"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "theme_preference",
            sa.String(length=12),
            nullable=False,
            server_default="company",
        ),
    )


def downgrade() -> None:
    op.drop_column("users", "theme_preference")

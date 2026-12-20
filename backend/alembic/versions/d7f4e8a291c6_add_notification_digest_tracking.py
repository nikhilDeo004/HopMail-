"""Add notification digest tracking timestamp."""

from alembic import op
import sqlalchemy as sa


revision = "d7f4e8a291c6"
down_revision = "6434e766010f"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "notification_prefs",
        sa.Column("last_digest_sent_at", sa.DateTime(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("notification_prefs", "last_digest_sent_at")
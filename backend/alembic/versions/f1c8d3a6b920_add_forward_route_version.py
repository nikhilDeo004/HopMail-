"""Give corrected department routes distinct forwarding IDs."""

from alembic import op
import sqlalchemy as sa


revision = "f1c8d3a6b920"
down_revision = "e4a1c8d92b70"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "email_logs",
        sa.Column("forward_route_version", sa.Integer(), nullable=False, server_default="0"),
    )


def downgrade() -> None:
    op.drop_column("email_logs", "forward_route_version")

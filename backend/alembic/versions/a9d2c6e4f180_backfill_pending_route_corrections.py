"""Use a distinct forward ID for previously corrected pending routes."""

from alembic import op


revision = "a9d2c6e4f180"
down_revision = "f1c8d3a6b920"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "UPDATE email_logs SET forward_route_version = 1 "
        "WHERE department_id IS NOT NULL "
        "AND forwarded_message_id IS NULL "
        "AND error_text = 'Department corrected; forwarding pending'"
    )


def downgrade() -> None:
    pass

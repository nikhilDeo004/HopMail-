"""Use Gmail IDs for email deduplication."""

from alembic import op


revision = "c391b5e7fa20"
down_revision = "d7f4e8a291c6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Add the new key first, so the old constraint remains if duplicates exist.
    op.create_unique_constraint(
        "uq_client_gmail_msg",
        "email_logs",
        ["client_id", "gmail_message_id"],
    )
    op.drop_constraint("uq_client_msg", "email_logs", type_="unique")


def downgrade() -> None:
    op.create_unique_constraint(
        "uq_client_msg",
        "email_logs",
        ["client_id", "message_id"],
    )
    op.drop_constraint("uq_client_gmail_msg", "email_logs", type_="unique")
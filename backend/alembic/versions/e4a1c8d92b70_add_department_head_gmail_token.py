"""Store Department Head Gmail OAuth credentials."""

from alembic import op
import sqlalchemy as sa


revision = "e4a1c8d92b70"
down_revision = "d6b2a9410fce"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("gmail_token_enc", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "gmail_token_enc")

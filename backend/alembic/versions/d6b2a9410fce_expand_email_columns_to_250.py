"""expand email address columns to 250 characters

Revision ID: d6b2a9410fce
Revises: a7d3e9c1f5b2
Create Date: 2026-12-12
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "d6b2a9410fce"
down_revision: Union[str, Sequence[str], None] = "a7d3e9c1f5b2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


EMAIL_COLUMNS = (
    ("clients", "main_mail", False),
    ("clients", "general_mail", True),
    ("departments", "dept_mail", False),
    ("users", "email", False),
    ("dept_head_invites", "email", False),
    ("email_logs", "sender", True),
)


def upgrade() -> None:
    for table, column, nullable in EMAIL_COLUMNS:
        op.alter_column(
            table,
            column,
            existing_type=sa.String(length=150),
            type_=sa.String(length=250),
            existing_nullable=nullable,
        )


def downgrade() -> None:
    for table, column, nullable in reversed(EMAIL_COLUMNS):
        op.alter_column(
            table,
            column,
            existing_type=sa.String(length=250),
            type_=sa.String(length=150),
            existing_nullable=nullable,
        )

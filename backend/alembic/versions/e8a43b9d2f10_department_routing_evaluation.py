"""department routing rules, explanations and reviewed calibration

Revision ID: e8a43b9d2f10
Revises: cf9011d14525
Create Date: 2026-11-11
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e8a43b9d2f10"
down_revision: Union[str, Sequence[str], None] = "cf9011d14525"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("clients", sa.Column("dept_confidence_limit", sa.Float(), nullable=True))
    op.add_column("departments", sa.Column("routing_keywords", sa.JSON(), nullable=True))
    op.add_column("email_logs", sa.Column("ai_dept_label", sa.String(length=60), nullable=True))
    op.add_column("email_logs", sa.Column("dept_reason", sa.String(length=500), nullable=True))
    op.add_column("email_logs", sa.Column("dept_source", sa.String(length=40), nullable=True))
    op.add_column("email_logs", sa.Column("local_dept_confidence", sa.Float(), nullable=True))
    op.add_column("email_logs", sa.Column("llm_dept_confidence", sa.Float(), nullable=True))
    op.add_column(
        "email_logs",
        sa.Column("department_disagreement", sa.Boolean(), nullable=False, server_default=sa.false()),
    )


def downgrade() -> None:
    op.drop_column("email_logs", "department_disagreement")
    op.drop_column("email_logs", "llm_dept_confidence")
    op.drop_column("email_logs", "local_dept_confidence")
    op.drop_column("email_logs", "dept_source")
    op.drop_column("email_logs", "dept_reason")
    op.drop_column("email_logs", "ai_dept_label")
    op.drop_column("departments", "routing_keywords")
    op.drop_column("clients", "dept_confidence_limit")

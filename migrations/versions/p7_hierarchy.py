"""P1-2 需求事实与功能层级落库

Revision ID: p7_hierarchy
Revises: p6_unify_cases
Create Date: 2026-11-23
"""
from alembic import op
import sqlalchemy as sa


revision = "p7_hierarchy"
down_revision = "p6_unify_cases"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("workflow_analyses") as batch:
        batch.add_column(sa.Column("requirement_analysis", sa.JSON(), nullable=True))
        batch.add_column(sa.Column("function_hierarchy", sa.JSON(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("workflow_analyses") as batch:
        batch.drop_column("function_hierarchy")
        batch.drop_column("requirement_analysis")

"""测试用例版本快照表

Revision ID: p8_case_versions
Revises: p7_hierarchy
Create Date: 2026-11-26
"""
import sqlalchemy as sa
from alembic import op

revision = "p8_case_versions"
down_revision = "p7_hierarchy"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "test_case_versions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("test_id", sa.String(length=50), nullable=False),
        sa.Column("user_id", sa.String(length=50), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("action", sa.String(length=20), nullable=False),
        sa.Column("snapshot", sa.JSON(), nullable=False),
        sa.Column("changed_by", sa.String(length=100), nullable=True),
        sa.Column("changed_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["test_id"], ["test_cases.test_id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_test_case_versions_test_id", "test_case_versions", ["test_id"], unique=False
    )
    op.create_index(
        "ix_test_case_versions_user_id", "test_case_versions", ["user_id"], unique=False
    )
    op.create_index(
        "ux_test_case_versions_test_version",
        "test_case_versions",
        ["test_id", "version"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("ux_test_case_versions_test_version", table_name="test_case_versions")
    op.drop_index("ix_test_case_versions_user_id", table_name="test_case_versions")
    op.drop_index("ix_test_case_versions_test_id", table_name="test_case_versions")
    op.drop_table("test_case_versions")

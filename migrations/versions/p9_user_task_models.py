"""用户级任务模型映射表

Revision ID: p9_user_task_models
Revises: p8_case_versions
Create Date: 2026-11-30
"""
import sqlalchemy as sa
from alembic import op

revision = "p9_user_task_models"
down_revision = "p8_case_versions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "user_llm_task_models" in inspector.get_table_names():
        return

    op.create_table(
        "user_llm_task_models",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.String(length=50), nullable=False),
        sa.Column("task_models", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", name="ux_user_llm_task_models_user_id"),
    )
    op.create_index(
        "ix_user_llm_task_models_user_id",
        "user_llm_task_models",
        ["user_id"],
        unique=True,
    )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "user_llm_task_models" not in inspector.get_table_names():
        return
    op.drop_index("ix_user_llm_task_models_user_id", table_name="user_llm_task_models")
    op.drop_table("user_llm_task_models")

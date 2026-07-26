"""update user table constraints

Revision ID: update_user_constraints
Revises: 9364fac4f4c8
Create Date: 2026-06-09

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'update_user_constraints'
down_revision = '9364fac4f4c8'
branch_labels = None
depends_on = None


def upgrade():
    """更新用户表约束"""
    # 修改 username 字段长度为 32
    op.alter_column('users', 'username',
               existing_type=sa.String(100),
               type_=sa.String(32),
               existing_nullable=False)
    
    # 添加手机号索引
    op.create_index('ix_users_phone', 'users', ['phone'], unique=False)
    
    # 添加 updated_at 的 onupdate 回调（这个在 SQLAlchemy 模型中定义）
    # Alembic 无法直接设置 onupdate，需要在模型中定义


def downgrade():
    """回滚更改"""
    op.drop_index('ix_users_phone', table_name='users')
    
    op.alter_column('users', 'username',
               existing_type=sa.String(32),
               type_=sa.String(100),
               existing_nullable=False)

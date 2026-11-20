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
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    # 历史迁移与 ORM 脱节：users 表可能尚未由更早的迁移创建，需跳过而不是报错
    if 'users' not in tables:
        print("[skip] users 表不存在，跳过用户名长度调整")
        return

    with op.batch_alter_table('users') as batch_op:
        batch_op.alter_column('username',
                   existing_type=sa.String(100),
                   type_=sa.String(32),
                   existing_nullable=False)

    indexes = {idx['name'] for idx in inspector.get_indexes('users')}
    if 'ix_users_phone' not in indexes:
        op.create_index('ix_users_phone', 'users', ['phone'], unique=False)

    # 添加 updated_at 的 onupdate 回调（这个在 SQLAlchemy 模型中定义）
    # Alembic 无法直接设置 onupdate，需要在模型中定义


def downgrade():
    """回滚更改"""
    op.drop_index('ix_users_phone', table_name='users')

    with op.batch_alter_table('users') as batch_op:
        batch_op.alter_column('username',
                   existing_type=sa.String(32),
                   type_=sa.String(100),
                   existing_nullable=False)

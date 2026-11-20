"""Alembic 迁移环境（P5 修复版）

关键修复：
1. target_metadata 指向项目真实 ORM（data.entities 注册后的 Base），
   不再维护一份与业务脱节的模型副本；
2. 数据库地址优先取 -x db_url=... / DATABASE_URL 环境变量，
   其次取 alembic.ini，避免迁移打到错误的库；
3. SQLite 使用 batch 模式，保证 ALTER 类变更可执行。
"""
import os
import sys
from logging.config import fileConfig
from pathlib import Path

from sqlalchemy import engine_from_config, pool

from alembic import context

# 保证可以 import 项目内的 data 包
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from data.database import Base  # noqa: E402
import data.entities  # noqa: E402,F401  注册全部 ORM 模型

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _resolve_url() -> str:
    """数据库地址解析顺序：config.attributes → -x db_url → DATABASE_URL → alembic.ini"""
    attribute_url = config.attributes.get("db_url")
    if attribute_url:
        return attribute_url
    x_args = context.get_x_argument(as_dictionary=True)
    if x_args.get("db_url"):
        return x_args["db_url"]
    env_url = os.getenv("DATABASE_URL")
    if env_url:
        return env_url
    ini_url = config.get_main_option("sqlalchemy.url")
    if ini_url:
        return ini_url
    raise RuntimeError("未找到数据库地址：请使用 -x db_url=... 或设置 DATABASE_URL")


def run_migrations_offline() -> None:
    """离线模式：只生成 SQL，不连库"""
    context.configure(
        url=_resolve_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """在线模式：连接真实数据库执行迁移"""
    section = config.get_section(config.config_ini_section, {})
    section["sqlalchemy.url"] = _resolve_url()

    connectable = engine_from_config(
        section,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            # SQLite 不支持大部分 ALTER，必须走 batch 重建
            render_as_batch=connection.dialect.name == "sqlite",
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()

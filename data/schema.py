"""数据库结构升级入口

P5 之后统一走 Alembic 迁移，不再依赖 Base.metadata.create_all()：
- 应用启动时调用 upgrade_database()，保证库结构来自版本化迁移；
- 手动执行同样使用 `alembic -x db_url=... upgrade head`。
"""
import os
import time
from contextlib import contextmanager
from pathlib import Path
from typing import List, Optional

from alembic import command
from alembic.config import Config
from loguru import logger

PROJECT_ROOT = Path(__file__).resolve().parents[1]
ALEMBIC_INI = PROJECT_ROOT / "alembic.ini"

_MIGRATION_LOCK_TIMEOUT_SECONDS = 120
_MIGRATION_LOCK_STALE_SECONDS = 600
_POSTGRES_LOCK_KEY = 0x52455154  # 'REQT'


def _format_migration_error(url: str) -> str:
    return f"数据库迁移失败（{url.split('@')[-1]}）"


@contextmanager
def _migration_lock(url: str):
    """跨进程/多副本的迁移互斥锁。

    - SQLite：在数据库文件旁创建 .alembic.lock 锁文件（带超时与陈旧锁清理）
    - PostgreSQL：使用 pg_advisory_lock 会话级锁
    - 其他数据库：不额外加锁
    """
    if url.startswith("sqlite"):
        db_path = url.split("///")[-1] or "./data/reqtestagent.db"
        lock_path = os.path.abspath(db_path) + ".alembic.lock"
        os.makedirs(os.path.dirname(lock_path) or ".", exist_ok=True)
        deadline = time.monotonic() + _MIGRATION_LOCK_TIMEOUT_SECONDS
        fd = None
        while True:
            try:
                fd = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_RDWR)
                os.write(fd, str(os.getpid()).encode("utf-8"))
                break
            except FileExistsError:
                try:
                    if time.time() - os.path.getmtime(lock_path) > _MIGRATION_LOCK_STALE_SECONDS:
                        os.remove(lock_path)
                        continue
                except FileNotFoundError:
                    continue
                if time.monotonic() > deadline:
                    raise RuntimeError(_format_migration_error(url) + "：等待迁移锁超时")
                time.sleep(0.5)
        try:
            yield
        finally:
            os.close(fd)
            try:
                os.remove(lock_path)
            except FileNotFoundError:
                pass
    elif url.startswith("postgresql"):
        from sqlalchemy import create_engine, text

        engine = create_engine(url)
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT pg_advisory_lock(:key)"), {"key": _POSTGRES_LOCK_KEY})
                try:
                    yield
                finally:
                    conn.execute(text("SELECT pg_advisory_unlock(:key)"), {"key": _POSTGRES_LOCK_KEY})
        finally:
            engine.dispose()
    else:
        yield


def upgrade_database(url: str) -> None:
    """把指定数据库升级到最新迁移版本（幂等，多副本安全）"""
    if not ALEMBIC_INI.exists():
        raise RuntimeError(f"未找到 alembic.ini: {ALEMBIC_INI}")

    config = Config(str(ALEMBIC_INI))
    # env.py 会优先读取该属性，避免误用 alembic.ini 里的默认地址
    config.attributes["db_url"] = url
    with _migration_lock(url):
        try:
            command.upgrade(config, "head")
        except Exception as exc:  # noqa: BLE001
            # 老库常见形态：表是 create_all 建的、alembic_version 却是空的，
            # 于是每次启动都从初始迁移重放并撞「table already exists」。
            # 迁移失败不该让站点起不来，退化为「按 ORM 补齐缺失列」继续服务。
            logger.error(f"数据库迁移失败，改为按 ORM 对齐表结构：{exc}")
        created = create_missing_tables(url)
        if created:
            logger.warning(f"检测到缺失的表，已按 ORM 建表：{', '.join(created)}")
        applied = sync_missing_columns(url)
        if applied:
            logger.warning(f"检测到库结构落后于 ORM，已补齐 {len(applied)} 列：{', '.join(applied)}")


def create_missing_tables(url: str) -> List[str]:
    """按 ORM 元数据补建缺失的表（只建缺失的，不动已有表与数据）。

    迁移链在老库上不可靠（见 upgrade_database 注释），新增表若只写迁移，
    线上会一直缺表。这里做一次幂等兜底，保证新功能表一定存在。
    """
    from sqlalchemy import create_engine, inspect

    import data.entities  # noqa: F401  确保所有实体已注册到 Base.metadata
    from data.database import Base

    engine = create_engine(url)
    created: List[str] = []
    try:
        existing = set(inspect(engine).get_table_names())
        for table in Base.metadata.sorted_tables:
            if table.name in existing:
                continue
            table.create(engine, checkfirst=True)
            created.append(table.name)
    finally:
        engine.dispose()
    return created


def _add_column_sql(engine, table_name: str, column) -> Optional[str]:
    """生成 SQLite/PostgreSQL 通用的 ADD COLUMN 语句；无法安全添加时返回 None。"""
    type_sql = column.type.compile(dialect=engine.dialect)
    sql = f'ALTER TABLE "{table_name}" ADD COLUMN "{column.name}" {type_sql}'
    if column.nullable:
        return sql

    literal = None
    default = column.default
    if default is not None and not getattr(default, "is_callable", False):
        value = default.arg
        if isinstance(value, bool):
            literal = "1" if value else "0"
        elif isinstance(value, (int, float)):
            literal = str(value)
        elif isinstance(value, str):
            literal = "'" + value.replace("'", "''") + "'"

    if literal is None:
        return None
    return f"{sql} NOT NULL DEFAULT {literal}"


def sync_missing_columns(url: str) -> List[str]:
    """给「表已存在但结构落后」的库补上 ORM 里新增的列，只加不删不改。

    背景：早期版本用 ``Base.metadata.create_all()`` 建库，后来 ORM 加了列却没配套
    迁移（或迁移被 ``alembic stamp`` 过），于是 ``alembic current`` 显示 head、
    实际查询却报 ``no such column``。``create_all`` 不会改已有表，所以这里做一次
    结构对齐：按 ORM 元数据逐表比对，缺哪列补哪列，幂等。
    """
    from sqlalchemy import create_engine, inspect, text

    import data.entities  # noqa: F401  确保所有实体已注册到 Base.metadata
    from data.database import Base

    engine = create_engine(url)
    applied: List[str] = []
    try:
        inspector = inspect(engine)
        existing_tables = set(inspector.get_table_names())
        with engine.begin() as conn:
            for table in Base.metadata.sorted_tables:
                if table.name not in existing_tables:
                    continue
                present = {col["name"] for col in inspector.get_columns(table.name)}
                for column in table.columns:
                    if column.name in present:
                        continue
                    ddl = _add_column_sql(engine, table.name, column)
                    if not ddl:
                        logger.warning(
                            f"跳过非空且无默认值的列 {table.name}.{column.name}，请补一条迁移"
                        )
                        continue
                    conn.execute(text(ddl))
                    applied.append(f"{table.name}.{column.name}")
    finally:
        engine.dispose()
    return applied

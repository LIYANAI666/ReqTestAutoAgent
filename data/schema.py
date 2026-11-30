"""数据库结构升级入口

P5 之后统一走 Alembic 迁移，不再依赖 Base.metadata.create_all()：
- 应用启动时调用 upgrade_database()，保证库结构来自版本化迁移；
- 手动执行同样使用 `alembic -x db_url=... upgrade head`。
"""
import os
import time
from contextlib import contextmanager
from pathlib import Path

from alembic import command
from alembic.config import Config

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
        command.upgrade(config, "head")

"""数据库结构升级入口

P5 之后统一走 Alembic 迁移，不再依赖 Base.metadata.create_all()：
- 应用启动时调用 upgrade_database()，保证库结构来自版本化迁移；
- 手动执行同样使用 `alembic -x db_url=... upgrade head`。
"""
from pathlib import Path

from alembic import command
from alembic.config import Config

PROJECT_ROOT = Path(__file__).resolve().parents[1]
ALEMBIC_INI = PROJECT_ROOT / "alembic.ini"


def upgrade_database(url: str) -> None:
    """把指定数据库升级到最新迁移版本（幂等）"""
    if not ALEMBIC_INI.exists():
        raise RuntimeError(f"未找到 alembic.ini: {ALEMBIC_INI}")

    config = Config(str(ALEMBIC_INI))
    # env.py 会优先读取该属性，避免误用 alembic.ini 里的默认地址
    config.attributes["db_url"] = url
    command.upgrade(config, "head")

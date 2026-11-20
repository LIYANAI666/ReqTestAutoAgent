"""P5：Alembic 迁移链可用性测试

验证全新数据库仅靠迁移即可得到与 ORM 一致的完整结构。
"""
import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import create_engine, inspect

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _upgrade(db_path: Path) -> subprocess.CompletedProcess:
    # 去掉外部 DATABASE_URL，强制使用 -x db_url
    env = {key: value for key, value in os.environ.items() if key != "DATABASE_URL"}
    return subprocess.run(
        [
            sys.executable, "-m", "alembic",
            "-x", f"db_url=sqlite:///{db_path.as_posix()}",
            "upgrade", "head",
        ],
        cwd=str(PROJECT_ROOT),
        env=env,
        capture_output=True,
        text=True,
    )


def test_alembic_upgrade_creates_full_schema(tmp_path):
    db_path = tmp_path / "migrate.db"

    result = _upgrade(db_path)
    assert result.returncode == 0, result.stderr[-2000:]

    inspector = inspect(create_engine(f"sqlite:///{db_path.as_posix()}"))
    tables = set(inspector.get_table_names())

    assert "alembic_version" in tables
    assert {"users", "workflow_analyses", "workflow_mind_maps",
            "workflow_test_cases", "mindmap_versions"} <= tables

    case_columns = {col["name"] for col in inspector.get_columns("workflow_test_cases")}
    assert {"test_point_id", "mindmap_version_id", "source_refs",
            "generation_task_id", "needs_review", "is_deleted", "deleted_at"} <= case_columns


def test_alembic_upgrade_is_idempotent(tmp_path):
    db_path = tmp_path / "migrate_twice.db"

    first = _upgrade(db_path)
    second = _upgrade(db_path)

    assert first.returncode == 0, first.stderr[-2000:]
    assert second.returncode == 0, second.stderr[-2000:]

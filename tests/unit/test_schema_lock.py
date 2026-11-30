"""数据库迁移互斥锁测试"""
import pytest

from data.schema import _migration_lock


def test_sqlite_lock_created_and_released(tmp_path):
    db_path = tmp_path / "demo.db"
    lock_path = tmp_path / "demo.db.alembic.lock"

    with _migration_lock(f"sqlite:///{db_path}"):
        assert lock_path.exists()

    assert not lock_path.exists()


def test_sqlite_lock_removed_on_exception(tmp_path):
    db_path = tmp_path / "demo2.db"
    lock_path = tmp_path / "demo2.db.alembic.lock"

    with pytest.raises(RuntimeError):
        with _migration_lock(f"sqlite:///{db_path}"):
            raise RuntimeError("boom")

    assert not lock_path.exists()

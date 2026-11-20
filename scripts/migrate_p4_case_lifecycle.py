"""P4 迁移：workflow_test_cases 增加用例生命周期字段（幂等）

执行：
    python scripts/migrate_p4_case_lifecycle.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import inspect, text

from data.database import Base, get_database
import data.entities  # noqa: F401  确保所有 ORM 模型注册到 Base.metadata

TABLE = "workflow_test_cases"

NEW_COLUMNS = [
    ("needs_review", "BOOLEAN DEFAULT 0"),
    ("is_deleted", "BOOLEAN DEFAULT 0"),
    ("deleted_at", "DATETIME"),
]

NEW_INDEXES = [
    ("ix_workflow_test_cases_needs_review", "needs_review"),
    ("ix_workflow_test_cases_is_deleted", "is_deleted"),
]


def _q(name: str) -> str:
    return f'"{name}"'


def migrate() -> None:
    engine = get_database().engine
    inspector = inspect(engine)
    if TABLE not in inspector.get_table_names():
        print(f"[skip] 表不存在: {TABLE}")
    else:
        existing_columns = {col["name"] for col in inspector.get_columns(TABLE)}
        existing_indexes = {idx["name"] for idx in inspector.get_indexes(TABLE)}

        with engine.begin() as conn:
            for name, ddl in NEW_COLUMNS:
                if name in existing_columns:
                    print(f"[skip] 列已存在: {TABLE}.{name}")
                    continue
                conn.execute(text(f"ALTER TABLE {_q(TABLE)} ADD COLUMN {_q(name)} {ddl}"))
                print(f"[add ] 列: {TABLE}.{name}")

            for index_name, column in NEW_INDEXES:
                if index_name in existing_indexes:
                    print(f"[skip] 索引已存在: {index_name}")
                    continue
                conn.execute(text(
                    f"CREATE INDEX {_q(index_name)} ON {_q(TABLE)} ({_q(column)})"
                ))
                print(f"[add ] 索引: {index_name}")

    # 确保 ORM 中新增的表也能建立（本阶段无新表，保留以兼容后续）
    Base.metadata.create_all(bind=engine)
    print("[done] P4 用例生命周期迁移完成")


if __name__ == "__main__":
    migrate()

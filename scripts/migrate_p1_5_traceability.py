"""
P1-5 幂等迁移脚本

为已有数据库补充测试点追溯字段，并创建 mindmap_versions 表。
约束：只加不删，可重复执行。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import inspect, text

from data.database import get_database, Base
import data.entities  # noqa: F401  确保所有 ORM 模型注册到 Base.metadata


# 需要补充的列：表 -> [(列名, 类型DDL)]
NEW_COLUMNS = {
    "workflow_mind_maps": [
        ("current_version_id", "VARCHAR(50)"),
        ("version_no", "INTEGER"),
    ],
    "workflow_test_cases": [
        ("test_point_id", "VARCHAR(100)"),
        ("mindmap_version_id", "VARCHAR(50)"),
        ("source_refs", "JSON"),
        ("generation_task_id", "VARCHAR(50)"),
    ],
}

# 需要补充的索引：表 -> [(索引名, 列名)]
NEW_INDEXES = {
    "workflow_mind_maps": [
        ("ix_workflow_mind_maps_current_version_id", "current_version_id"),
    ],
    "workflow_test_cases": [
        ("ix_workflow_test_cases_test_point_id", "test_point_id"),
        ("ix_workflow_test_cases_mindmap_version_id", "mindmap_version_id"),
        ("ix_workflow_test_cases_generation_task_id", "generation_task_id"),
    ],
}


def main() -> None:
    engine = get_database().engine
    quote = engine.dialect.identifier_preparer.quote
    tables = set(inspect(engine).get_table_names())

    with engine.begin() as conn:
        for table, columns in NEW_COLUMNS.items():
            if table not in tables:
                print(f"[跳过] 表不存在: {table}")
                continue
            existing = {c["name"] for c in inspect(engine).get_columns(table)}
            for name, ddl in columns:
                if name in existing:
                    print(f"[跳过] 已存在: {table}.{name}")
                    continue
                conn.execute(text(
                    f"ALTER TABLE {quote(table)} ADD COLUMN {quote(name)} {ddl}"
                ))
                print(f"[新增] {table}.{name}")

        for table, indexes in NEW_INDEXES.items():
            if table not in tables:
                continue
            existing_idx = {i["name"] for i in inspect(engine).get_indexes(table)}
            for idx_name, column in indexes:
                if idx_name in existing_idx:
                    print(f"[跳过] 索引已存在: {idx_name}")
                    continue
                conn.execute(text(
                    f"CREATE INDEX {quote(idx_name)} "
                    f"ON {quote(table)} ({quote(column)})"
                ))
                print(f"[新增] 索引 {idx_name}")

    # 创建新表 mindmap_versions（create_all 只创建缺失的表，不动已有表）
    Base.metadata.create_all(bind=engine)
    print("[完成] mindmap_versions 表已就绪")


if __name__ == "__main__":
    main()

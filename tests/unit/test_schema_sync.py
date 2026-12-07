"""库结构对齐：老库缺列时应自动补齐，且不影响已有数据。"""
from sqlalchemy import create_engine, inspect, text

from data.schema import sync_missing_columns

# 线上老库的真实列（workflow_analyses 早期版本），故意缺少 project_id 等列
_OLD_SCHEMA = """
CREATE TABLE workflow_analyses (
    id VARCHAR(36) PRIMARY KEY,
    analysis_id VARCHAR(50),
    user_id VARCHAR(50),
    source_type VARCHAR(20),
    source_name VARCHAR(500),
    summary TEXT,
    test_points_data JSON,
    status VARCHAR(30),
    created_at DATETIME,
    updated_at DATETIME
)
"""


def _make_old_db(tmp_path):
    url = f"sqlite:///{tmp_path / 'old.db'}"
    engine = create_engine(url)
    with engine.begin() as conn:
        conn.execute(text(_OLD_SCHEMA))
        conn.execute(
            text(
                "INSERT INTO workflow_analyses (id, analysis_id, user_id, source_name) "
                "VALUES ('1', 'AN-1', 'U-GUEST0001', '冰球反推 prd.md')"
            )
        )
    engine.dispose()
    return url


def _columns(url: str, table: str) -> set:
    engine = create_engine(url)
    try:
        return {col["name"] for col in inspect(engine).get_columns(table)}
    finally:
        engine.dispose()


def test_sync_adds_columns_missing_from_old_db(tmp_path):
    url = _make_old_db(tmp_path)

    applied = sync_missing_columns(url)

    # ORM 里有、老库里没有的列都应补上
    assert "workflow_analyses.project_id" in applied
    assert "workflow_analyses.requirement_id" in applied
    assert "workflow_analyses.requirement_analysis" in applied
    assert "workflow_analyses.function_hierarchy" in applied

    columns = _columns(url, "workflow_analyses")
    assert {"project_id", "requirement_id", "requirement_analysis", "function_hierarchy"} <= columns


def test_sync_keeps_existing_rows(tmp_path):
    url = _make_old_db(tmp_path)
    sync_missing_columns(url)

    engine = create_engine(url)
    try:
        with engine.connect() as conn:
            row = conn.execute(
                text("SELECT analysis_id, source_name, project_id FROM workflow_analyses")
            ).one()
    finally:
        engine.dispose()

    assert row[0] == "AN-1"
    assert row[1] == "冰球反推 prd.md"
    assert row[2] is None  # 新列留空，不做任何猜测性填充


def test_sync_is_idempotent(tmp_path):
    url = _make_old_db(tmp_path)
    assert sync_missing_columns(url)
    assert sync_missing_columns(url) == []


def test_sync_ignores_tables_that_do_not_exist(tmp_path):
    """只补已有表的列，不代替迁移去建表。"""
    url = f"sqlite:///{tmp_path / 'empty.db'}"
    assert sync_missing_columns(url) == []


def test_create_missing_tables_only_adds_new_tables(tmp_path):
    """新增功能表必须能被自动补建，且不影响已有表数据。"""
    from data.schema import create_missing_tables

    url = _make_old_db(tmp_path)
    created = create_missing_tables(url)

    assert "project_versions" in created
    assert "version_assets" in created
    # 已存在的表不会被重建，数据保留
    assert "workflow_analyses" not in created
    engine = create_engine(url)
    try:
        with engine.connect() as conn:
            assert conn.execute(text("SELECT COUNT(*) FROM workflow_analyses")).scalar() == 1
    finally:
        engine.dispose()

    # 幂等
    assert create_missing_tables(url) == []

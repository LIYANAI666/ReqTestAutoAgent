"""
P1-5 数据契约测试
验证 mindmap_versions 表可创建、追溯字段可写入、旧表结构仍可读写。
"""
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from data.entities.user_entity import Base
from data.entities.workflow_entity import (
    WorkflowAnalysisEntity,
    WorkflowTestCaseEntity,
    WorkflowMindMapEntity,
)
from data.entities.mindmap_version_entity import MindMapVersionEntity


def _session():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)()


def test_mindmap_version_and_trace_fields():
    """新表可建，用例追溯字段可持久化"""
    session = _session()
    try:
        session.add(MindMapVersionEntity(
            version_id="MV-001",
            map_id="MAP-001",
            analysis_id="AN-001",
            user_id="u-001",
            version_no=1,
            structure={"root": {"children": []}},
            map_data={"root": {}},
            is_confirmed=True,
        ))
        session.add(WorkflowTestCaseEntity(
            case_no="CASE-001",
            analysis_id="AN-001",
            user_id="u-001",
            test_point_id="TP-001",
            mindmap_version_id="MV-001",
            source_refs=[{"page": 1, "node_path": "登录/密码"}],
            generation_task_id="GT-001",
        ))
        session.commit()

        version = session.query(MindMapVersionEntity).one()
        assert version.to_dict()["structure"] == {"root": {"children": []}}

        case = session.query(WorkflowTestCaseEntity).one().to_dict()
        assert case["test_point_id"] == "TP-001"
        assert case["mindmap_version_id"] == "MV-001"
        assert case["source_refs"] == [{"page": 1, "node_path": "登录/密码"}]
        assert case["generation_task_id"] == "GT-001"
    finally:
        session.close()


def test_legacy_tables_still_readable():
    """旧表结构不受影响，原有字段仍可读写"""
    session = _session()
    try:
        session.add(WorkflowAnalysisEntity(
            id="a-001",
            analysis_id="AN-LEGACY",
            user_id="u-001",
            status="analyzed",
        ))
        session.add(WorkflowMindMapEntity(
            id="m-001",
            map_id="MAP-LEGACY",
            analysis_id="AN-LEGACY",
            user_id="u-001",
            total_nodes=3,
        ))
        session.commit()

        analysis = session.query(WorkflowAnalysisEntity).one()
        assert analysis.analysis_id == "AN-LEGACY"

        mind_map = session.query(WorkflowMindMapEntity).one().to_dict()
        assert mind_map["total_nodes"] == 3
        assert mind_map["current_version_id"] is None
        assert mind_map["version_no"] == 1
    finally:
        session.close()

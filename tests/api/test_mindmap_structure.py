"""P1-3 脑图业务结构与渲染快照分离测试。"""
from uuid import uuid4

MOCK_USER_ID = "test-user-001"


def _seed_analysis() -> str:
    from data.database import get_session
    from data.entities.workflow_entity import WorkflowAnalysisEntity

    analysis_id = f"AN-MS-{uuid4().hex[:8].upper()}"
    session = get_session()
    try:
        session.add(WorkflowAnalysisEntity(
            id=uuid4().hex,
            analysis_id=analysis_id,
            user_id=MOCK_USER_ID,
            source_type="text",
            source_name="需求文本",
            summary="摘要",
            test_points_data=[],
            status="analyzed",
        ))
        session.commit()
    finally:
        session.close()
    return analysis_id


def test_save_keeps_business_structure_separate(client):
    analysis_id = _seed_analysis()

    map_data = {
        "map_id": "MM-STRUCT-1",
        "title": "导图",
        "root_node": {
            "node_id": "root",
            "label": "根节点",
            "node_type": "root",
            "children": [
                {
                    "node_id": "n1",
                    "label": "购物车",
                    "node_type": "main_function",
                    "children": [],
                }
            ],
        },
    }
    structure = {
        "root_node": {
            "node_id": "root",
            "text": "根节点",
            "node_type": "root",
            "children": [
                {
                    "node_id": "n1",
                    "text": "购物车",
                    "node_type": "main_function",
                    "priority": "P1",
                    "children": [],
                }
            ],
        }
    }

    response = client.put(
        "/api/v1/workflow/mindmap",
        json={
            "analysis_id": analysis_id,
            "map_data": map_data,
            "structure": structure,
            "change_summary": "手工保存",
        },
    )
    assert response.status_code == 200, response.text

    from data.database import get_session
    from data.entities.mindmap_version_entity import MindMapVersionEntity

    session = get_session()
    try:
        version = (
            session.query(MindMapVersionEntity)
            .filter_by(analysis_id=analysis_id, user_id=MOCK_USER_ID)
            .order_by(MindMapVersionEntity.version_no.desc())
            .first()
        )
        assert version is not None
        # 业务结构：text + 稳定 node_id，不含渲染字段
        assert version.structure["root_node"]["text"] == "根节点"
        assert version.structure["root_node"]["node_id"] == "root"
        assert "label" not in version.structure["root_node"]
        # 渲染/展示数据：保留 label 结构
        assert version.map_data["root_node"]["label"] == "根节点"
    finally:
        session.close()

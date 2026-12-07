"""跨板块一致性：脑图结构变更向用例传播、分析编辑触发下游待同步"""
import uuid

import pytest

from services.consistency_service import (
    ANALYSIS_EDIT_REASON,
    diff_mindmap,
    get_consistency_service,
)

USER = "test-user-001"


def _node(node_id, label, node_type, children=None):
    return {
        "node_id": node_id,
        "label": label,
        "node_type": node_type,
        "children": children or [],
    }


def _map(root):
    return {"map_id": "MM-1", "root_node": root}


def _seed(analysis_id="AN-CONSIST", version_id=None):
    """写入一条分析 + 脑图 + 两条用例"""
    from data import session_scope
    from data.entities.testcase_entity import TestCaseEntity
    from data.entities.workflow_entity import WorkflowAnalysisEntity, WorkflowMindMapEntity
    from services.testcase_persistence import persist_generated_cases

    old_map = _map(
        _node(
            "root",
            "购物车",
            "root",
            [
                _node(
                    "m1",
                    "购物车管理",
                    "main_function",
                    [
                        _node("s1", "加入购物车", "sub_function", [_node("t1", "加购成功", "test_point")]),
                        _node("s2", "删除商品", "sub_function", [_node("t2", "删除成功", "test_point")]),
                    ],
                )
            ],
        )
    )

    with session_scope() as session:
        session.add(
            WorkflowAnalysisEntity(
                id=uuid.uuid4().hex,
                analysis_id=analysis_id,
                user_id=USER,
                source_type="text",
                source_name="购物车需求",
                version_id=version_id,
                summary="购物车支持加购与删除",
                test_points_data=[{"label": "加购成功", "priority": "P1"}],
                status="analyzed",
            )
        )
        session.add(
            WorkflowMindMapEntity(
                id=uuid.uuid4().hex,
                map_id="MM-1",
                analysis_id=analysis_id,
                user_id=USER,
                title="购物车",
                map_data=old_map,
                total_nodes=6,
            )
        )
        persist_generated_cases(
            session,
            [
                {
                    "case_no": "TC-0001",
                    "main_function": "购物车管理",
                    "sub_function": "加入购物车",
                    "priority": "P1",
                    "title": "加购成功",
                    "preconditions": "已登录",
                    "steps": ["点击加购"],
                    "expected_result": "购物车数量 +1",
                },
                {
                    "case_no": "TC-0002",
                    "main_function": "购物车管理",
                    "sub_function": "删除商品",
                    "priority": "P2",
                    "title": "删除成功",
                    "preconditions": "购物车有商品",
                    "steps": ["点击删除"],
                    "expected_result": "商品被移除",
                },
            ],
            analysis_id=analysis_id,
            user_id=USER,
            version_id=version_id,
        )
    return old_map


def _cases(analysis_id):
    from data import session_scope
    from data.entities.testcase_entity import TestCaseEntity

    with session_scope() as session:
        rows = (
            session.query(TestCaseEntity)
            .filter_by(analysis_id=analysis_id, user_id=USER)
            .order_by(TestCaseEntity.case_no.asc())
            .all()
        )
        return [
            {
                "case_no": r.case_no,
                "main_function": r.main_function,
                "sub_function": r.sub_function,
                "needs_update": bool(r.needs_update),
                "update_reason": r.update_reason,
            }
            for r in rows
        ]


def test_diff_detects_rename_by_node_id():
    old = _map(_node("root", "根", "root", [_node("m1", "旧主功能", "main_function")]))
    new = _map(_node("root", "根", "root", [_node("m1", "新主功能", "main_function")]))

    diff = diff_mindmap(old, new)

    assert diff["renamed"] == [
        {"level": "main_function", "from": "旧主功能", "to": "新主功能", "parent_label": "根"}
    ]
    assert diff["removed"] == []
    assert diff["added"] == []


def test_diff_detects_removed_and_added_without_shared_ids():
    old = _map(_node("root", "根", "root", [_node("m1", "旧功能", "main_function")]))
    new = _map(_node("root2", "根", "root", [_node("m2", "新功能", "main_function")]))

    diff = diff_mindmap(old, new)

    assert diff["renamed"] == []
    assert [item["label"] for item in diff["removed"]] == ["旧功能"]
    assert [item["label"] for item in diff["added"]] == ["新功能"]


@pytest.fixture
def seeded(client):
    """每个用例用独立 analysis_id，避免共享测试库的唯一约束冲突"""
    analysis_id = f"AN-{uuid.uuid4().hex[:8].upper()}"
    return analysis_id, _seed(analysis_id)


def test_rename_propagates_to_cases(seeded):
    analysis_id, old_map = seeded
    new_map = _map(
        _node(
            "root",
            "购物车",
            "root",
            [
                _node(
                    "m1",
                    "购物车管理",
                    "main_function",
                    [
                        _node("s1", "加入购物车", "sub_function", [_node("t1", "加购成功", "test_point")]),
                        _node("s2", "移除商品", "sub_function", [_node("t2", "删除成功", "test_point")]),
                    ],
                )
            ],
        )
    )

    impact = get_consistency_service().propagate_mindmap_changes(
        analysis_id, USER, old_map, new_map
    )

    assert impact["renamed"][0]["from"] == "删除商品"
    assert impact["renamed"][0]["to"] == "移除商品"
    assert impact["renamed"][0]["cases"] == 1

    cases = {c["case_no"]: c for c in _cases(analysis_id)}
    assert cases["TC-0002"]["sub_function"] == "移除商品"
    assert cases["TC-0001"]["sub_function"] == "加入购物车"


def test_removed_node_marks_cases_for_review(seeded):
    analysis_id, old_map = seeded
    new_map = _map(
        _node(
            "root",
            "购物车",
            "root",
            [
                _node(
                    "m1",
                    "购物车管理",
                    "main_function",
                    [
                        _node("s1", "加入购物车", "sub_function", [_node("t1", "加购成功", "test_point")]),
                    ],
                )
            ],
        )
    )

    impact = get_consistency_service().propagate_mindmap_changes(
        analysis_id, USER, old_map, new_map
    )

    assert impact["orphaned_cases"] == 1
    cases = {c["case_no"]: c for c in _cases(analysis_id)}
    assert cases["TC-0002"]["needs_update"] is True
    assert "删除" in cases["TC-0002"]["update_reason"]
    # 未删除的用例不受影响
    assert cases["TC-0001"]["needs_update"] is False


def test_mark_analysis_edited_flags_downstream(seeded):
    analysis_id, _ = seeded

    impact = get_consistency_service().mark_analysis_edited(analysis_id, USER)

    assert impact["affected_cases"] == 2
    assert impact["reason"] == ANALYSIS_EDIT_REASON

    from data import session_scope
    from data.entities.workflow_entity import WorkflowAnalysisEntity, WorkflowMindMapEntity

    with session_scope() as session:
        analysis = session.query(WorkflowAnalysisEntity).filter_by(analysis_id=analysis_id).first()
        mindmap = session.query(WorkflowMindMapEntity).filter_by(analysis_id=analysis_id).first()
        assert analysis.status == "edited"
        assert mindmap.needs_sync is True
        assert ANALYSIS_EDIT_REASON in mindmap.sync_reason

    assert all(c["needs_update"] for c in _cases(analysis_id))


def test_update_analysis_api_marks_downstream(client, seeded):
    """人工保存分析成果后，接口要直接回报下游影响，前端据此提示"""
    analysis_id, _ = seeded

    response = client.put(
        f"/api/v1/workflow/analyses/{analysis_id}",
        json={
            "summary": "购物车支持加购、删除与数量修改",
            "test_points": [
                {"label": "加购成功", "priority": "P1", "description": "数量 +1"},
                {"label": "数量可修改", "priority": "P2", "description": "改为 3 件"},
            ],
        },
    )

    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["impact"]["affected_cases"] == 2
    assert data["detail"]["analysis"]["summary"].startswith("购物车支持加购")
    assert len(data["detail"]["analysis"]["test_points"]) == 2
    assert data["detail"]["mindmap_needs_sync"] is True


def test_list_analyses_filters_by_version(client, seeded):
    from data import session_scope
    from data.entities.workflow_entity import WorkflowAnalysisEntity

    analysis_id, _ = seeded
    with session_scope() as session:
        row = session.query(WorkflowAnalysisEntity).filter_by(analysis_id=analysis_id).first()
        row.project_id = "PRJ-FILTER"
        row.version_id = "PV-FILTER"

    hit = client.get(
        "/api/v1/workflow/analyses", params={"project_id": "PRJ-FILTER", "version_id": "PV-FILTER"}
    ).json()["data"]["items"]
    assert [item["analysis_id"] for item in hit] == [analysis_id]
    assert hit[0]["version_id"] == "PV-FILTER"

    miss = client.get(
        "/api/v1/workflow/analyses", params={"version_id": "PV-OTHER"}
    ).json()["data"]["items"]
    assert miss == []

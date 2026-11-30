"""P0-3 用例双库合一回归测试：生成结果直接进入 test_cases（用例库）。"""
from uuid import uuid4

MOCK_USER_ID = "test-user-001"


def _seed_analysis() -> str:
    from data.database import get_session
    from data.entities.workflow_entity import WorkflowAnalysisEntity

    analysis_id = f"AN-P03-{uuid4().hex[:8].upper()}"
    session = get_session()
    try:
        session.add(WorkflowAnalysisEntity(
            id=uuid4().hex,
            analysis_id=analysis_id,
            user_id=MOCK_USER_ID,
            source_type="text",
            source_name="需求文本",
            project_id="proj-p03",
            requirement_id="REQ-P03",
            summary="摘要",
            test_points_data=[],
            status="analyzed",
        ))
        session.commit()
    finally:
        session.close()
    return analysis_id


def _case(case_no: str, **overrides):
    data = {
        "case_no": case_no,
        "main_function": "购物车",
        "sub_function": "添加商品",
        "priority": "P1",
        "title": f"添加商品成功-{case_no}",
        "preconditions": "已登录",
        "steps": ["打开商品详情", "点击加入购物车"],
        "expected_result": "购物车数量 +1",
        "test_result": "未执行",
        "test_point_id": "tp-1",
        "mindmap_version_id": "MV-P03",
        "source_refs": [{"type": "mindmap_node", "ref": "tp-1"}],
        "generation_task_id": "GR-P03",
    }
    data.update(overrides)
    return data


def test_duplicate_case_no_in_batch_gets_unique_numbers(client):
    analysis_id = _seed_analysis()
    from services.workflow_service import WorkflowService
    from data.database import get_session
    from data.entities.testcase_entity import TestCaseEntity

    WorkflowService()._replace_testcases(
        analysis_id,
        MOCK_USER_ID,
        [
            _case("TC-001", title="添加商品-正常"),
            _case("TC-001", title="添加商品-重复编号"),
        ],
    )

    session = get_session()
    try:
        rows = (
            session.query(TestCaseEntity)
            .filter_by(user_id=MOCK_USER_ID, analysis_id=analysis_id)
            .all()
        )
        case_nos = [row.case_no for row in rows]
        assert len(rows) == 2
        assert len(set(case_nos)) == 2
        assert len({row.test_id for row in rows}) == 2
    finally:
        session.close()


def test_generated_cases_write_into_library(client):
    analysis_id = _seed_analysis()
    from services.workflow_service import WorkflowService

    WorkflowService()._replace_testcases(analysis_id, MOCK_USER_ID, [_case("TC-001")])

    response = client.get("/api/v1/testcases/library", params={"keyword": "添加商品成功"})
    assert response.status_code == 200
    items = response.json()["items"]
    assert len(items) == 1
    item = items[0]
    assert item["case_no"] == "TC-001"
    assert item["main_function"] == "购物车"
    assert item["sub_function"] == "添加商品"
    assert item["test_point_id"] == "tp-1"
    assert item["mindmap_version_id"] == "MV-P03"
    assert item["generation_task_id"] == "GR-P03"
    assert item["project_id"] == "proj-p03"
    assert item["requirement_id"] == "REQ-P03"
    assert item["test_result"] == "未执行"


def test_regenerate_replaces_previous_batch(client):
    analysis_id = _seed_analysis()
    from services.workflow_service import WorkflowService

    service = WorkflowService()
    service._replace_testcases(analysis_id, MOCK_USER_ID, [_case("TC-001")])
    service._replace_testcases(
        analysis_id, MOCK_USER_ID, [_case("TC-001"), _case("TC-002")]
    )

    response = client.get("/api/v1/testcases/library", params={"page_size": 100})
    assert response.status_code == 200
    items = [
        item for item in response.json()["items"]
        if item.get("analysis_id") == analysis_id
    ]
    assert len(items) == 2
    assert sorted(item["case_no"] for item in items) == ["TC-001", "TC-002"]


def test_workflow_cases_api_reads_library(client):
    analysis_id = _seed_analysis()
    from services.workflow_service import WorkflowService

    WorkflowService()._replace_testcases(analysis_id, MOCK_USER_ID, [_case("TC-001")])

    response = client.get("/api/v1/workflow/cases", params={"analysis_id": analysis_id})
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["case_no"] == "TC-001"
    assert body["items"][0]["test_point_id"] == "tp-1"

"""P0-2 用户数据隔离回归测试。

覆盖 requirements / bugs / 旧 testcases 列表与详情 / 统计 接口，
以及 LangGraph 工作流任务的归属校验。
"""
import pytest

OTHER_USER = "other-user-999"
DEFAULT_USER = "test-user-001"

REQ_PAYLOAD = {
    "title": "隔离测试需求",
    "description": "描述",
    "content": "内容",
    "module": "模块",
    "project_id": "proj-isolation",
}

BUG_PAYLOAD = {
    "title": "隔离测试BUG",
    "description": "描述",
    "module": "模块",
    "bug_type": "功能缺陷",
    "severity": "HIGH",
    "status": "NEW",
    "reproduction_steps": ["步骤1"],
}

CASE_PAYLOAD = {
    "title": "隔离测试用例",
    "description": "描述",
    "test_type": "UI测试",
    "module": "模块",
    "requirement_id": "REQ-ISO",
    "project_id": "proj-isolation",
    "test_method": "等价类划分",
    "priority": "P1",
    "preconditions": [],
    "steps": [],
    "expected_result": "预期结果",
}


@pytest.fixture
def user_switcher(test_app):
    """在测试内临时切换 get_current_user_id 的返回值。"""
    from api.dependencies import get_current_user_id

    original = test_app.dependency_overrides[get_current_user_id]

    def switch(user_id: str) -> None:
        test_app.dependency_overrides[get_current_user_id] = lambda: user_id

    yield switch
    test_app.dependency_overrides[get_current_user_id] = original


def test_requirement_isolation(client, user_switcher):
    user_switcher(OTHER_USER)
    created = client.post("/api/v1/requirements/", json=REQ_PAYLOAD).json()
    requirement_id = created["data"]["requirement_id"]

    user_switcher(DEFAULT_USER)
    assert client.get(f"/api/v1/requirements/{requirement_id}").status_code == 404
    assert client.put(
        f"/api/v1/requirements/{requirement_id}", json={"title": "篡改"}
    ).status_code == 404
    assert client.delete(f"/api/v1/requirements/{requirement_id}").status_code == 404

    listed = client.get("/api/v1/requirements/").json()["items"]
    assert requirement_id not in [item["requirement_id"] for item in listed]


def test_bug_isolation(client, user_switcher):
    user_switcher(OTHER_USER)
    created = client.post("/api/v1/bugs/", json=BUG_PAYLOAD).json()
    bug_id = created["data"]["bug_id"]

    user_switcher(DEFAULT_USER)
    assert client.get(f"/api/v1/bugs/{bug_id}").status_code == 404
    assert client.put(f"/api/v1/bugs/{bug_id}/resolve").status_code == 404
    assert client.delete(f"/api/v1/bugs/{bug_id}").status_code == 404

    listed = client.get("/api/v1/bugs/").json()["items"]
    assert bug_id not in [item["bug_id"] for item in listed]


def test_legacy_testcase_isolation(client, user_switcher):
    user_switcher(OTHER_USER)
    created = client.post("/api/v1/testcases/", json=CASE_PAYLOAD).json()
    case_id = created["id"]

    user_switcher(DEFAULT_USER)
    assert client.get(f"/api/v1/testcases/{case_id}").status_code == 404
    assert client.put(f"/api/v1/testcases/{case_id}", json={"title": "篡改"}).status_code == 404
    assert client.delete(f"/api/v1/testcases/{case_id}").status_code == 404

    listed = client.get("/api/v1/testcases/").json()
    assert case_id not in [item["id"] for item in listed]

    stats = client.get("/api/v1/testcases/stats").json()
    assert stats["total"] == 0


def test_graph_task_owner_only(client, test_app):
    from orchestrator.graph.service import get_graph_service

    class _FakeGraphService:
        def get_status(self, task_id):
            return {
                "task_id": task_id,
                "user_id": OTHER_USER,
                "stage": "mindmap_review",
                "status": "awaiting_mindmap_review",
            }

    test_app.dependency_overrides[get_graph_service] = lambda: _FakeGraphService()
    try:
        assert client.get("/api/v1/workflow/graph/GR-ISOLATION").status_code == 404
        assert client.post(
            "/api/v1/workflow/graph/GR-ISOLATION/confirm", json={"decision": "confirm"}
        ).status_code == 404
        assert client.post(
            "/api/v1/workflow/graph/GR-ISOLATION/cancel"
        ).status_code == 404
    finally:
        test_app.dependency_overrides.pop(get_graph_service, None)

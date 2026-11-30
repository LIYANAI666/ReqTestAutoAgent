"""P4 用例 CRUD 接口测试"""
import pytest

MOCK_USER_ID = "test-user-001"


def _seed_case(**overrides):
    from core.models.base import Priority, TestCaseStatus
    from data.database import get_session
    from data.entities.testcase_entity import TestCaseEntity

    data = {
        "test_id": "AN-1-TC-0001",
        "case_no": "TC-0001",
        "analysis_id": "AN-1",
        "user_id": MOCK_USER_ID,
        "main_function": "购物车",
        "sub_function": "添加商品",
        "priority": Priority.P0,
        "status": TestCaseStatus.GENERATED,
        "test_type": "功能测试",
        "test_method": "场景法",
        "title": "未登录添加商品跳转登录",
        "preconditions": ["未登录状态"],
        "steps": ["打开商品详情", "点击加入购物车"],
        "expected_result": "跳转登录页并保留商品",
        "test_result": "未执行",
        "test_point_id": "tp-1",
        "needs_update": False,
        "is_deleted": False,
    }
    data.update(overrides)

    session = get_session()
    try:
        row = TestCaseEntity(**data)
        session.add(row)
        session.commit()
        return row.id
    finally:
        session.close()


@pytest.fixture()
def case_id():
    return _seed_case()


def test_list_cases(client, case_id):
    resp = client.get("/api/v1/workflow/cases")
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 1
    assert body["items"][0]["title"] == "未登录添加商品跳转登录"


def test_list_cases_filter_by_keyword_and_priority(client, case_id):
    resp = client.get("/api/v1/workflow/cases", params={"keyword": "未登录", "priority": "P0"})
    assert resp.status_code == 200
    assert resp.json()["total"] == 1

    resp = client.get("/api/v1/workflow/cases", params={"priority": "P3"})
    assert resp.json()["total"] == 0


def test_update_case(client, case_id):
    resp = client.patch(f"/api/v1/workflow/cases/{case_id}", json={"title": "新标题", "priority": "P1"})
    assert resp.status_code == 200
    assert resp.json()["title"] == "新标题"
    assert resp.json()["priority"] == "P1"


def test_update_case_rejects_invalid_priority(client, case_id):
    resp = client.patch(f"/api/v1/workflow/cases/{case_id}", json={"priority": "P9"})
    assert resp.status_code == 400


def test_update_unknown_case_returns_404(client):
    resp = client.patch("/api/v1/workflow/cases/999999", json={"title": "x"})
    assert resp.status_code == 404


def test_soft_delete_hides_case(client, case_id):
    resp = client.delete(f"/api/v1/workflow/cases/{case_id}")
    assert resp.status_code == 200
    assert client.get("/api/v1/workflow/cases").json()["total"] == 0

    resp = client.get("/api/v1/workflow/cases", params={"include_deleted": True})
    assert resp.json()["total"] == 1
    assert resp.json()["items"][0]["is_deleted"] is True


def test_batch_delete(client):
    first = _seed_case(case_no="TC-0001", test_id="AN-1-TC-0001")
    second = _seed_case(case_no="TC-0002", test_id="AN-1-TC-0002")

    resp = client.post("/api/v1/workflow/cases/batch-delete", json={"ids": [first, second]})
    assert resp.status_code == 200
    assert resp.json()["deleted"] == 2
    assert client.get("/api/v1/workflow/cases").json()["total"] == 0


def test_batch_delete_requires_ids(client):
    resp = client.post("/api/v1/workflow/cases/batch-delete", json={"ids": []})
    assert resp.status_code == 400

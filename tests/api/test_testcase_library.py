"""
测试用例库接口测试

重点回归本轮前端缺陷：历史接口必须返回顶层数组、批量创建必须返回 created_count。
"""
import pytest

API = "/api/v1/testcases/library"


def _case_payload(**overrides):
    payload = {
        "title": "登录主流程校验",
        "description": "验证正常登录与错误提示",
        "test_type": "功能测试",
        "test_method": "场景法",
        "priority": "P1",
        "module": "登录模块",
        "preconditions": ["已打开登录页"],
        "steps": ["输入账号密码", "点击登录"],
        "expected_result": "进入首页",
        "tags": ["sub:登录模块", "result:not_run"],
    }
    payload.update(overrides)
    return payload


class TestLibraryCreate:
    def test_create_returns_case_with_id(self, client):
        response = client.post(API, json=_case_payload())
        assert response.status_code == 200, response.text
        body = response.json()
        assert isinstance(body.get("id"), int)
        assert body["title"] == "登录主流程校验"
        assert body["tags"] == ["sub:登录模块", "result:not_run"]

    def test_list_contains_created_case(self, client):
        created = client.post(API, json=_case_payload()).json()

        body = client.get(API).json()
        assert body["total"] == 1
        assert body["items"][0]["test_id"] == created["test_id"]


class TestLibraryHistory:
    def test_history_returns_top_level_array(self, client):
        created = client.post(API, json=_case_payload()).json()

        response = client.get(f"{API}/{created['id']}/history")
        assert response.status_code == 200
        history = response.json()

        # 本轮修复点：后端返回顶层数组，不是 {"audits": [...]}
        assert isinstance(history, list)
        assert history, "创建用例后应至少有一条审计记录"
        assert history[0]["test_id"] == created["test_id"]
        assert "changed_at" in history[0]

    def test_history_of_unknown_case_returns_404(self, client):
        assert client.get(f"{API}/999999/history").status_code == 404


class TestLibraryBatch:
    def test_batch_create_returns_created_count(self, client):
        cases = [
            _case_payload(title="批量用例 A"),
            _case_payload(title="批量用例 B"),
        ]
        response = client.post(f"{API}/batch", json={"cases": cases})
        assert response.status_code == 200
        body = response.json()

        assert body["created_count"] == 2
        assert body["updated_count"] == 0
        assert body["failed_count"] == 0
        assert client.get(API).json()["total"] == 2

    def test_batch_upsert_existing_test_id(self, client):
        created = client.post(API, json=_case_payload()).json()

        response = client.post(
            f"{API}/batch",
            json={"cases": [_case_payload(test_id=created["test_id"], title="标题已更新")]},
        )
        body = response.json()
        assert body["created_count"] == 0
        assert body["updated_count"] == 1

        items = client.get(API).json()["items"]
        assert items[0]["title"] == "标题已更新"

    def test_batch_rejects_empty_list(self, client):
        assert client.post(f"{API}/batch", json={"cases": []}).status_code == 400

    def test_batch_reports_invalid_rows_without_failing_all(self, client):
        cases = [
            _case_payload(title="合法用例"),
            _case_payload(title="非法用例", priority="P9"),
        ]
        body = client.post(f"{API}/batch", json={"cases": cases}).json()

        assert body["created_count"] == 1
        assert body["failed_count"] == 1
        assert body["failed"][0]["index"] == 1

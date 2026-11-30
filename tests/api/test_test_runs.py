"""测试执行记录接口测试：创建批次、回填结果、统计聚合、用户隔离"""
import pytest
from fastapi.testclient import TestClient

from api.dependencies import get_current_user, get_current_user_id
from api.main import app
from services.auth_service import create_access_token

USER_ID = "test-user-001"
OTHER_USER = "test-user-002"

client = TestClient(app)
client.headers.update({"Authorization": f"Bearer {create_access_token(USER_ID)}"})


_MISSING = object()


@pytest.fixture(autouse=True)
def _override_auth():
    """临时覆盖鉴权，结束后恢复 conftest 设置的原始覆盖，避免影响其他测试模块"""
    previous_uid = app.dependency_overrides.get(get_current_user_id, _MISSING)
    previous_user = app.dependency_overrides.get(get_current_user, _MISSING)

    app.dependency_overrides[get_current_user_id] = lambda: USER_ID
    app.dependency_overrides[get_current_user] = lambda: {
        "user_id": USER_ID,
        "username": "testuser",
    }
    yield

    for dependency, previous in (
        (get_current_user_id, previous_uid),
        (get_current_user, previous_user),
    ):
        if previous is _MISSING:
            app.dependency_overrides.pop(dependency, None)
        else:
            app.dependency_overrides[dependency] = previous


def _create_suite() -> str:
    response = client.post(
        "/api/v1/testcases/suites",
        json={"name": "执行批次测试套件"},
    )
    assert response.status_code == 200, response.text
    return response.json()["suite_id"]


def _create_case() -> str:
    response = client.post(
        "/api/v1/testcases/",
        json={
            "title": "执行记录用例",
            "test_type": "功能测试",
            "test_method": "等价类划分",
            "priority": "P1",
            "expected_result": "登录成功",
        },
    )
    assert response.status_code == 200, response.text
    return response.json()["test_id"]


def _create_run(suite_id: str) -> str:
    response = client.post(
        "/api/v1/testcases/runs",
        json={"suite_id": suite_id, "environment": "test", "executor": "tester"},
    )
    assert response.status_code == 200, response.text
    return response.json()["run_id"]


def test_run_stats_update_and_finish():
    suite_id = _create_suite()
    test_id = _create_case()
    run_id = _create_run(suite_id)

    response = client.post(
        "/api/v1/testcases/executions",
        json={"test_id": test_id, "run_id": run_id, "status": "passed"},
    )
    assert response.status_code == 200, response.text

    detail = client.get("/api/v1/testcases/runs").json()
    run = next(item for item in detail if item["run_id"] == run_id)
    assert run["total_cases"] == 1
    assert run["passed_count"] == 1
    assert run["status"] == "in_progress"
    assert run["start_time"] is not None

    finished = client.post(f"/api/v1/testcases/runs/{run_id}/finish")
    assert finished.status_code == 200, finished.text
    assert finished.json()["status"] == "completed"
    assert finished.json()["end_time"] is not None


def test_execution_with_unknown_run_returns_404():
    test_id = _create_case()

    response = client.post(
        "/api/v1/testcases/executions",
        json={"test_id": test_id, "run_id": "TR-9999", "status": "passed"},
    )

    assert response.status_code == 404


def test_execution_with_invalid_status_returns_400():
    suite_id = _create_suite()
    test_id = _create_case()
    run_id = _create_run(suite_id)

    response = client.post(
        "/api/v1/testcases/executions",
        json={"test_id": test_id, "run_id": run_id, "status": "unknown"},
    )

    assert response.status_code == 400


def test_run_detail_returns_executions():
    suite_id = _create_suite()
    test_id = _create_case()
    run_id = _create_run(suite_id)
    client.post(
        "/api/v1/testcases/executions",
        json={"test_id": test_id, "run_id": run_id, "status": "failed"},
    )

    response = client.get(f"/api/v1/testcases/runs/{run_id}")

    assert response.status_code == 200, response.text
    detail = response.json()
    assert detail["run_id"] == run_id
    assert detail["failed_count"] == 1
    assert len(detail["executions"]) == 1
    assert detail["executions"][0]["test_id"] == test_id


def test_run_detail_unknown_returns_404():
    response = client.get("/api/v1/testcases/runs/TR-9999")

    assert response.status_code == 404


def test_runs_are_isolated_by_user():
    suite_id = _create_suite()
    run_id = _create_run(suite_id)

    app.dependency_overrides[get_current_user_id] = lambda: OTHER_USER
    app.dependency_overrides[get_current_user] = lambda: {
        "user_id": OTHER_USER,
        "username": "other",
    }

    visible = client.get("/api/v1/testcases/runs").json()
    assert all(item["run_id"] != run_id for item in visible)

    blocked = client.post(f"/api/v1/testcases/runs/{run_id}/finish")
    assert blocked.status_code == 404

    detail = client.get(f"/api/v1/testcases/runs/{run_id}")
    assert detail.status_code == 404

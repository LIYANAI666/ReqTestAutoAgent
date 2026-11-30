"""用户级任务模型接口测试：保存、读取、校验与用户隔离"""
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
    """临时覆盖鉴权，结束后恢复 conftest 设置的原始覆盖"""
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


def test_task_models_empty_by_default():
    response = client.get("/api/v1/llm/task-models")

    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["task_models"] == {}
    assert data["allowed_tasks"] == ["analysis", "generation", "vision"]


def test_save_and_read_task_models():
    response = client.put(
        "/api/v1/llm/task-models",
        json={"task_models": {"analysis": " deepseek-chat ", "generation": "deepseek-reasoner"}},
    )

    assert response.status_code == 200, response.text
    assert response.json()["data"]["task_models"] == {
        "analysis": "deepseek-chat",
        "generation": "deepseek-reasoner",
    }

    fetched = client.get("/api/v1/llm/task-models").json()["data"]
    assert fetched["task_models"]["analysis"] == "deepseek-chat"
    assert fetched["effective"]["analysis"] == "deepseek-chat"


def test_empty_value_clears_task_model():
    client.put(
        "/api/v1/llm/task-models",
        json={"task_models": {"analysis": "m1", "vision": "m2"}},
    )

    response = client.put(
        "/api/v1/llm/task-models",
        json={"task_models": {"analysis": "  "}},
    )

    assert response.status_code == 200, response.text
    saved = response.json()["data"]["task_models"]
    assert "analysis" not in saved
    assert saved["vision"] == "m2"


def test_unknown_task_key_returns_400():
    response = client.put(
        "/api/v1/llm/task-models",
        json={"task_models": {"unknown": "m1"}},
    )

    assert response.status_code == 400
    assert "不支持的任务类型" in response.json()["detail"]


def test_wrong_value_type_returns_400():
    response = client.put(
        "/api/v1/llm/task-models",
        json={"task_models": {"analysis": 123}},
    )

    assert response.status_code in (400, 422)


def test_task_models_are_isolated_by_user():
    client.put("/api/v1/llm/task-models", json={"task_models": {"analysis": "mine"}})

    app.dependency_overrides[get_current_user_id] = lambda: OTHER_USER
    app.dependency_overrides[get_current_user] = lambda: {
        "user_id": OTHER_USER,
        "username": "other",
    }

    other = client.get("/api/v1/llm/task-models").json()["data"]
    assert other["task_models"] == {}

    client.put("/api/v1/llm/task-models", json={"task_models": {"analysis": "other"}})

    app.dependency_overrides[get_current_user_id] = lambda: USER_ID
    app.dependency_overrides[get_current_user] = lambda: {
        "user_id": USER_ID,
        "username": "testuser",
    }

    mine = client.get("/api/v1/llm/task-models").json()["data"]
    assert mine["task_models"]["analysis"] == "mine"

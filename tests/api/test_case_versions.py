"""用例版本管理接口测试：版本记录、快照查询与回滚"""
import pytest
from fastapi.testclient import TestClient

from api.dependencies import get_current_user, get_current_user_id
from api.main import app
from services.auth_service import create_access_token

USER_ID = "test-user-001"
OTHER_USER = "test-user-002"
API = "/api/v1/testcases/library"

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


def _create_case(title: str = "版本测试用例") -> int:
    response = client.post(
        "/api/v1/testcases/",
        json={
            "title": title,
            "test_type": "功能测试",
            "test_method": "等价类划分",
            "priority": "P1",
            "expected_result": "登录成功",
        },
    )
    assert response.status_code == 200, response.text
    return response.json()["id"]


def test_create_records_first_version():
    case_id = _create_case()

    response = client.get(f"{API}/{case_id}/versions")

    assert response.status_code == 200, response.text
    versions = response.json()
    assert len(versions) == 1
    assert versions[0]["version"] == 1
    assert versions[0]["action"] == "create"


def test_update_records_new_version_and_snapshot():
    case_id = _create_case()

    updated = client.put(
        f"{API}/{case_id}",
        json={"title": "更新后的标题", "version": 1},
    )
    assert updated.status_code == 200, updated.text

    versions = client.get(f"{API}/{case_id}/versions").json()
    assert [item["version"] for item in versions] == [1, 2]

    v1 = client.get(f"{API}/{case_id}/versions/1").json()
    v2 = client.get(f"{API}/{case_id}/versions/2").json()
    assert v1["snapshot"]["title"] == "版本测试用例"
    assert v2["snapshot"]["title"] == "更新后的标题"


def test_rollback_restores_fields_and_creates_new_version():
    case_id = _create_case()
    client.put(f"{API}/{case_id}", json={"title": "更新后的标题", "version": 1})

    response = client.post(f"{API}/{case_id}/versions/1/rollback")

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["title"] == "版本测试用例"
    assert body["version"] == 3

    versions = client.get(f"{API}/{case_id}/versions").json()
    assert versions[-1]["action"] == "rollback"


def test_rollback_unknown_version_returns_404():
    case_id = _create_case()

    response = client.post(f"{API}/{case_id}/versions/99/rollback")

    assert response.status_code == 404


def test_versions_are_isolated_by_user():
    case_id = _create_case()

    app.dependency_overrides[get_current_user_id] = lambda: OTHER_USER
    app.dependency_overrides[get_current_user] = lambda: {
        "user_id": OTHER_USER,
        "username": "other",
    }

    assert client.get(f"{API}/{case_id}/versions").status_code == 404
    assert client.post(f"{API}/{case_id}/versions/1/rollback").status_code == 404

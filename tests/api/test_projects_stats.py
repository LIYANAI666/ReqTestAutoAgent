"""
项目统计与编辑/删除接口测试

验证 /projects/stats 的统计口径与 stage 推导，以及 PUT/DELETE 的校验与权限。
"""
from datetime import datetime

import pytest

from data.entities.project_entity import ProjectEntity
from data.entities.requirement_entity import RequirementModel

TEST_USER = "test-user-001"
OTHER_USER = "test-user-002"
API = "/api/v1/projects"


@pytest.fixture(autouse=True)
def clean_projects():
    from data import session_scope

    def _purge():
        with session_scope() as session:
            session.query(RequirementModel).delete()
            session.query(ProjectEntity).delete()

    _purge()
    yield
    _purge()


def _create_project(client, name="统计项目", description="用于统计口径验证"):
    response = client.post(API, json={"name": name, "description": description})
    assert response.status_code == 200, response.text
    return response.json()


def _stats(client):
    response = client.get(f"{API}/stats")
    assert response.status_code == 200
    return response.json()


def _add_requirement(project_id: str, user_id: str = TEST_USER):
    from data import session_scope

    with session_scope() as session:
        session.add(
            RequirementModel(
                id=f"REQ-{project_id}",
                requirement_id=f"REQ-{project_id}",
                title="登录需求",
                project_id=project_id,
                user_id=user_id,
                created_at=datetime.now(),
                updated_at=datetime.now(),
            )
        )


def _create_case(client, project_id: str):
    response = client.post(
        "/api/v1/testcases/library",
        json={
            "title": "登录主流程",
            "test_type": "功能测试",
            "test_method": "场景法",
            "priority": "P1",
            "project_id": project_id,
            "module": "登录模块",
        },
    )
    assert response.status_code == 200, response.text
    return response.json()


class TestProjectStats:
    def test_empty_stats(self, client):
        body = _stats(client)
        assert body["total"] == 0
        assert body["items"] == []

    def test_stage_awaiting_requirement(self, client):
        project = _create_project(client)

        body = _stats(client)
        assert body["total"] == 1
        item = body["items"][0]
        assert item["project_id"] == project["project_id"]
        assert item["requirement_count"] == 0
        assert item["testcase_count"] == 0
        assert item["stage"] == "awaiting_requirement"
        assert item["mindmap_status"] is None

    def test_stage_awaiting_cases_after_requirement(self, client):
        project = _create_project(client)
        _add_requirement(project["project_id"])

        item = _stats(client)["items"][0]
        assert item["requirement_count"] == 1
        assert item["testcase_count"] == 0
        assert item["stage"] == "awaiting_cases"
        assert item["last_activity_at"] is not None

    def test_stage_cases_ready_after_case_created(self, client):
        project = _create_project(client)
        _add_requirement(project["project_id"])
        _create_case(client, project["project_id"])

        item = _stats(client)["items"][0]
        assert item["requirement_count"] == 1
        assert item["testcase_count"] == 1
        assert item["stage"] == "cases_ready"


class TestProjectUpdate:
    def test_update_name_desc_status(self, client):
        project = _create_project(client)

        response = client.put(
            f"{API}/{project['project_id']}",
            json={"name": "新名称", "description": "新描述", "status": "archived"},
        )
        assert response.status_code == 200
        updated = response.json()
        assert updated["name"] == "新名称"
        assert updated["description"] == "新描述"
        assert updated["status"] == "archived"

    def test_reject_blank_name(self, client):
        project = _create_project(client)
        response = client.put(f"{API}/{project['project_id']}", json={"name": "   "})
        assert response.status_code == 422

    def test_reject_unknown_status(self, client):
        project = _create_project(client)
        response = client.put(f"{API}/{project['project_id']}", json={"status": "deleted"})
        assert response.status_code == 422

    def test_update_unknown_project(self, client):
        response = client.put(f"{API}/PRJ-NOT-EXIST", json={"name": "x"})
        assert response.status_code == 404

    def test_cannot_update_other_users_project(self, client):
        from api.dependencies import get_current_user_id
        from api.main import app

        project = _create_project(client)
        original = app.dependency_overrides[get_current_user_id]
        try:
            app.dependency_overrides[get_current_user_id] = lambda: OTHER_USER
            response = client.put(f"{API}/{project['project_id']}", json={"name": "劫持"})
            assert response.status_code == 403
        finally:
            app.dependency_overrides[get_current_user_id] = original


class TestProjectDelete:
    def test_delete_removes_from_stats(self, client):
        project = _create_project(client)

        response = client.delete(f"{API}/{project['project_id']}")
        assert response.status_code == 200
        assert response.json()["success"] is True
        assert _stats(client)["total"] == 0

    def test_delete_unknown_project(self, client):
        assert client.delete(f"{API}/PRJ-NOT-EXIST").status_code == 404

    def test_cannot_delete_other_users_project(self, client):
        from api.dependencies import get_current_user_id
        from api.main import app

        project = _create_project(client)
        original = app.dependency_overrides[get_current_user_id]
        try:
            app.dependency_overrides[get_current_user_id] = lambda: OTHER_USER
            assert client.delete(f"{API}/{project['project_id']}").status_code == 403
        finally:
            app.dependency_overrides[get_current_user_id] = original

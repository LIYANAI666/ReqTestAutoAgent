"""项目版本与版本资产接口回归测试

覆盖：版本 CRUD、文档/原型上传与解析、资产下载、版本概览、
删除保护（已有分析时不允许删版本）、跨用户隔离。
"""
import io
import uuid

import pytest

API = "/api/v1"


@pytest.fixture(autouse=True)
def upload_root(tmp_path, monkeypatch):
    """资产落盘到临时目录，避免污染 data/uploads"""
    monkeypatch.setenv("VERSION_UPLOAD_ROOT", str(tmp_path / "uploads"))
    yield


def _create_project(client, name="版本测试项目") -> str:
    response = client.post(f"{API}/projects", json={"name": name})
    assert response.status_code == 200, response.text
    return response.json()["project_id"]


def _create_version(client, project_id, name="V1.0 首版") -> str:
    response = client.post(
        f"{API}/projects/{project_id}/versions",
        json={"name": name, "code": "V1.0"},
    )
    assert response.status_code == 200, response.text
    return response.json()["data"]["version_id"]


def test_create_and_list_versions(client):
    project_id = _create_project(client)
    version_id = _create_version(client, project_id)

    response = client.get(f"{API}/projects/{project_id}/versions")
    assert response.status_code == 200
    items = response.json()["data"]["items"]
    assert [item["version_id"] for item in items] == [version_id]
    # 计数默认全 0，字段必须存在供前端直接渲染
    assert items[0]["requirement_count"] == 0
    assert items[0]["prototype_count"] == 0
    assert items[0]["analysis_count"] == 0


def test_upload_requirement_parses_text(client):
    project_id = _create_project(client)
    version_id = _create_version(client, project_id)

    files = {"file": ("prd.md", io.BytesIO("登录需支持手机号与验证码。".encode()), "text/markdown")}
    response = client.post(
        f"{API}/versions/{version_id}/assets", files=files, data={"kind": "requirement"}
    )
    assert response.status_code == 200, response.text
    asset = response.json()["data"]
    assert asset["kind"] == "requirement"
    assert asset["has_text"] is True

    detail = client.get(f"{API}/assets/{asset['asset_id']}").json()["data"]
    assert "手机号" in detail["content_text"]

    download = client.get(f"{API}/assets/{asset['asset_id']}/file")
    assert download.status_code == 200
    assert "手机号" in download.content.decode()


def test_upload_prototype_rejects_document(client):
    project_id = _create_project(client)
    version_id = _create_version(client, project_id)

    files = {"file": ("prd.md", io.BytesIO(b"abc"), "text/markdown")}
    response = client.post(
        f"{API}/versions/{version_id}/assets", files=files, data={"kind": "prototype"}
    )
    assert response.status_code == 400
    assert "原型图" in response.json()["detail"]


def test_overview_counts_assets(client):
    project_id = _create_project(client)
    version_id = _create_version(client, project_id)
    for name, payload, mime in (
        ("prd.md", b"req", "text/markdown"),
        ("page.png", b"\x89PNG\r\n", "image/png"),
    ):
        client.post(
            f"{API}/versions/{version_id}/assets",
            files={"file": (name, io.BytesIO(payload), mime)},
        )

    overview = client.get(f"{API}/versions/{version_id}/overview").json()["data"]
    assert overview["counts"]["requirement"] == 1
    assert overview["counts"]["prototype"] == 1
    assert overview["counts"]["analysis"] == 0


def test_delete_version_blocked_when_analysis_exists(client):
    from data import session_scope
    from data.entities.workflow_entity import WorkflowAnalysisEntity

    project_id = _create_project(client)
    version_id = _create_version(client, project_id)

    with session_scope() as session:
        session.add(
            WorkflowAnalysisEntity(
                id=uuid.uuid4().hex,
                analysis_id="AN-VERSION-GUARD",
                user_id="test-user-001",
                source_type="text",
                source_name="历史分析",
                project_id=project_id,
                version_id=version_id,
                summary="已存在分析",
                test_points_data=[],
                status="analyzed",
            )
        )

    response = client.delete(f"{API}/versions/{version_id}")
    assert response.status_code == 400
    assert "不能删除" in response.json()["detail"]


def test_version_isolation_between_users(client):
    project_id = _create_project(client)
    version_id = _create_version(client, project_id)

    from data import session_scope
    from data.entities.version_entity import ProjectVersionEntity

    with session_scope() as session:
        row = session.query(ProjectVersionEntity).filter_by(version_id=version_id).first()
        row.user_id = "another-user"
        row.project_id = project_id

    assert client.get(f"{API}/versions/{version_id}").status_code == 404


def test_overview_with_existing_analysis_does_not_detach(client):
    """概览里有分析记录时，序列化必须在会话内完成（否则 DetachedInstanceError）"""
    from data import session_scope
    from data.entities.workflow_entity import WorkflowAnalysisEntity

    project_id = _create_project(client)
    version_id = _create_version(client, project_id)
    with session_scope() as session:
        session.add(
            WorkflowAnalysisEntity(
                id=uuid.uuid4().hex,
                analysis_id=f"AN-{uuid.uuid4().hex[:8].upper()}",
                user_id="test-user-001",
                source_type="document",
                source_name="prd.md",
                project_id=project_id,
                version_id=version_id,
                summary="已有分析",
                test_points_data=[],
                status="analyzed",
            )
        )

    response = client.get(f"{API}/versions/{version_id}/overview")
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["counts"]["analysis"] == 1
    assert data["analyses"][0]["source_name"] == "prd.md"

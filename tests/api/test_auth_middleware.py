"""全局 Token 中间件验收：缺失/伪造令牌必须被拒绝"""
import pytest
from fastapi.testclient import TestClient

from services.auth_service import create_access_token

pytestmark = pytest.mark.api


@pytest.fixture()
def raw_client(test_app):
    """不带默认 Authorization 头的客户端，用于验证中间件"""
    return TestClient(test_app)


def test_missing_token_rejected(raw_client):
    response = raw_client.get("/api/v1/projects/")
    assert response.status_code == 401
    assert response.json()["success"] is False


def test_non_bearer_header_rejected(raw_client):
    response = raw_client.get(
        "/api/v1/projects/", headers={"Authorization": "Token abc"}
    )
    assert response.status_code == 401


def test_forged_token_rejected(raw_client):
    response = raw_client.get(
        "/api/v1/projects/", headers={"Authorization": "Bearer v1.forged.signature"}
    )
    assert response.status_code == 401


def test_valid_signed_token_accepted(raw_client):
    token = create_access_token("middleware-user-001")
    response = raw_client.get(
        "/api/v1/testcases/", headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 200


def test_health_endpoint_requires_no_token(raw_client):
    response = raw_client.get("/health")
    assert response.status_code == 200

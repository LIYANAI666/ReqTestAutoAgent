"""P0-1 鉴权回归测试：签名令牌生效、伪造/篡改/过期令牌被拒。"""
from services.auth_service import create_access_token

PROTECTED = "/api/v1/testcases/library"


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def test_legacy_forged_token_rejected(client):
    """旧格式 user_id.random 无法再伪造登录。"""
    response = client.get(PROTECTED, headers=_auth("test-user-001.deadbeef"))
    assert response.status_code == 401


def test_tampered_signature_rejected(client):
    """篡改签名后的令牌被拒绝。"""
    token = create_access_token("test-user-001")
    tampered = f"{token[:-3]}abc"
    response = client.get(PROTECTED, headers=_auth(tampered))
    assert response.status_code == 401


def test_expired_token_rejected(client, monkeypatch):
    """过期令牌被拒绝。"""
    from config.settings import settings

    monkeypatch.setattr(settings, "ACCESS_TOKEN_EXPIRE_MINUTES", -1)
    token = create_access_token("test-user-001")
    response = client.get(PROTECTED, headers=_auth(token))
    assert response.status_code == 401


def test_valid_signed_token_accepted(client):
    """合法签名令牌可通过中间件。"""
    token = create_access_token("test-user-001")
    response = client.get(PROTECTED, headers=_auth(token))
    assert response.status_code == 200

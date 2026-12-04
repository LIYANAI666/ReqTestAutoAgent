"""访客登录（登录页「跳过登录」）回归测试。

覆盖：签发真实 token、token 可访问受保护接口、账号幂等、开关关闭即拒绝。
"""
from config.settings import settings

GUEST_API = "/api/v1/auth/guest"
PROTECTED = "/api/v1/testcases/library"


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def test_guest_login_issues_token(client):
    """访客登录返回可用的 token 与 guest 身份。"""
    response = client.post(GUEST_API)
    assert response.status_code == 200

    body = response.json()
    assert body["success"] is True
    data = body["data"]
    assert data["token"]
    assert data["user"]["role"] == "guest"
    assert data["user"]["user_id"] == "U-GUEST0001"


def test_guest_token_can_access_protected_api(client):
    """访客 token 能通过业务接口的 token 校验（不是纯前端假登录）。"""
    token = client.post(GUEST_API).json()["data"]["token"]
    response = client.get(PROTECTED, headers=_auth(token))
    assert response.status_code == 200


def test_guest_login_is_idempotent(client):
    """反复跳过登录只产生一个访客账号。"""
    first = client.post(GUEST_API).json()["data"]["user"]["user_id"]
    second = client.post(GUEST_API).json()["data"]["user"]["user_id"]
    assert first == second == "U-GUEST0001"


def test_guest_login_disabled_returns_403(client, monkeypatch):
    """开关关闭后拒绝访客登录。"""
    monkeypatch.setattr(settings, "GUEST_LOGIN_ENABLED", False)
    response = client.post(GUEST_API)
    assert response.status_code == 403

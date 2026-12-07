"""
AI 模型配置接口测试

覆盖：
- 提供商目录的可配置/规划状态
- 创建、更新、删除、查询的返回契约与密钥保护（只返回掩码）
- 默认配置互斥、用户隔离
- 连接测试的成功/失败/超时分支（mock 网络，不发起真实请求）
"""
import requests
import pytest

from data.entities.llm_provider_entity import LLMProviderConfigEntity
from services.llm_provider_service import get_llm_provider_service

TEST_USER = "test-user-001"
OTHER_USER = "test-user-002"
PLAIN_KEY = "sk-test-1234567890abcd"
API = "/api/v1/llm/providers"


@pytest.fixture(autouse=True)
def clean_llm_configs():
    """每个用例前后清空模型配置表，避免跨用例污染"""
    from data import session_scope

    with session_scope() as session:
        session.query(LLMProviderConfigEntity).delete()
    yield
    with session_scope() as session:
        session.query(LLMProviderConfigEntity).delete()


def _payload(**overrides):
    payload = {
        "name": "OpenAI 测试配置",
        "provider": "openai",
        "base_url": "https://api.openai.com/v1",
        "model_name": "gpt-4o-mini",
        "api_key": PLAIN_KEY,
        "is_enabled": True,
        "is_default": True,
    }
    payload.update(overrides)
    return payload


def _create(client, **overrides):
    response = client.post(API, json=_payload(**overrides))
    assert response.status_code == 200, response.text
    return response.json()["data"]["config"]


class TestProviderCatalog:
    def test_catalog_marks_ollama_as_planned(self, client):
        response = client.get(f"{API}/catalog")
        assert response.status_code == 200
        data = response.json()["data"]
        providers = {item["provider"]: item for item in data["providers"]}
        assert providers["openai"]["status"] == "available"
        assert providers["ollama"]["status"] == "planned"

    def test_catalog_offers_other_model_entry(self, client):
        """列表里没有的服务要能通过「其他模型」接入"""
        providers = {
            item["provider"]: item for item in client.get(f"{API}/catalog").json()["data"]["providers"]
        }
        assert providers["custom"]["is_custom"] is True
        # 常见 OpenAI 兼容厂商也要能直接选
        for provider in ("deepseek", "moonshot", "zhipu", "siliconflow", "openrouter"):
            assert providers[provider]["status"] == "available"


class TestConfigState:
    """状态必须以验证结果为准：只填了 Key 不等于已配置"""

    def test_new_config_is_unverified_not_configured(self, client):
        config = _create(client)

        assert config["last_test_status"] == "untested"
        assert config["config_state"] == "unverified"
        assert config["is_usable"] is False
        assert config["missing_fields"] == []

    def test_missing_fields_make_it_incomplete(self, client):
        # 用「其他模型」（无预设 Base URL）才能真的留空
        config = _create(client, provider="custom", base_url="", model_name="")

        assert config["config_state"] == "incomplete"
        assert config["is_usable"] is False
        assert set(config["missing_fields"]) == {"base_url", "model_name"}

    def test_successful_test_promotes_to_verified(self, client, mocker):
        config = _create(client)
        mocked = mocker.patch("services.llm_provider_service.requests.post")
        mocked.return_value = mocker.Mock(status_code=200, text="ok")

        client.post(f"{API}/test", json={"config_id": config["config_id"]})

        latest = client.get(f"{API}/{config['config_id']}").json()["data"]["config"]
        assert latest["config_state"] == "verified"
        assert latest["is_usable"] is True

    def test_failed_test_marks_config_failed(self, client, mocker):
        config = _create(client)
        mocked = mocker.patch("services.llm_provider_service.requests.post")
        mocked.return_value = mocker.Mock(status_code=401, text="invalid api key")

        client.post(f"{API}/test", json={"config_id": config["config_id"]})

        latest = client.get(f"{API}/{config['config_id']}").json()["data"]["config"]
        assert latest["config_state"] == "failed"
        assert latest["is_usable"] is False

    def test_replacing_key_invalidates_previous_success(self, client, mocker):
        """换了 Key 之后不能还显示「已验证」—— 那是个假绿灯"""
        config = _create(client)
        mocked = mocker.patch("services.llm_provider_service.requests.post")
        mocked.return_value = mocker.Mock(status_code=200, text="ok")
        client.post(f"{API}/test", json={"config_id": config["config_id"]})

        updated = client.put(
            f"{API}/{config['config_id']}", json={"api_key": "sk-brand-new-0000000000wxyz"}
        ).json()["data"]["config"]

        assert updated["last_test_status"] == "untested"
        assert updated["config_state"] == "unverified"
        assert updated["is_usable"] is False
        assert updated["last_tested_at"] is None

    def test_changing_model_name_invalidates_previous_success(self, client, mocker):
        config = _create(client)
        mocked = mocker.patch("services.llm_provider_service.requests.post")
        mocked.return_value = mocker.Mock(status_code=200, text="ok")
        client.post(f"{API}/test", json={"config_id": config["config_id"]})

        updated = client.put(
            f"{API}/{config['config_id']}", json={"model_name": "gpt-4o"}
        ).json()["data"]["config"]

        assert updated["config_state"] == "unverified"

    def test_renaming_keeps_verification(self, client, mocker):
        """只改备注名不影响连通性结论"""
        config = _create(client)
        mocked = mocker.patch("services.llm_provider_service.requests.post")
        mocked.return_value = mocker.Mock(status_code=200, text="ok")
        client.post(f"{API}/test", json={"config_id": config["config_id"]})

        updated = client.put(
            f"{API}/{config['config_id']}", json={"name": "生产环境配置"}
        ).json()["data"]["config"]

        assert updated["config_state"] == "verified"
        assert updated["is_usable"] is True


class TestProviderCrud:
    def test_create_requires_api_key(self, client):
        response = client.post(API, json=_payload(api_key="   "))
        assert response.status_code == 400

    def test_create_never_returns_plaintext_key(self, client):
        config = _create(client)

        assert config["has_api_key"] is True
        assert config["key_mask"] == "sk-t****abcd"
        assert "api_key" not in config
        assert PLAIN_KEY not in str(config)

        from data import session_scope

        with session_scope() as session:
            row = session.query(LLMProviderConfigEntity).filter_by(id=config["config_id"]).one()
            assert row.api_key_encrypted != PLAIN_KEY
            assert row.api_key_encrypted.startswith("gAAAA")
            assert get_llm_provider_service().decrypt_key(row.api_key_encrypted) == PLAIN_KEY

    def test_only_one_default_config_per_user(self, client):
        first = _create(client, name="配置 A", is_default=True)
        second = _create(client, name="配置 B", is_default=True)

        items = client.get(API).json()["data"]["items"]
        defaults = [item for item in items if item["is_default"]]
        assert len(defaults) == 1
        assert defaults[0]["config_id"] == second["config_id"]

        first_after = client.get(f"{API}/{first['config_id']}").json()["data"]["config"]
        assert first_after["is_default"] is False

    def test_update_without_api_key_keeps_original_key(self, client):
        config = _create(client)

        response = client.put(
            f"{API}/{config['config_id']}",
            json={"name": "改名为生产配置", "api_key": ""},
        )
        assert response.status_code == 200
        updated = response.json()["data"]["config"]
        assert updated["name"] == "改名为生产配置"
        assert updated["key_mask"] == "sk-t****abcd"

        from data import session_scope

        with session_scope() as session:
            row = session.query(LLMProviderConfigEntity).filter_by(id=config["config_id"]).one()
            assert get_llm_provider_service().decrypt_key(row.api_key_encrypted) == PLAIN_KEY

    def test_update_replaces_key_when_provided(self, client):
        config = _create(client)
        response = client.put(
            f"{API}/{config['config_id']}",
            json={"api_key": "sk-new-key-0000000000wxyz"},
        )
        assert response.status_code == 200
        assert response.json()["data"]["config"]["key_mask"] == "sk-n****wxyz"

    def test_delete_then_get_returns_404(self, client):
        config = _create(client)

        assert client.delete(f"{API}/{config['config_id']}").status_code == 200
        assert client.get(f"{API}/{config['config_id']}").status_code == 404
        assert client.get(API).json()["total"] == 0

    def test_unknown_config_returns_404(self, client):
        assert client.get(f"{API}/missing-id").status_code == 404
        assert client.put(f"{API}/missing-id", json={"name": "x"}).status_code == 404
        assert client.delete(f"{API}/missing-id").status_code == 404


class TestProviderIsolation:
    def test_configs_are_scoped_to_current_user(self, client):
        from api.dependencies import get_current_user_id
        from api.main import app

        config = _create(client)
        original = app.dependency_overrides[get_current_user_id]
        try:
            app.dependency_overrides[get_current_user_id] = lambda: OTHER_USER
            assert client.get(API).json()["total"] == 0
            assert client.get(f"{API}/{config['config_id']}").status_code == 404
            assert client.delete(f"{API}/{config['config_id']}").status_code == 404
        finally:
            app.dependency_overrides[get_current_user_id] = original


class TestProviderConnection:
    def test_success_updates_last_test_status(self, client, mocker):
        config = _create(client)
        mocked = mocker.patch("services.llm_provider_service.requests.post")
        mocked.return_value = mocker.Mock(status_code=200, text="ok")

        response = client.post(f"{API}/test", json={"config_id": config["config_id"]})
        assert response.status_code == 200
        body = response.json()
        assert body["success"] is True
        assert body["data"]["status"] == "success"
        assert body["data"]["latency_ms"] is not None

        latest = client.get(f"{API}/{config['config_id']}").json()["data"]["config"]
        assert latest["last_test_status"] == "success"
        assert latest["last_tested_at"]

    def test_http_error_is_reported_as_failure(self, client, mocker):
        config = _create(client)
        mocked = mocker.patch("services.llm_provider_service.requests.post")
        mocked.return_value = mocker.Mock(status_code=401, text="invalid api key")

        body = client.post(f"{API}/test", json={"config_id": config["config_id"]}).json()
        assert body["success"] is False
        assert body["data"]["status"] == "failed"
        assert "HTTP 401" in body["data"]["message"]

    def test_timeout_is_reported_as_failure(self, client, mocker):
        config = _create(client)
        mocked = mocker.patch("services.llm_provider_service.requests.post")
        mocked.side_effect = requests.Timeout()

        body = client.post(f"{API}/test", json={"config_id": config["config_id"]}).json()
        assert body["data"]["status"] == "failed"
        assert "超时" in body["data"]["message"]

    def test_missing_model_skips_network_call(self, client, mocker):
        config = _create(client, base_url="", model_name="")
        mocked = mocker.patch("services.llm_provider_service.requests.post")

        body = client.post(f"{API}/test", json={"config_id": config["config_id"]}).json()
        assert body["data"]["status"] == "failed"
        assert "Base URL" in body["data"]["message"]
        mocked.assert_not_called()

    def test_disabled_config_still_testable(self, client, mocker):
        """禁用只影响调用链，不阻止用户手动测试连接"""
        config = _create(client, is_enabled=False)
        mocked = mocker.patch("services.llm_provider_service.requests.post")
        mocked.return_value = mocker.Mock(status_code=200, text="ok")

        body = client.post(f"{API}/test", json={"config_id": config["config_id"]}).json()
        assert body["data"]["status"] == "success"

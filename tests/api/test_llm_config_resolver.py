"""
用户默认模型解析测试

验证 LLM 调用链的配置回退语义：只有「默认 + 启用 + 参数完整 + 密钥可解密」
才返回用户配置，否则返回 None 交给调用方回退到全局配置。
"""
import pytest

from data.entities.llm_provider_entity import LLMProviderConfigEntity
from services.llm_config_resolver import resolve_user_llm_settings
from services.llm_provider_service import get_llm_provider_service

USER = "resolver-user-001"
PLAIN_KEY = "sk-resolver-abcdefgh1234"


@pytest.fixture(autouse=True)
def clean_configs():
    from data import session_scope

    with session_scope() as session:
        session.query(LLMProviderConfigEntity).delete()
    yield
    with session_scope() as session:
        session.query(LLMProviderConfigEntity).delete()


def _create(**overrides):
    payload = {
        "name": "默认模型",
        "provider": "custom",
        "base_url": "https://llm.example.com/v1",
        "model_name": "demo-model",
        "api_key": PLAIN_KEY,
        "is_enabled": True,
        "is_default": True,
    }
    payload.update(overrides)
    return get_llm_provider_service().create_config(USER, payload)


class TestResolveUserLLMSettings:
    def test_returns_decrypted_default_settings(self):
        created = _create()

        resolved = resolve_user_llm_settings(USER)

        assert resolved is not None
        assert resolved.config_id == created["config_id"]
        assert resolved.base_url == "https://llm.example.com/v1"
        assert resolved.model == "demo-model"
        assert resolved.api_key == PLAIN_KEY
        assert resolved.signature.startswith(f"{created['config_id']}:")

    def test_returns_none_without_user(self):
        _create()
        assert resolve_user_llm_settings(None) is None
        assert resolve_user_llm_settings("") is None

    def test_returns_none_when_disabled(self):
        _create(is_enabled=False)
        assert resolve_user_llm_settings(USER) is None

    def test_returns_none_when_not_default(self):
        _create(is_default=False)
        assert resolve_user_llm_settings(USER) is None

    def test_returns_none_when_model_missing(self):
        _create(model_name="")
        assert resolve_user_llm_settings(USER) is None

    def test_returns_none_when_base_url_missing(self):
        _create(base_url="")
        assert resolve_user_llm_settings(USER) is None

    def test_returns_none_when_cipher_corrupted(self):
        created = _create()

        from data import session_scope

        with session_scope() as session:
            row = session.query(LLMProviderConfigEntity).filter_by(id=created["config_id"]).one()
            row.api_key_encrypted = "broken-token"

        assert resolve_user_llm_settings(USER) is None

    def test_other_user_config_is_not_returned(self):
        _create()
        assert resolve_user_llm_settings("someone-else") is None

    def test_failed_config_is_skipped(self):
        """已知测试失败的配置不再拿去调用，避免每次都撞同一个坏 Key"""
        created = _create()

        from data import session_scope

        with session_scope() as session:
            row = session.query(LLMProviderConfigEntity).filter_by(id=created["config_id"]).one()
            row.last_test_status = "failed"
            row.last_test_message = "HTTP 401"

        assert resolve_user_llm_settings(USER) is None

    def test_untested_config_still_resolves(self):
        """未测试不算失败，不强制用户先点「测试连接」才能用"""
        created = _create()
        assert created["last_test_status"] == "untested"
        assert resolve_user_llm_settings(USER) is not None

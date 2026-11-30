"""模型配置安全验收：内网地址、非 http 协议与连通性测试拦截"""
import uuid

import pytest

pytestmark = pytest.mark.api

INTERNAL_URLS = [
    "http://127.0.0.1:11434/v1",
    "http://10.0.0.5/v1",
    "http://localhost:8000/v1",
]


def _payload(**overrides):
    data = {
        "name": "安全测试配置",
        "provider": "custom",
        "base_url": "https://api.example.com/v1",
        "model_name": "demo-model",
        "api_key": "sk-test-key",
    }
    data.update(overrides)
    return data


@pytest.mark.parametrize("url", INTERNAL_URLS)
def test_create_rejects_internal_base_url(client, url):
    response = client.post("/api/v1/llm/providers", json=_payload(base_url=url))
    assert response.status_code == 400


@pytest.mark.parametrize("url", ["ftp://api.example.com/v1", "javascript:alert(1)"])
def test_create_rejects_non_http_scheme(client, url):
    response = client.post("/api/v1/llm/providers", json=_payload(base_url=url))
    assert response.status_code == 400


def test_create_accepts_public_base_url(client):
    from data.database import get_session
    from data.entities.llm_provider_entity import LLMProviderConfigEntity

    response = client.post("/api/v1/llm/providers", json=_payload())
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    config_id = body["data"]["config"]["config_id"]

    session = get_session()
    try:
        session.query(LLMProviderConfigEntity).filter(
            LLMProviderConfigEntity.id == config_id
        ).delete()
        session.commit()
    finally:
        session.close()


def test_connection_reports_failure_for_internal_url(client):
    """历史数据中的内网地址，连通性测试必须直接失败且不发起请求"""
    from data.database import get_session
    from data.entities.llm_provider_entity import LLMProviderConfigEntity
    from services.llm_provider_service import get_llm_provider_service

    config_id = str(uuid.uuid4())
    encrypted_key = get_llm_provider_service().encrypt_key("sk-history-key")
    session = get_session()
    try:
        session.add(
            LLMProviderConfigEntity(
                id=config_id,
                user_id="test-user-001",
                name="历史内网配置",
                provider="custom",
                base_url="http://127.0.0.1:11434/v1",
                model_name="demo-model",
                api_key_encrypted=encrypted_key,
                key_mask="sk-***",
                is_enabled=True,
                is_default=False,
            )
        )
        session.commit()

        response = client.post(
            "/api/v1/llm/providers/test", json={"config_id": config_id}
        )
        assert response.status_code == 200
        body = response.json()
        assert body["success"] is False
        assert body["data"]["status"] == "failed"
        assert "内网" in body["data"]["message"] or "本机" in body["data"]["message"]
    finally:
        session.query(LLMProviderConfigEntity).filter(
            LLMProviderConfigEntity.id == config_id
        ).delete()
        session.commit()
        session.close()

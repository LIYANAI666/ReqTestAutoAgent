"""任务级模型路由测试：映射解析、覆盖生效、缓存隔离"""
from types import SimpleNamespace

import pytest

import integrations.llm.langchain_client as lc
from config.settings import Settings


class FakeClient:
    def __init__(self, api_key=None, model=None, base_url=None, **kwargs):
        self.api_key = api_key
        self.model = model
        self.base_url = base_url


@pytest.fixture(autouse=True)
def _isolate(monkeypatch):
    lc.reset_clients()
    lc._llm_user_context.set(None)
    monkeypatch.setattr(lc, "LLMClient", FakeClient)
    yield
    lc.reset_clients()
    lc._llm_user_context.set(None)


def test_task_model_overrides_parse():
    config = Settings(
        LLM_TASK_MODELS='{"analysis": "a-model", "generation": " g-model ", "bad": 1}'
    )
    assert config.task_model_overrides() == {
        "analysis": "a-model",
        "generation": "g-model",
    }


def test_task_model_overrides_invalid_json():
    assert Settings(LLM_TASK_MODELS="{oops").task_model_overrides() == {}
    assert Settings(LLM_TASK_MODELS='["a"]').task_model_overrides() == {}
    assert Settings(LLM_TASK_MODELS="").task_model_overrides() == {}


def test_user_config_uses_task_model(monkeypatch):
    resolved = SimpleNamespace(
        api_key="key-1",
        model="default-model",
        base_url="https://api.example.com/v1",
        signature="sig-1",
        config_id="cfg-1",
    )
    monkeypatch.setattr(
        "services.llm_config_resolver.resolve_user_llm_settings", lambda uid: resolved
    )
    monkeypatch.setattr(lc.settings, "LLM_TASK_MODELS", '{"generation": "gen-model"}')

    client = lc.get_llm_client("u1", task="generation")

    assert client.model == "gen-model"
    assert client.api_key == "key-1"
    assert client.base_url == "https://api.example.com/v1"


def test_default_task_keeps_default_model(monkeypatch):
    resolved = SimpleNamespace(
        api_key="key-1",
        model="default-model",
        base_url="https://api.example.com/v1",
        signature="sig-1",
        config_id="cfg-1",
    )
    monkeypatch.setattr(
        "services.llm_config_resolver.resolve_user_llm_settings", lambda uid: resolved
    )
    monkeypatch.setattr(lc.settings, "LLM_TASK_MODELS", '{"generation": "gen-model"}')

    assert lc.get_llm_client("u1").model == "default-model"
    assert lc.get_llm_client("u1", task="analysis").model == "default-model"


def test_client_cache_isolation_between_tasks(monkeypatch):
    resolved = SimpleNamespace(
        api_key="key-1",
        model="default-model",
        base_url="https://api.example.com/v1",
        signature="sig-1",
        config_id="cfg-1",
    )
    monkeypatch.setattr(
        "services.llm_config_resolver.resolve_user_llm_settings", lambda uid: resolved
    )
    monkeypatch.setattr(lc.settings, "LLM_TASK_MODELS", '{"generation": "gen-model"}')

    default_client = lc.get_llm_client("u1")
    gen_client = lc.get_llm_client("u1", task="generation")

    assert default_client is not gen_client
    assert lc.get_llm_client("u1") is default_client
    assert lc.get_llm_client("u1", task="generation") is gen_client


def test_global_fallback_uses_task_model(monkeypatch):
    monkeypatch.setattr(lc.settings, "LLM_TASK_MODELS", '{"analysis": "analysis-model"}')

    client = lc.get_llm_client(task="analysis")

    assert client.model == "analysis-model"
    assert lc.get_llm_client() is not client


def test_user_task_model_overrides_global(monkeypatch):
    resolved = SimpleNamespace(
        api_key="key-1",
        model="default-model",
        base_url="https://api.example.com/v1",
        signature="sig-1",
        config_id="cfg-1",
        task_models={"generation": "user-gen-model"},
    )
    monkeypatch.setattr(
        "services.llm_config_resolver.resolve_user_llm_settings", lambda uid: resolved
    )
    monkeypatch.setattr(lc.settings, "LLM_TASK_MODELS", '{"generation": "global-gen-model"}')

    client = lc.get_llm_client("u1", task="generation")

    assert client.model == "user-gen-model"
    assert client.api_key == "key-1"


def test_user_task_model_missing_task_falls_back_to_global(monkeypatch):
    resolved = SimpleNamespace(
        api_key="key-1",
        model="default-model",
        base_url="https://api.example.com/v1",
        signature="sig-1",
        config_id="cfg-1",
        task_models={"analysis": "user-analysis"},
    )
    monkeypatch.setattr(
        "services.llm_config_resolver.resolve_user_llm_settings", lambda uid: resolved
    )
    monkeypatch.setattr(lc.settings, "LLM_TASK_MODELS", '{"generation": "global-gen"}')

    assert lc.get_llm_client("u1", task="generation").model == "global-gen"
    assert lc.get_llm_client("u1").model == "default-model"


def test_task_model_normalize_validation():
    from services.llm_task_model_service import LLMTaskModelService

    normalize = LLMTaskModelService._normalize

    assert normalize({"analysis": " m1 ", "vision": ""}) == {"analysis": "m1"}
    assert normalize(None) == {}

    with pytest.raises(ValueError):
        normalize({"bad": "m1"})
    with pytest.raises(ValueError):
        normalize({"analysis": 123})
    with pytest.raises(ValueError):
        normalize({"analysis": "x" * 201})

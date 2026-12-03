"""P1-1 模型配置全覆盖：LLM 用户上下文解析单测。"""
from types import SimpleNamespace

import pytest

from integrations.llm import langchain_client as lc


@pytest.fixture(autouse=True)
def _clean_state():
    lc._user_llm_clients.clear()
    lc.reset_llm_user_context(lc.set_llm_user_context(None))
    yield
    lc._user_llm_clients.clear()


def _fake_resolved(user_id: str):
    return SimpleNamespace(
        signature=f"sig-{user_id}",
        config_id=f"cfg-{user_id}",
        model=f"model-{user_id}",
        base_url="http://fake-endpoint/v1",
        api_key=f"key-{user_id}",
    )


def test_context_user_is_used(monkeypatch):
    calls = []
    import services.llm_config_resolver as resolver

    monkeypatch.setattr(
        resolver,
        "resolve_user_llm_settings",
        lambda uid: calls.append(uid) or _fake_resolved(uid),
    )

    token = lc.set_llm_user_context("u-ctx")
    try:
        client = lc.get_llm_client()
    finally:
        lc.reset_llm_user_context(token)

    assert calls == ["u-ctx"]
    assert client.model == "model-u-ctx"
    assert client.api_key == "key-u-ctx"


def test_explicit_user_overrides_context(monkeypatch):
    calls = []
    import services.llm_config_resolver as resolver

    monkeypatch.setattr(
        resolver,
        "resolve_user_llm_settings",
        lambda uid: calls.append(uid) or _fake_resolved(uid),
    )

    token = lc.set_llm_user_context("u-ctx")
    try:
        client = lc.get_llm_client("u-explicit")
    finally:
        lc.reset_llm_user_context(token)

    assert calls == ["u-explicit"]
    assert client.model == "model-u-explicit"


def test_reset_restores_global_client(monkeypatch):
    fake_global = SimpleNamespace(model="global-model")
    monkeypatch.setattr(lc, "LLMClient", lambda: fake_global)
    monkeypatch.setattr(lc, "_llm_client", None)

    token = lc.set_llm_user_context("u-ctx")
    lc.reset_llm_user_context(token)

    assert lc.get_llm_client() is fake_global


def test_graph_nodes_bind_user_context():
    from orchestrator.graph.nodes import _bind_user_llm_context

    _bind_user_llm_context({"user_id": "u-graph"})
    assert lc.get_llm_user_context() == "u-graph"


def test_singleton_service_does_not_leak_first_user_model(monkeypatch):
    """服务是模块级单例，Agent 不能在 __init__ 里捕获客户端，否则首个用户的
    模型配置会泄漏给后续所有用户（跨租户串号：B 的调用打到 A 的账号与额度上）。
    """
    import services.bug_service as bug_module
    import services.llm_config_resolver as resolver

    monkeypatch.setattr(
        resolver,
        "resolve_user_llm_settings",
        lambda uid: _fake_resolved(uid) if uid else None,
    )
    monkeypatch.setattr(bug_module, "_bug_service", None)
    monkeypatch.setattr(lc, "_llm_client", None)

    service = bug_module.get_bug_service()  # 单例只构造一次

    def model_for(user_id: str) -> str:
        token = lc.set_llm_user_context(user_id)
        try:
            return service._correlator_agent._llm_client.model
        finally:
            lc.reset_llm_user_context(token)

    assert model_for("userA") == "model-userA"
    assert model_for("userB") == "model-userB"

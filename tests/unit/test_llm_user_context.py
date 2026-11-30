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

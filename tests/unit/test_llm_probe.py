"""LLM 探活工具的单元测试（全部用桩，不联网）"""
import pytest

from services.llm_provider_service import LLMProviderService
from tests import llm_probe


@pytest.fixture(autouse=True)
def _clear_cache():
    llm_probe.reset_probe_cache()
    yield
    llm_probe.reset_probe_cache()


@pytest.fixture
def _with_credentials(monkeypatch):
    monkeypatch.setattr(llm_probe.settings, "LLM_API_KEY", "sk-test", raising=False)
    monkeypatch.setattr(
        llm_probe.settings, "LLM_BASE_URL", "https://api.example.com/v1", raising=False
    )
    monkeypatch.setattr(llm_probe.settings, "LLM_MODEL", "test-model", raising=False)


def test_missing_api_key(monkeypatch):
    monkeypatch.setattr(llm_probe.settings, "LLM_API_KEY", "", raising=False)
    usable, reason = llm_probe.probe_llm()
    assert usable is False
    assert "LLM_API_KEY" in reason


def test_missing_base_url(monkeypatch):
    monkeypatch.setattr(llm_probe.settings, "LLM_API_KEY", "sk-test", raising=False)
    monkeypatch.setattr(llm_probe.settings, "LLM_BASE_URL", "", raising=False)
    usable, reason = llm_probe.probe_llm()
    assert usable is False
    assert "LLM_BASE_URL" in reason


def test_probe_success(monkeypatch, _with_credentials):
    monkeypatch.setattr(
        LLMProviderService,
        "_probe",
        staticmethod(lambda *a, **kw: {"status": "success", "latency_ms": 12}),
    )
    assert llm_probe.probe_llm() == (True, "LLM 可用")


def test_probe_insufficient_balance(monkeypatch, _with_credentials):
    monkeypatch.setattr(
        LLMProviderService,
        "_probe",
        staticmethod(
            lambda *a, **kw: {
                "status": "failed",
                "code": "insufficient_balance",
                "message": "HTTP 402：余额不足",
            }
        ),
    )
    usable, reason = llm_probe.probe_llm()
    assert usable is False
    assert "insufficient_balance" in reason


def test_probe_exception_is_not_error(monkeypatch, _with_credentials):
    def _boom(*a, **kw):
        raise RuntimeError("boom")

    monkeypatch.setattr(LLMProviderService, "_probe", staticmethod(_boom))
    usable, reason = llm_probe.probe_llm()
    assert usable is False
    assert "探活异常" in reason


def test_probe_cached(monkeypatch, _with_credentials):
    calls = {"n": 0}

    def _counted(*a, **kw):
        calls["n"] += 1
        return {"status": "success"}

    monkeypatch.setattr(LLMProviderService, "_probe", staticmethod(_counted))
    llm_probe.probe_llm()
    llm_probe.probe_llm()
    assert calls["n"] == 1

    llm_probe.probe_llm(force=True)
    assert calls["n"] == 2

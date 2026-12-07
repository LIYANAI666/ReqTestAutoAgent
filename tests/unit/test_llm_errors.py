"""LLM 错误分类单测（utils.llm_errors）。

真实场景驱动：DeepSeek 余额耗尽返回 402，前端此前只弹出
「Error code: 402 - Insufficient Balance」，用户既看不懂也不知道怎么办。
分类器要把这类异常翻译成「余额不足 + 去充值/换配置」的明确指引。
"""
import pytest

from utils.llm_errors import build_error_item, classify_llm_error


class _HttpError(Exception):
    """模拟带 status_code 的 SDK 异常（openai.APIStatusError 同构）。"""

    def __init__(self, message: str, status_code: int = 500):
        super().__init__(message)
        self.status_code = status_code


def test_402_is_insufficient_balance():
    exc = _HttpError("Error code: 402 - Insufficient Balance (request_id: abc)", 402)
    info = classify_llm_error(exc)
    assert info.code == "insufficient_balance"
    assert "余额" in info.title
    assert info.action == "recharge"
    assert info.retryable is False
    # 提示必须给出可执行动作，而不是复述原始报错
    assert "充值" in info.hint or "切换" in info.hint


def test_insufficient_quota_on_429_is_balance_not_rate_limit():
    """OpenAI 用 429 + insufficient_quota 表示配额耗尽，不能误判成限流。"""
    exc = _HttpError("429 You exceeded your current quota: insufficient_quota", 429)
    assert classify_llm_error(exc).code == "insufficient_balance"


def test_rate_limit():
    exc = _HttpError("429 Rate limit reached for requests", 429)
    info = classify_llm_error(exc)
    assert info.code == "rate_limited"
    assert info.retryable is True


def test_auth_failed():
    exc = _HttpError("401 Incorrect API key provided", 401)
    info = classify_llm_error(exc)
    assert info.code == "auth_failed"
    assert info.action == "update_config"


def test_model_not_found():
    exc = _HttpError("404 The model `deepseek-x` does not exist", 404)
    assert classify_llm_error(exc).code == "model_not_found"


def test_timeout_by_type_name():
    assert classify_llm_error(TimeoutError("read timed out")).code == "timeout"


def test_network_error():
    assert classify_llm_error(ConnectionError("connection refused")).code == "network"


def test_unknown_falls_back():
    info = classify_llm_error(ValueError("something odd"))
    assert info.code == "unknown"
    assert info.retryable is True


def test_status_parsed_from_text_when_no_attribute():
    """无 status_code 属性时从文本里抠状态码（requests 风格）。"""
    exc = RuntimeError("HTTP 402: {'error': 'Insufficient Balance'}")
    assert classify_llm_error(exc).code == "insufficient_balance"


def test_build_error_item_shape():
    item = build_error_item("parse_sources", _HttpError("402 Insufficient Balance", 402))
    assert item["node"] == "parse_sources"
    assert item["code"] == "insufficient_balance"
    assert item["title"] and item["hint"] and item["action"]
    assert item["retryable"] is False
    # 原始信息保留，便于排查
    assert "402" in item["reason"]


def test_not_configured_is_not_misread_as_auth_failure():
    """没有可用配置时，文案里带 api_key 也不能判成「Key 无效」。"""
    exc = ValueError(
        "未配置LLM API密钥。请设置环境变量OPENAI_API_KEY或在.env文件中配置LLM_API_KEY"
    )
    info = classify_llm_error(exc)
    assert info.code == "llm_not_configured"
    assert info.action == "update_config"
    assert info.retryable is False
    assert "AI 模型管理" in info.hint


def test_invalid_key_still_reports_auth_failed():
    """真的写错 Key 时仍归到鉴权失败，不要被 not_configured 抢走。"""
    exc = RuntimeError("Error code: 401 - {'error': {'message': 'Invalid API key'}}")
    assert classify_llm_error(exc).code == "auth_failed"

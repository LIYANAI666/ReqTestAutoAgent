"""LLM 调用错误分类：把底层异常翻译成用户看得懂、能照做的提示。

背景：LLM 调用失败时（余额不足、Key 失效、限流、超时），原始异常形如
``Error code: 402 - Insufficient Balance (request_id: ...)``，直接弹给用户
既看不懂也不知道该怎么办。本模块把异常归到有限几个类别，并为每类给出
标题、处置建议和建议动作，供 API 返回与前端弹窗使用。

分类不看异常类型（openai / requests / 自定义包装各不相同），只看
status_code 与错误文本，保证对任何 OpenAI 兼容端点都成立。
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import Any, Optional

# 从 "HTTP 402" / "Error code: 402" 里抠状态码
_STATUS_RE = re.compile(r"(?:http\s*|error\s*code:\s*)(\d{3})", re.IGNORECASE)

# 余额 / 配额类：DeepSeek 用 402，OpenAI 用 429 + insufficient_quota
_BALANCE_PATTERNS = (
    "insufficient balance",
    "insufficient_quota",
    "quota exceeded",
    "exceeded your current quota",
    "billing",
    "余额不足",
    "欠费",
    "配额不足",
)
_AUTH_PATTERNS = (
    "invalid api key",
    "invalid_api_key",
    "incorrect api key",
    "unauthorized",
    "authentication",
    "no api key",
    "api key",
    "鉴权失败",
    "密钥无效",
    "未授权",
)
# 压根没有可用配置（本地 .env 与用户配置都为空），区别于「Key 写错」的鉴权失败
_CONFIG_PATTERNS = (
    "未配置llm api密钥",
    "未配置 llm",
    "未配置模型",
    "no llm configured",
    "llm not configured",
    "api key is not set",
    "missing api key",
)
_RATE_PATTERNS = (
    "rate limit",
    "rate_limit",
    "too many requests",
    "requests per",
    "限流",
    "请求过于频繁",
)
_MODEL_PATTERNS = (
    "model not found",
    "model_not_found",
    "does not exist",
    "no such model",
    "invalid model",
    "模型不存在",
    "模型不可用",
)
_NETWORK_PATTERNS = (
    "connection",
    "connect",
    "network",
    "name resolution",
    "ssl",
    "proxy",
    "网络",
    "连接失败",
)
_TIMEOUT_PATTERNS = ("timeout", "timed out", "超时")


@dataclass(frozen=True)
class LLMErrorInfo:
    """一类 LLM 错误的用户可读描述。"""

    code: str
    title: str
    hint: str
    action: str  # recharge / update_config / retry / check_config / contact
    retryable: bool

    def to_dict(self) -> dict:
        return asdict(self)


_BY_CODE = {
    "insufficient_balance": LLMErrorInfo(
        code="insufficient_balance",
        title="模型账户余额不足",
        hint=(
            "调用模型时被服务商拒绝（余额/配额不足）。请前往模型服务商控制台充值，"
            "或在「AI 模型管理」中切换为其他可用的模型配置后重试。"
        ),
        action="recharge",
        retryable=False,
    ),
    "llm_not_configured": LLMErrorInfo(
        code="llm_not_configured",
        title="尚未配置 AI 模型",
        hint=(
            "当前没有可用的模型配置，生成类功能需要先接入模型。请前往「AI 模型管理」"
            "新增一个模型配置（填写服务商、模型名称与 API Key）并测试连接通过后重试。"
        ),
        action="update_config",
        retryable=False,
    ),
    "auth_failed": LLMErrorInfo(
        code="auth_failed",
        title="模型 API Key 无效",
        hint=(
            "模型服务返回鉴权失败。请在「AI 模型管理」中检查该配置的 API Key 是否正确、"
            "是否已过期，并点击「测试连接」确认可用。"
        ),
        action="update_config",
        retryable=False,
    ),
    "rate_limited": LLMErrorInfo(
        code="rate_limited",
        title="模型请求被限流",
        hint=(
            "短时间内请求过多，被模型服务商限流。请稍后重试；若频繁出现，"
            "可减少一次生成的用例数量或更换更高配额的模型。"
        ),
        action="retry",
        retryable=True,
    ),
    "model_not_found": LLMErrorInfo(
        code="model_not_found",
        title="模型名称不存在",
        hint=(
            "配置的模型名称在服务商侧不存在。请在「AI 模型管理」中核对模型名称"
            "（区分大小写与版本后缀）后重试。"
        ),
        action="update_config",
        retryable=False,
    ),
    "timeout": LLMErrorInfo(
        code="timeout",
        title="模型响应超时",
        hint=(
            "模型在限定时间内未返回结果。请稍后重试；若持续超时，"
            "可更换响应更快的模型，或减少单次生成的用例数量。"
        ),
        action="retry",
        retryable=True,
    ),
    "network": LLMErrorInfo(
        code="network",
        title="无法连接模型服务",
        hint=(
            "请求未能到达模型服务。请检查网络连通性与 base_url 配置是否正确"
            "（是否漏写 /v1、是否被代理拦截）。"
        ),
        action="check_config",
        retryable=True,
    ),
    "unknown": LLMErrorInfo(
        code="unknown",
        title="生成过程发生错误",
        hint="生成过程中发生未识别的错误，请稍后重试或联系管理员查看服务日志。",
        action="contact",
        retryable=True,
    ),
}


def _status_of(exc: Any) -> Optional[int]:
    """取 HTTP 状态码：优先异常属性，其次从文本里抠。"""
    for attr in ("status_code", "http_status", "code"):
        value = getattr(exc, attr, None)
        if isinstance(value, int) and 100 <= value <= 599:
            return value
    match = _STATUS_RE.search(str(exc) or "")
    return int(match.group(1)) if match else None


def _contains(text: str, patterns: tuple) -> bool:
    return any(pattern in text for pattern in patterns)


def classify_llm_error(exc: Any) -> LLMErrorInfo:
    """把异常归类为 ``LLMErrorInfo``；无法识别时返回 ``unknown``。"""
    text = str(exc or "").lower()
    status = _status_of(exc)

    # 先判「压根没配」：这类文本里常带 api_key 字样，不能误判成 Key 无效
    if _contains(text, _CONFIG_PATTERNS):
        return _BY_CODE["llm_not_configured"]
    # 余额/配额优先于其他判断：402 在多数兼容端点专指余额不足，
    # 而 429 + insufficient_quota 也属同类，不能误判成「限流」。
    if _contains(text, _BALANCE_PATTERNS) or status == 402:
        return _BY_CODE["insufficient_balance"]
    if _contains(text, _AUTH_PATTERNS) or status in (401, 403):
        return _BY_CODE["auth_failed"]
    if _contains(text, _RATE_PATTERNS) or status == 429:
        return _BY_CODE["rate_limited"]
    if _contains(text, _MODEL_PATTERNS) or status == 404:
        return _BY_CODE["model_not_found"]
    if _contains(text, _TIMEOUT_PATTERNS):
        return _BY_CODE["timeout"]
    if _contains(text, _NETWORK_PATTERNS):
        return _BY_CODE["network"]
    return _BY_CODE["unknown"]


def build_error_item(node: str, exc: Any) -> dict:
    """构造写进任务 ``errors`` 列表的结构化错误项。"""
    info = classify_llm_error(exc)
    return {
        "node": node,
        "reason": str(exc),
        "code": info.code,
        "title": info.title,
        "hint": info.hint,
        "action": info.action,
        "retryable": info.retryable,
    }


# 业务校验类失败（不是 LLM 异常，但同样需要给用户明确提示）
_BUSINESS_ERRORS = {
    "invalid_mindmap": LLMErrorInfo(
        code="invalid_mindmap",
        title="脑图结构不合法",
        hint="编辑后的脑图缺少必要节点或层级异常，请返回脑图重新调整后再提交。",
        action="retry",
        retryable=True,
    ),
    "empty_plan": LLMErrorInfo(
        code="empty_plan",
        title="测试计划为空",
        hint="未能从脑图中规划出测试点，通常是脑图节点描述为空。请返回审核步骤补充测试点内容后重新确认。",
        action="retry",
        retryable=True,
    ),
    "all_cases_invalid": LLMErrorInfo(
        code="all_cases_invalid",
        title="用例均未通过质量校验",
        hint="生成的用例全部未通过校验（缺字段、重复或与需求不符）。可重新生成，或先检查需求描述是否足够具体。",
        action="retry",
        retryable=True,
    ),
    "no_cases": LLMErrorInfo(
        code="no_cases",
        title="没有可落库的用例",
        hint="本次未生成任何用例。请确认需求内容完整后重新生成。",
        action="retry",
        retryable=True,
    ),
}


def build_business_error(node: str, code: str, reason: str) -> dict:
    """构造业务校验类失败项（脑图为空、计划为空、用例全无效等）。"""
    info = _BUSINESS_ERRORS.get(code) or _BY_CODE["unknown"]
    return {
        "node": node,
        "reason": reason,
        "code": info.code,
        "title": info.title,
        "hint": info.hint,
        "action": info.action,
        "retryable": info.retryable,
    }

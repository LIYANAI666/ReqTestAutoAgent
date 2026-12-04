"""真实 LLM 可用性探活，把「环境不可用」和「代码失败」区分开。

历史问题：`LLM_AVAILABLE = bool(settings.LLM_API_KEY)` 只看 key 是否存在。
当账户余额耗尽（HTTP 402）或 key 被吊销时，依赖真实 LLM 的用例照常执行并
失败，看起来像代码缺陷，实际是计费/凭据问题，容易误判。

这里做一次真实的轻量探活（max_tokens=1），结果按进程缓存，避免每个用例都
打一次网络请求。
"""
from __future__ import annotations

from typing import Optional, Tuple

from config.settings import settings

_cache: Optional[Tuple[bool, str]] = None


def probe_llm(force: bool = False) -> Tuple[bool, str]:
    """返回 (是否可用, 说明)。结果缓存在进程内，force=True 可强制重探。"""
    global _cache
    if _cache is not None and not force:
        return _cache

    if not settings.LLM_API_KEY:
        _cache = (False, "未配置 LLM_API_KEY")
        return _cache

    if not settings.LLM_BASE_URL:
        _cache = (False, "未配置 LLM_BASE_URL")
        return _cache

    from services.llm_provider_service import LLMProviderService

    try:
        result = LLMProviderService._probe(
            settings.LLM_BASE_URL.rstrip("/"),
            settings.LLM_API_KEY,
            settings.LLM_MODEL,
        )
    except Exception as exc:  # 探活自身异常不应让用例变成 error
        _cache = (False, f"LLM 探活异常：{exc}")
        return _cache

    if result.get("status") == "success":
        _cache = (True, "LLM 可用")
    else:
        code = result.get("code") or "unknown"
        _cache = (False, f"LLM 不可用（{code}）：{result.get('message')}")

    return _cache


def reset_probe_cache() -> None:
    """测试用：清空缓存，便于验证不同分支。"""
    global _cache
    _cache = None

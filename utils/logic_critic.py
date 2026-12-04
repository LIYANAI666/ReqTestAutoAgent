"""LLM 复核轮：兜住规则法（``utils.logic_conflicts``）抓不到的逻辑反转。

规则四通道（strong_reject / polarity / direction / synonym）是纯本地规则，对
「字面重合」有依赖。存在一类盲区：

  1. 称谓近义替换 —— 原文「主队」，用例写成「进攻方 / 领先方」这类原文未出现
     的说法，字面不重合，规则抓不到；
  2. 中英标识错位 —— 原文中文称谓与英文标识（HOME/AWAY）不共现，别名表建不起来；
  3. 复杂句式隐式反转 —— 「当 X 不满足时才 Y」这类双重否定 / 条件倒装，极性
     抽取可能误判。

这类错误在结构校验、锚点校验、规则极性里都可能是满分，只能靠「读懂语义」的
LLM 复核来兜。成本高（每用例一次 LLM 调用），故：

  - 默认关闭（``settings.LOGIC_CRITIC_ENABLED``）；
  - 全量用例送复核（不按规则命中与否过滤，因为复核要抓的恰是规则漏掉的那批）；
  - 任何失败（无 key / 网络 / 超时 / JSON 解析）都静默降级为空结果，绝不阻断主链路；
  - 产物并入 ``report["logic"]["critic"]``，用独立 ``kind="llm_critic"`` 标记，
    不与规则通道冲突计数混算，避免污染既有基线。
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Dict, List, Optional

try:
    from config.settings import settings
except Exception:  # 单元测试环境可能缺少 .env，容忍导入失败
    settings = None  # type: ignore[assignment]

try:  # 与项目其余模块一致用 loguru，确保告警能落到服务日志
    from utils.logger import get_logger

    logger = get_logger(__name__)
except Exception:  # 兜底：loguru 不可用时退回标准 logging
    logger = logging.getLogger(__name__)  # type: ignore[assignment]

# 复核轮默认不启用。启用后 LLM 调用失败也只告警不抛错。
_JSON_RE = re.compile(r"\{[\s\S]*\}|\[[\s\S]*\]")

_SYSTEM_PROMPT = (
    "你是一名严谨的测试用例评审专家，负责核对「测试用例的预期」是否与「产品需求」"
    "发生逻辑反转（语义读反）。\n"
    "逻辑反转的典型表现：需求说「A 被允许/默认开启」，用例却写「A 被禁止/不执行」；"
    "需求说「主队受罚时客队获得优势」，用例却写「客队受罚时主队获得优势」；"
    "把「主队」改写成「进攻方/领先方」等近义称谓后主体被对调等。\n"
    "你只输出 JSON，不要输出任何解释文字。"
)


def _critic_payload(
    requirement_text: str, case: Dict[str, Any], max_chars: int = 8000
) -> str:
    """把单条用例与需求原文拼成给 LLM 的 prompt。

    注意：这里**不能用** ``extract_rule_clauses``——它只保留带模态词（可/禁止）
    的条款，会把「主队受罚→客队显示 Power Play」这类无模态词的归属绑定规则
    整段丢掉。复核轮存在的意义正是补规则法的盲区，若复用其过滤逻辑就等于
    继承同一盲区（实测：过滤后 2 段需求只剩 1 条「均可修正」，Power Play 规则
    完全不可见，导致明显反转也判不出）。因此这里喂原文，让模型自行定位。
    """
    body = (requirement_text or "").strip()
    truncated = ""
    if len(body) > max_chars:
        body = body[:max_chars]
        truncated = "\n（需求原文过长已截断，仅提供前半部分）"

    title = str(case.get("title") or "").strip()
    preconditions = str(case.get("preconditions") or "").strip()
    expected = str(case.get("expected_result") or "").strip()
    steps = case.get("steps")
    steps_text = ""
    if isinstance(steps, (list, tuple)):
        steps_text = "\n".join(
            f"  {i}. {s}" for i, s in enumerate(steps, 1) if str(s).strip()
        )
    elif isinstance(steps, str):
        steps_text = steps.strip()

    return (
        "请判断下面的测试用例是否把产品需求读反了（逻辑反转）。\n"
        "先从需求中找到与该用例相关的规定，再核对用例的预期是否与之一致。\n\n"
        f"【产品需求原文】\n{body}{truncated}\n\n"
        f"【测试用例】\n标题：{title}\n"
        f"前置条件：{preconditions or '（无）'}\n"
        f"步骤：\n{steps_text or '（无）'}\n"
        f"预期结果：{expected or '（无）'}\n\n"
        '只输出如下 JSON：\n'
        '{"is_reversal": true/false, "reason": "一句话说明，若非反转则为空字符串",'
        ' "confidence": "high/medium/low"}'
    )


def _parse_result(raw: str) -> Optional[Dict[str, Any]]:
    """从 LLM 响应中解析复核结论；解析失败返回 None（视为无反转）。"""
    match = _JSON_RE.search(raw or "")
    if not match:
        return None
    try:
        data = json.loads(match.group())
    except (json.JSONDecodeError, ValueError):
        logger.warning("LLM 复核轮返回非 JSON，已忽略: %.120s", raw)
        return None
    if not isinstance(data, dict):
        return None
    is_reversal = bool(data.get("is_reversal"))
    return {
        "is_reversal": is_reversal,
        "reason": str(data.get("reason") or "").strip(),
        "confidence": str(data.get("confidence") or "medium").strip(),
    }


def run_logic_critic(
    cases: List[Dict[str, Any]],
    requirement_text: str,
    user_id: Optional[str] = None,
    task: Optional[str] = "analysis",
) -> Dict[str, Any]:
    """对全量用例跑一遍 LLM 复核，返回可并入 ``report["logic"]["critic"]`` 的结果。

    任何异常都捕获并降级为空结果，保证调用方无需 try/except。
    """
    empty: Dict[str, Any] = {
        "enabled": False,
        "checked": 0,
        "reversal_count": 0,
        "findings": [],
        "error": None,
        "errors": [],
    }

    if settings is None or not getattr(settings, "LOGIC_CRITIC_ENABLED", False):
        return empty

    case_list = [c for c in cases if isinstance(c, dict)]
    if not case_list or not (requirement_text or "").strip():
        empty["enabled"] = True
        return empty

    try:
        from integrations.llm.langchain_client import get_llm_client

        client = get_llm_client(user_id=user_id, task=task)
    except Exception as exc:  # 客户端构建失败（如无 key）→ 静默降级
        logger.warning("LLM 复核轮跳过：客户端初始化失败: %s", exc)
        empty["enabled"] = True
        empty["error"] = str(exc)
        return empty

    findings: List[Dict[str, Any]] = []
    errors: List[str] = []
    checked = 0
    for case in case_list:
        try:
            raw = client.generate(
                _critic_payload(requirement_text, case),
                system_message=_SYSTEM_PROMPT,
                temperature=0.0,
            )
            result = _parse_result(raw)
        except Exception as exc:  # 单条失败不阻断整体
            case_tag = case.get("case_no") or case.get("title")
            # 记录失败原因（如 402 余额不足 / 401 鉴权失败 / 超时），
            # 否则「检查 0 条」会被误读成「没有反转」，掩盖真实故障。
            if len(errors) < 3:
                errors.append(f"{case_tag}: {type(exc).__name__}: {exc}")
            logger.warning(f"LLM 复核轮单条调用失败（case={case_tag}）: {exc}")
            continue
        checked += 1
        if result and result["is_reversal"]:
            findings.append(
                {
                    "case": case.get("case_no") or case.get("title"),
                    "title": case.get("title"),
                    "kind": "llm_critic",
                    "reason": result["reason"],
                    "confidence": result["confidence"],
                }
            )

    return {
        "enabled": True,
        "checked": checked,
        "reversal_count": len(findings),
        "findings": findings,
        "error": errors[0] if errors and checked == 0 else None,
        "errors": errors,
    }

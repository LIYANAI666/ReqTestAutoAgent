"""LLM 结构化输出工具：JSON 提取、Pydantic 校验与一次修复重试。"""
import json
import re
from typing import Any, Callable, Dict, Optional, Tuple, Type, TypeVar

from pydantic import BaseModel, ValidationError

from utils.logger import get_logger

logger = get_logger(__name__)

ModelT = TypeVar("ModelT", bound=BaseModel)

_FENCE_PREFIX = re.compile(r"^```[a-zA-Z]*\s*")
_FENCE_SUFFIX = re.compile(r"\s*```$")


def extract_json(text: str) -> Any:
    """从 LLM 文本中提取 JSON，容忍 markdown 围栏与前后说明文字"""
    if not text:
        return None
    candidate = text.strip()
    if candidate.startswith("```"):
        candidate = _FENCE_PREFIX.sub("", candidate)
        candidate = _FENCE_SUFFIX.sub("", candidate).strip()

    try:
        return json.loads(candidate)
    except json.JSONDecodeError:
        pass

    # 取最先出现的 { 或 [，用对应闭合符从尾部截取（避免数组中的对象被优先匹配）
    candidates = []
    for open_ch, close_ch in (("[", "]"), ("{", "}")):
        start = candidate.find(open_ch)
        if start != -1:
            candidates.append((start, close_ch))
    for start, close_ch in sorted(candidates):
        end = candidate.rfind(close_ch)
        if end > start:
            try:
                return json.loads(candidate[start:end + 1])
            except json.JSONDecodeError:
                continue
    return None


def parse_model(text: str, model: Type[ModelT]) -> Optional[ModelT]:
    """解析并校验为 Pydantic 模型，失败返回 None"""
    data = extract_json(text)
    if data is None:
        return None
    try:
        return model.model_validate(data)
    except ValidationError:
        return None


def _repair_prompt(prompt: str, raw: str, error: str) -> str:
    excerpt = (raw or "")[:2000]
    return f"""{prompt}

你上一次的输出无法通过结构校验，错误原因：{error}
上一次输出：
{excerpt}

请重新输出完整、合法的 JSON，不要包含 markdown 围栏或解释文字。"""


def generate_with_repair(
    generate_fn: Callable[[str], str],
    prompt: str,
    model: Type[ModelT],
    *,
    max_repair: int = 1,
) -> Tuple[Optional[ModelT], Dict[str, Any]]:
    """生成 → 解析 → 校验；失败时追加纠错指令重试。

    Args:
        generate_fn: 接收 prompt 返回文本的生成函数（如 llm.generate）
        prompt: 原始提示词
        model: 目标 Pydantic 模型
        max_repair: 修复重试次数

    Returns:
        (模型实例或 None, 指标) ；指标包含 attempts / repaired / error，不抛异常
    """
    metrics: Dict[str, Any] = {"attempts": 0, "repaired": False, "error": ""}
    current_prompt = prompt
    last_error = ""

    for attempt in range(max_repair + 1):
        metrics["attempts"] = attempt + 1
        raw = generate_fn(current_prompt) or ""
        data = extract_json(raw)

        if data is not None:
            try:
                return model.model_validate(data), metrics
            except ValidationError as exc:
                last_error = f"字段校验失败：{exc.errors()[:3]}"
        else:
            last_error = "未找到可解析的 JSON"

        if attempt < max_repair:
            metrics["repaired"] = True
            current_prompt = _repair_prompt(prompt, raw, last_error)
            logger.warning(f"结构化输出校验失败，触发修复重试: {last_error}")

    metrics["error"] = last_error
    return None, metrics

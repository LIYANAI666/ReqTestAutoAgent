"""需求事实卡：从需求原文抽取可核对的「锚点」，供生成与校验共用。

解决的问题（真实冒烟暴露）：
    21k 字 PRD 被压缩成测试点后，具体参数在压缩中丢失；用例生成阶段只看到
    测试点描述、看不到原文，于是用通用体育记分产品的先验补齐，产出
    「3950ms 七段动画」被写成「5 秒三段」、「GOAL 上限 99」被写成「5」、
    「20 秒罚时」这类原文不存在的参数。

    本模块只做两件事：
    1. extract_fact_sheet()：把原文中的「数字+单位」「英文标识」抽成锚点清单；
    2. audit_cases()：检查用例是否沿用这些锚点、是否引入了原文没有的度量或标识。

设计约束：
    - 纯函数、无 IO、无 LLM，可单测；
    - 抽不准时宁可不报（只把高置信模式计入），避免把正常用例判成问题。
"""
import re
from typing import Any, Dict, Iterable, List, Optional, Tuple

# 时间/数量类单位：这类数字一旦与原文不符，几乎必然是模型编造的参数
_UNIT_ALIASES: Dict[str, Tuple[str, float]] = {
    "ms": ("ms", 1.0),
    "毫秒": ("ms", 1.0),
    "s": ("s", 1.0),
    "秒": ("s", 1.0),
    "min": ("s", 60.0),
    "分钟": ("s", 60.0),
    "分": ("s", 60.0),
    "小时": ("s", 3600.0),
    "字符": ("char", 1.0),
    "个字符": ("char", 1.0),
    "节": ("period", 1.0),
    "次": ("time", 1.0),
    "%": ("pct", 1.0),
    "px": ("px", 1.0),
}

_NUM_UNIT_RE = re.compile(
    r"(?<![0-9.])(\d+(?:\.\d+)?)\s*(ms|毫秒|秒|s|分钟|min|分|小时|字符|个字符|节|次|%|px)"
)
_CLOCK_RE = re.compile(r"(?<![0-9])(\d{1,2}):([0-5]\d)(?:\.(\d))?(?![0-9])")
# 无单位的上限/默认值（如「SOG 上限为 9999」「进球上限为 99」）：这类参数最容易在
# 压缩中丢失，用例常写成「上限」而不带数字，必须单独抽出来才能发现。
_LIMIT_RE = re.compile(
    r"(上限|下限|默认|最多|最少|不少于|不超过|范围为)[^0-9\n]{0,8}?(\d{1,6})(?![\d.])"
)

# 英文标识：全大写短语（HOME / POWER PLAY）、Title Case 多词（Add Only）、
# 以及带冒号的大写组合（MM:SS），这三类基本是产品里真实存在的界面文案/字段名
_CAPS_RE = re.compile(r"\b[A-Z][A-Z0-9]{1,}(?: [A-Z][A-Z0-9]{1,})*\b")
_TITLE_RE = re.compile(r"\b[A-Z][a-z]+(?: [A-Z][a-z]+)+\b")
_COLON_LABEL_RE = re.compile(r"\b[A-Z]{2,}:[A-Z]{2,}(?:\.[a-z])?\b")

# 英文标识噪声：不是产品文案的通用缩写
_LABEL_STOP = {
    "AI", "API", "JSON", "HTTP", "HTTPS", "URL", "ID", "OK", "NA", "TODO", "PRD",
    "SQL", "UI", "UX", "IOS", "APP", "SDK", "CPU", "RAM", "TC", "UTC", "GBK",
    "CSV", "PDF", "DOCX", "PNG", "JPG", "MP4", "WIFI", "SSID", "P0", "P1", "P2", "P3",
}

# 虚构实体模式：模型在没有原文依据时常生成的占位实体（A队 / 运动A / 球员甲 / 5打3）
_FABRICATED_PATTERNS = [
    re.compile(r"[A-Za-zＡ-Ｚ]队"),
    re.compile(r"运动[A-Za-zＡ-Ｚ]"),
    re.compile(r"赛事[A-Za-zＡ-Ｚ]"),
    re.compile(r"联赛[A-Za-zＡ-Ｚ]"),
    re.compile(r"球员[甲乙丙丁戊A-Za-z]"),
    re.compile(r"\d+打\d+"),
]


def _canonical_unit(unit: str) -> Tuple[str, float]:
    return _UNIT_ALIASES.get(unit, (unit, 1.0))


def _add_metric(bucket: Dict[str, Dict[str, Any]], value: float, unit: str, raw: str) -> None:
    key = f"{value:g}{unit}"
    item = bucket.get(key)
    if item:
        item["count"] += 1
        return
    bucket[key] = {"value": value, "unit": unit, "raw": raw, "count": 1}


def extract_metrics(text: str) -> List[Dict[str, Any]]:
    """抽取「数字+单位」，统一折算为秒/字符/节/次/百分比后去重。

    时间统一折算成秒，因此 `2:00`、`2 分钟`、`120 秒` 会合并成同一个锚点，
    避免因为写法不同把同一事实算成两个。
    """
    bucket: Dict[str, Dict[str, Any]] = {}
    for match in _NUM_UNIT_RE.finditer(text or ""):
        raw_num, raw_unit = match.group(1), match.group(2)
        unit, factor = _canonical_unit(raw_unit)
        try:
            value = float(raw_num) * factor
        except ValueError:
            continue
        _add_metric(bucket, value, unit, match.group(0).strip())

    for match in _CLOCK_RE.finditer(text or ""):
        minutes, seconds = int(match.group(1)), int(match.group(2))
        total = minutes * 60 + seconds
        if total <= 0:
            continue
        _add_metric(bucket, float(total), "s", match.group(0))

    for match in _LIMIT_RE.finditer(text or ""):
        keyword, raw_num = match.group(1), match.group(2)
        _add_metric(bucket, float(raw_num), "limit", f"{keyword} {raw_num}")

    return sorted(bucket.values(), key=lambda item: (-item["count"], item["value"]))


def extract_labels(text: str) -> List[str]:
    """抽取原文中的英文界面文案/字段标识（HOME、POWER PLAY、Add Only…）。"""
    found: List[str] = []
    seen = set()

    def push(value: str) -> None:
        token = value.strip()
        if not token or token in _LABEL_STOP:
            return
        if len(token) < 2:
            return
        key = token.lower()
        if key in seen:
            return
        seen.add(key)
        found.append(token)

    for regex in (_COLON_LABEL_RE, _CAPS_RE, _TITLE_RE):
        for match in regex.finditer(text or ""):
            push(match.group(0))
    return found


def build_fact_sheet(text: str, max_metrics: int = 40, max_labels: int = 40) -> Dict[str, Any]:
    """生成事实卡：metrics 优先保留出现频次高、带单位的参数。"""
    metrics = extract_metrics(text)
    labels = extract_labels(text)
    return {
        "metrics": metrics[:max_metrics],
        "labels": labels[:max_labels],
        "metric_count": len(metrics),
        "label_count": len(labels),
    }


def render_fact_block(facts: Optional[Dict[str, Any]], max_items: int = 40) -> str:
    """把事实卡渲染成提示词片段；空事实卡返回空串，调用方据此跳过约束。"""
    if not facts:
        return ""
    metrics = facts.get("metrics") or []
    labels = facts.get("labels") or []
    if not metrics and not labels:
        return ""

    metric_text = "、".join(item["raw"] for item in metrics[:max_items])
    label_text = "、".join(labels[:max_items])
    lines = ["【需求事实卡】（以下参数与文案来自需求原文，用例必须沿用，不得替换为近似值）"]
    if metric_text:
        lines.append(f"- 原文参数：{metric_text}")
    if label_text:
        lines.append(f"- 原文标识/文案：{label_text}")
    lines.extend([
        "- 禁止引入原文没有的角色、实体、参数与界面（例如自造「A队」「球员甲」「5打3」「登录系统」「数据库」）",
        "- 表格型需求按行覆盖：每一行/每一个预设至少一条用例，不得用「与需求表逐项一致」代替具体断言",
        "- 每条用例的预期结果必须能指回原文中的某一处表述，参数值取自事实卡",
    ])
    return "\n".join(lines)


def _metric_key(value: float, unit: str) -> str:
    return f"{value:g}{unit}"


# 容差/动作语境：出现在这些词附近的数字是「允许误差」或「等待多久再看」，
# 不是产品参数，不应算作用例编造参数。
_TOLERANCE_WORDS = ("允许", "±", "误差", "左右", "不超过", "以内", "至少", "范围内")
_ACTION_WORDS = ("等待", "观察", "间隔", "持续")


def _in_tolerance(text_value: str, start: int, end: int) -> bool:
    window = text_value[max(0, start - 12): end + 12]
    return any(word in window for word in _TOLERANCE_WORDS)


def _after_action(text_value: str, start: int) -> bool:
    window = text_value[max(0, start - 8): start]
    return any(word in window for word in _ACTION_WORDS)


def audit_cases(
    cases: Iterable[Dict[str, Any]],
    facts: Optional[Dict[str, Any]],
    text: str = "",
) -> Dict[str, Any]:
    """核对用例与需求原文的一致性。

    返回三类可定位信号：
      - missing_anchors：原文有、用例完全没用到的高置信参数（说明参数被抽象掉了）
      - ungrounded_metrics：用例出现、原文没有的「数字+单位」（说明参数是编的）
      - fabricated_entities：命中了虚构占位实体模式（A队 / 运动A / 5打3 …）
    """
    case_list = [case for case in cases if isinstance(case, dict)]
    facts = facts or {}
    metrics = facts.get("metrics") or []
    labels = facts.get("labels") or []
    if not case_list:
        return {
            "anchor_ratio": 0.0,
            "missing_anchors": [],
            "ungrounded_ratio": 0.0,
            "ungrounded_metrics": [],
            "fabricated_entity_cases": [],
            "cases_with_issue": 0,
        }

    def case_text(case: Dict[str, Any]) -> str:
        parts: List[str] = [
            str(case.get("title") or ""),
            str(case.get("expected_result") or ""),
        ]
        steps = case.get("steps")
        if isinstance(steps, (list, tuple)):
            parts.extend(str(step) for step in steps)
        elif isinstance(steps, str):
            parts.append(steps)
        pre = case.get("preconditions")
        if isinstance(pre, (list, tuple)):
            parts.extend(str(item) for item in pre)
        elif isinstance(pre, str):
            parts.append(pre)
        return "\n".join(parts)

    texts = [case_text(case) for case in case_list]
    joined = "\n".join(texts)

    # 1. 锚点覆盖：原文参数是否至少被一条用例沿用
    missing_anchors: List[str] = []
    for metric in metrics:
        key = _metric_key(metric["value"], metric["unit"])
        if not any(_contains_metric(text_value, key) for text_value in texts):
            missing_anchors.append(metric["raw"])
    anchor_ratio = 1.0 - (len(missing_anchors) / len(metrics)) if metrics else 1.0

    # 2. 未锚定参数：用例里的「数字+单位」在原文中不存在
    allowed = {_metric_key(item["value"], item["unit"]) for item in metrics}
    ungrounded: List[str] = []
    ungrounded_cases: List[Dict[str, Any]] = []
    for case, text_value in zip(case_list, texts):
        hits = []
        for match in _NUM_UNIT_RE.finditer(text_value):
            unit, _ = _canonical_unit(match.group(2))
            # 「次」「节」是步骤里的计数词（点击 1 次、共 2 节），不作为参数比对
            if unit in ("time", "period"):
                continue
            if _metric_key(*_canon_pair(match)) in allowed:
                continue
            if _in_tolerance(text_value, match.start(), match.end()):
                continue
            if _after_action(text_value, match.start()):
                continue
            hits.append(match.group(0).strip())
        if hits:
            ungrounded.extend(hits)
            ungrounded_cases.append({"case": case.get("case_no") or case.get("title"), "metrics": hits})
    ungrounded_ratio = len(ungrounded_cases) / len(case_list)

    # 3. 虚构实体：占位式命名，原文未出现同款写法
    fabricated: List[Dict[str, Any]] = []
    for case, text_value in zip(case_list, texts):
        hits = sorted({
            match.group(0)
            for pattern in _FABRICATED_PATTERNS
            for match in pattern.finditer(text_value)
            if match.group(0) not in (text or "")
        })
        if hits:
            fabricated.append({"case": case.get("case_no") or case.get("title"), "entities": hits})

    unknown_labels = sorted({
        label
        for label in extract_labels(joined)
        if label not in (text or "") and label not in labels
    })

    return {
        "anchor_ratio": round(anchor_ratio, 4),
        "missing_anchors": missing_anchors[:20],
        "ungrounded_ratio": round(ungrounded_ratio, 4),
        "ungrounded_metrics": sorted(set(ungrounded))[:20],
        "ungrounded_cases": ungrounded_cases[:10],
        "fabricated_entity_cases": fabricated[:10],
        "unknown_labels": unknown_labels[:15],
        "cases_with_issue": len(ungrounded_cases) + len(fabricated),
    }


def _canon_pair(match: "re.Match[str]") -> Tuple[float, str]:
    unit, factor = _canonical_unit(match.group(2))
    return float(match.group(1)) * factor, unit


def _contains_metric(text_value: str, key: str) -> bool:
    if key.endswith("limit"):
        number = key[: -len("limit")]
        return re.search(rf"(?<!\d){re.escape(number)}(?!\d)", text_value) is not None
    for match in _NUM_UNIT_RE.finditer(text_value):
        if _metric_key(*_canon_pair(match)) == key:
            return True
    for match in _CLOCK_RE.finditer(text_value):
        total = int(match.group(1)) * 60 + int(match.group(2))
        if _metric_key(float(total), "s") == key:
            return True
    return False


def quality_gate(report: Dict[str, Any], thresholds: Optional[Dict[str, float]] = None) -> Dict[str, Any]:
    """把一致性指标折算成可通过/不通过的闸门，供 CI 与冒烟脚本使用。"""
    limits = {
        "anchor_ratio": 0.5,
        "ungrounded_ratio": 0.15,
        "fabricated_ratio": 0.05,
        "logic_conflict_ratio": 0.02,
    }
    if thresholds:
        limits.update(thresholds)

    total = max(int(report.get("total") or 0), 1)
    fabricated_ratio = len(report.get("fabricated_entity_cases") or []) / total
    checks = [
        ("anchor_ratio", float(report.get("anchor_ratio") or 0.0), limits["anchor_ratio"], ">="),
        ("ungrounded_ratio", float(report.get("ungrounded_ratio") or 0.0), limits["ungrounded_ratio"], "<="),
        ("fabricated_ratio", fabricated_ratio, limits["fabricated_ratio"], "<="),
        (
            "logic_conflict_ratio",
            float(report.get("logic_conflict_ratio") or 0.0),
            limits["logic_conflict_ratio"],
            "<=",
        ),
    ]
    failures = [
        {"metric": name, "value": round(value, 4), "limit": limit, "op": op}
        for name, value, limit, op in checks
        if (value < limit if op == ">=" else value > limit)
    ]
    return {"passed": not failures, "failures": failures, "limits": limits}

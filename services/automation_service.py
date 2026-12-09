"""自动化适用性评估与转化

解决什么问题
------------
平台生成的用例是**功能用例**（自然语言步骤 + 预期结果），直接照搬去写自动化脚本，
往往挑错对象：业务还在变、判定靠人眼看、依赖真实短信……写出来就是维护负担。

所以中间加一层筛选：按「稳定 / 重复 / 高频 / 断言明确」四个维度打分，
只把适合的挑出来，转成**结构化自动化用例**（动作 + 目标 + 定位器 + 输入 + 断言）。

注意：这里产出的是自动化用例规格，不是可执行脚本。定位器需要测试同学补充，
`needs_locator` 会如实告诉你有多少处待补。
"""
from __future__ import annotations

import ast
import hashlib
import json
import re
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from loguru import logger  # noqa: F401  (保留日志句柄，便于后续在转化失败时打点)
from sqlalchemy import func
from sqlalchemy.orm import Session

from core.models.base import Priority
from data.entities.automation_entity import AutomationCaseEntity
from data.entities.testcase_entity import (
    SuiteCaseRelation,
    TestCaseEntity,
    TestExecutionEntity,
)

# ---------------------------------------------------------------------------
# 评分规则（确定性、可解释）
# ---------------------------------------------------------------------------

LEVEL_HIGH = "high"
LEVEL_MEDIUM = "medium"
LEVEL_LOW = "low"
LEVEL_UNSUITABLE = "unsuitable"

LEVEL_RANK = {LEVEL_UNSUITABLE: 0, LEVEL_LOW: 1, LEVEL_MEDIUM: 2, LEVEL_HIGH: 3}

#: 主观判断 —— 机器无法稳定判定
SUBJECTIVE_WORDS = (
    "美观", "好看", "整洁", "舒适", "合理", "友好", "流畅", "自然",
    "体验良好", "感觉", "看起来", "视觉效果", "风格统一", "易于理解",
)

#: 外部不可控依赖 —— 自动化里属于 flaky 高发区
EXTERNAL_WORDS = (
    "短信", "邮件", "真实支付", "第三方", "外部系统", "真实手机",
    "验证码", "扫码", "外呼", "打印机", "硬件设备", "真实账号",
)

#: 必须人工介入
MANUAL_WORDS = (
    "人工介入", "人工审核", "人工确认", "人工检查", "手动检查",
    "人工判断", "人工比对", "线下", "当面",
)

#: 时间/时序依赖
TIMING_WORDS = (
    "等待", "定时", "分钟后", "小时后", "隔天", "跨天", "轮询", "超时",
)

#: 用例类型对「重复执行」的贡献
TYPE_BONUS = {
    "功能测试": 15,
    "回归测试": 15,
    "接口测试": 14,
    "端到端测试": 13,
    "集成测试": 11,
    "单元测试": 9,
    "系统测试": 8,
    "UI测试": 8,
    "安全测试": 5,
    "兼容性测试": 5,
    "性能测试": 4,
}

PRIORITY_BONUS = {Priority.P0: 10, Priority.P1: 7, Priority.P2: 3, Priority.P3: 0}

#: 中文动作 → 自动化动作类型
ACTION_RULES: Sequence[Tuple[Tuple[str, ...], str]] = (
    (("取消勾选", "勾选", "选择", "选中", "切换", "下拉选择"), "select"),
    (("打开", "进入", "访问", "跳转", "导航", "前往"), "navigate"),
    (("点击", "点按", "按下", "单击", "双击", "长按", "提交"), "click"),
    (("输入", "填写", "键入", "录入"), "input"),
    (("上传", "导入文件"), "upload"),
    (("拖拽", "拖动"), "drag"),
    (("滚动", "滑动"), "scroll"),
    (("刷新", "重新加载"), "reload"),
    (("等待",), "wait"),
    (("查看", "确认", "验证", "检查", "应当", "应该", "显示", "提示", "断言"), "assert"),
)

QUOTE_RE = re.compile(r"[「『“\"《']([^」』”\"》']{1,40})[」』”\"》']")
INPUT_RE = re.compile(
    r"([^\s，,。；;：:「』”\"》]{1,20}?(?:输入框|文本框|搜索框|密码框|下拉框|区域))"
    r"\s*(?:中|里)?\s*(?:输入|填写|键入|录入)\s*[:：]?\s*([^\s，,。；;]{1,40})"
)
#: 引号内容是否是「界面元素」，用来区分「在「用户名输入框」输入 abc」和「输入「abc」」
UI_ELEMENT_SUFFIXES = (
    "输入框", "文本框", "搜索框", "密码框", "下拉框", "按钮", "链接", "图标",
    "菜单", "页", "页面", "列表", "弹窗", "对话框", "区域", "标签", "选项", "输入域",
)
LEADING_NOISE_RE = re.compile(r"^(?:首先|然后|接着|最后|其次|再|并|且|在|将|把)\s*")
BRACKET_CHARS = "「」『』“”\"'《》 "


def _strip_brackets(text: str) -> str:
    return (text or "").strip().strip(BRACKET_CHARS).strip()


def _looks_like_ui_element(text: str) -> bool:
    return any(text.endswith(suffix) for suffix in UI_ELEMENT_SUFFIXES)


def _enum_value(value: Any) -> str:
    return value.value if hasattr(value, "value") else (value or "")


def _first_hit(text: str, words: Iterable[str]) -> Optional[str]:
    for word in words:
        if word in text:
            return word
    return None


def _reason(kind: str, code: str, text: str, points: int) -> Dict[str, Any]:
    return {"type": kind, "code": code, "text": text, "points": points}


def _coerce_dict_text(text: str) -> Optional[Dict[str, Any]]:
    """识别「字典被 str() 成字符串」的步骤。

    用例库的批量导入走 `[str(s) for s in steps]`，把 `{"action": ...}` 变成了
    `"{'action': ...}"`。不还原就会把 `step_number` 当成目标元素，转化结果全是垃圾。
    """
    stripped = (text or "").strip()
    if not stripped.startswith("{") or "action" not in stripped:
        return None
    try:
        value = ast.literal_eval(stripped)
    except (ValueError, SyntaxError):
        return None
    return value if isinstance(value, dict) else None


def normalize_steps(raw: Any) -> List[Dict[str, Any]]:
    """把各种形态的步骤统一成 {step_number, action, expected_result}。

    历史数据里有三种形态：
    - dict（AI 生成用例：action / expected_result）
    - 纯字符串（手工录入、CSV 导入）
    - 被 str() 过的 dict（用例库批量导入）
    """
    steps: List[Dict[str, Any]] = []
    if not isinstance(raw, list):
        return steps
    for index, item in enumerate(raw, start=1):
        if isinstance(item, str):
            coerced = _coerce_dict_text(item)
            if coerced is not None:
                item = coerced
        if isinstance(item, dict):
            action = str(
                item.get("action") or item.get("step") or item.get("description") or ""
            ).strip()
            expected = str(
                item.get("expected_result") or item.get("expect") or item.get("expected") or ""
            ).strip()
            number = item.get("step_number") or index
        elif isinstance(item, str):
            action, expected, number = item.strip(), "", index
        else:
            continue
        if not action:
            continue
        try:
            number = int(number)
        except (TypeError, ValueError):
            number = index
        steps.append({"step_number": number, "action": action, "expected_result": expected})
    return steps


def source_hash(case: TestCaseEntity) -> str:
    """源用例内容指纹：只算内容，不算 version —— 用于检测「源用例被改过」。"""
    payload = {
        "title": case.title or "",
        "steps": normalize_steps(case.steps),
        "expected_result": case.expected_result or "",
        "preconditions": case.preconditions if isinstance(case.preconditions, list) else [],
        "priority": _enum_value(case.priority),
    }
    blob = json.dumps(payload, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def assess_case(
    case: TestCaseEntity,
    exec_count: int = 0,
    suite_count: int = 0,
) -> Dict[str, Any]:
    """给单条功能用例打自动化适配分（0-100），并给出加减分理由。"""
    steps = normalize_steps(case.steps)
    reasons: List[Dict[str, Any]] = []
    blockers: List[Dict[str, str]] = []
    step_text = " ".join(step["action"] for step in steps)
    corpus = " ".join(
        [
            case.title or "",
            case.main_function or "",
            case.sub_function or "",
            case.expected_result or "",
            step_text,
        ]
    )

    # ---- 硬阻塞：直接判不适合 ----
    if not steps and not (case.expected_result or "").strip():
        blockers.append(
            {"code": "no_content", "text": "既没有步骤也没有预期结果，无法拆成可执行动作"}
        )
    if _enum_value(case.status) == "deprecated":
        blockers.append({"code": "deprecated", "text": "用例已废弃，不应再投入自动化维护成本"})

    # ---- 维度一：稳定性（35）----
    stability = 35
    reasons.append(_reason("plus", "stability_base", "基础分：步骤可拆为确定性操作", 35))

    if case.needs_update:
        stability -= 15
        reasons.append(
            _reason(
                "minus",
                "needs_update",
                "上游（分析/脑图）改动后待复核，行为基线可能已变，建议复核后再自动化",
                -15,
            )
        )
    hit = _first_hit(corpus, SUBJECTIVE_WORDS)
    if hit:
        stability -= 10
        reasons.append(
            _reason("minus", "subjective", f"含主观判定「{hit}」，机器难以稳定断言", -10)
        )
    hit = _first_hit(corpus, EXTERNAL_WORDS)
    if hit:
        stability -= 12
        reasons.append(
            _reason(
                "minus",
                "external_dependency",
                f"依赖外部不可控条件「{hit}」，自动化后容易间歇性失败",
                -12,
            )
        )
    hit = _first_hit(corpus, MANUAL_WORDS)
    if hit:
        stability -= 10
        reasons.append(
            _reason("minus", "manual_step", f"需要人工介入「{hit}」，无法端到端自动执行", -10)
        )
    hit = _first_hit(corpus, TIMING_WORDS)
    if hit:
        stability -= 8
        reasons.append(
            _reason("minus", "timing", f"含时间依赖「{hit}」，执行时长不可控", -8)
        )

    step_total = len(steps)
    if step_total > 20:
        stability -= 10
        reasons.append(_reason("minus", "too_many_steps", f"步骤多达 {step_total} 步，维护成本高", -10))
    elif step_total > 12:
        stability -= 5
        reasons.append(_reason("minus", "many_steps", f"步骤 {step_total} 步，略长，易受页面改动影响", -5))

    if (case.version or 1) > 3:
        stability -= 5
        reasons.append(
            _reason("minus", "changed_often", f"已迭代 {case.version} 版，改动频繁，稳定性待观察", -5)
        )
    stability = max(0, stability)

    # ---- 维度二：重复性（30）----
    repeatability = 0
    type_str = _enum_value(case.test_type)
    type_points = TYPE_BONUS.get(type_str, 6)
    repeatability += type_points
    if type_points >= 13:
        reasons.append(
            _reason("plus", "type_regression", f"类型为「{type_str}」，属于每个迭代都要重跑的类别", type_points)
        )
    elif type_points > 0:
        reasons.append(
            _reason("plus", "type_repeatable", f"类型为「{type_str}」，具备重复执行价值", type_points)
        )

    if 2 <= step_total <= 8:
        repeatability += 8
        reasons.append(
            _reason("plus", "step_granularity", f"{step_total} 步，粒度适中，易于参数化复用", 8)
        )
    elif 9 <= step_total <= 12:
        repeatability += 4
        reasons.append(
            _reason("plus", "step_granularity_ok", f"{step_total} 步，可复用但维护成本上升", 4)
        )
    elif step_total:
        reasons.append(
            _reason("minus", "step_granularity_bad", f"{step_total} 步，重复执行成本偏高", 0)
        )

    if case.test_data:
        repeatability += 7
        reasons.append(
            _reason("plus", "has_test_data", "带测试数据，可参数化后批量执行多组输入", 7)
        )

    preconditions = case.preconditions if isinstance(case.preconditions, list) else []
    allowed_precondition_points = max(0, min(5, 30 - repeatability))
    if len(preconditions) <= 3:
        if allowed_precondition_points:
            repeatability += allowed_precondition_points
            reasons.append(
                _reason(
                    "plus",
                    "simple_precondition",
                    f"前置条件 {len(preconditions)} 条，环境准备简单",
                    allowed_precondition_points,
                )
            )
    else:
        reasons.append(
            _reason(
                "minus",
                "heavy_precondition",
                f"前置条件 {len(preconditions)} 条，每次执行都要做较多准备",
                0,
            )
        )
    repeatability = min(30, repeatability)

    # ---- 维度三：执行频次（20）----
    frequency = 0
    priority_value = case.priority
    priority_points = PRIORITY_BONUS.get(priority_value, 0)
    if priority_points:
        frequency += priority_points
        reasons.append(
            _reason(
                "plus",
                "priority",
                f"优先级 {_enum_value(priority_value)}，属于优先覆盖范围",
                priority_points,
            )
        )
    else:
        reasons.append(
            _reason("minus", "priority_low", f"优先级 {_enum_value(priority_value) or '未定'}，执行频次通常较低", 0)
        )

    if exec_count >= 3:
        frequency += 10
        reasons.append(
            _reason("plus", "executed_frequently", f"历史已执行 {exec_count} 次，是高频回归对象", 10)
        )
    elif exec_count >= 1:
        frequency += 5
        reasons.append(
            _reason("plus", "executed_some", f"历史执行 {exec_count} 次，频次有待观察", 5)
        )
    else:
        reasons.append(
            _reason("minus", "never_executed", "还没有执行记录，暂时无法用数据判断频次", 0)
        )

    if suite_count:
        reasons.append(
            _reason("plus", "in_suite", f"已被 {suite_count} 个套件引用，可作为回归集的一部分", 0)
        )

    # ---- 维度四：断言明确性（15）----
    assertability = 0
    expected = (case.expected_result or "").strip()
    if len(expected) >= 8:
        assertability += 8
        reasons.append(
            _reason("plus", "expected_clear", "整体预期结果明确，可直接转成断言", 8)
        )
    elif expected:
        assertability += 4
        reasons.append(
            _reason("plus", "expected_thin", "预期结果偏简略，断言需要补充细节", 4)
        )
    else:
        reasons.append(
            _reason("minus", "no_expected", "缺少整体预期结果，判定条件不明确", 0)
        )

    steps_with_expected = sum(1 for step in steps if step["expected_result"])
    if step_total:
        ratio = steps_with_expected / step_total
        points = round(7 * ratio)
        if points:
            assertability += points
            reasons.append(
                _reason(
                    "plus",
                    "step_assertions",
                    f"{steps_with_expected}/{step_total} 个步骤自带预期结果，可逐点断言",
                    points,
                )
            )
        else:
            reasons.append(
                _reason("minus", "no_step_assertions", "步骤未附预期结果，只能对整个流程做粗断言", 0)
            )

    score = stability + repeatability + frequency + assertability
    # 各维度有上限/下限截断，把差额回填到基础分，保证「理由分值之和 == 总分」，
    # 否则前端把加减分加起来对不上总分，用户会怀疑评估是编的。
    delta = score - sum(item["points"] for item in reasons)
    if delta:
        reasons[0]["points"] += delta
    if blockers:
        level = LEVEL_UNSUITABLE
    elif score >= 75:
        level = LEVEL_HIGH
    elif score >= 55:
        level = LEVEL_MEDIUM
    elif score >= 35:
        level = LEVEL_LOW
    else:
        level = LEVEL_UNSUITABLE

    return {
        "score": int(score),
        "level": level,
        "blockers": blockers,
        "reasons": reasons,
        "dimensions": {
            "stability": stability,
            "repeatability": repeatability,
            "frequency": frequency,
            "assertability": assertability,
        },
        "step_count": step_total,
    }


# ---------------------------------------------------------------------------
# 结构化转化
# ---------------------------------------------------------------------------


def _detect_action(text: str) -> str:
    stripped = LEADING_NOISE_RE.sub("", text or "")
    for words, kind in ACTION_RULES:
        if any(stripped.startswith(word) for word in words):
            return kind
    for words, kind in ACTION_RULES:
        if any(word in stripped for word in words):
            return kind
    return "custom"


def _clean_target(raw: str) -> str:
    text = LEADING_NOISE_RE.sub("", (raw or "").strip())
    text = re.sub(r"^(?:点击|点按|按下|单击|打开|进入|访问|跳转|前往|选择|勾选|输入|填写|键入|录入)", "", text)
    text = re.sub(r"[，,。；;：:！!？?]+$", "", text)
    return text.strip()


def parse_step(action_text: str) -> Dict[str, str]:
    """把一句中文步骤拆成 action / target / value。

    两类常见写法都要能吃下：
    - `在「用户名输入框」输入 test@example.com` → target=用户名输入框, value=test@example.com
    - `在搜索框输入「张三」`                    → target=搜索框,     value=张三
    """
    text = action_text or ""
    kind = _detect_action(text)
    quotes = QUOTE_RE.findall(text)
    target = ""
    value = ""

    match = INPUT_RE.search(text)
    if match:
        target = _clean_target(match.group(1))
        value = _strip_brackets(match.group(2))

    if kind == "input":
        if not target and quotes:
            head = quotes[0]
            if _looks_like_ui_element(head):
                # 引号里是字段名，值在引号之后
                target = head
                tail = text.split(head, 1)[-1]
                tail = re.sub(r"^[」』”\"'》]\s*", "", tail)
                tail = re.sub(r"^(?:中|里)?\s*(?:输入|填写|键入|录入)\s*[:：]?\s*", "", tail)
                value = _strip_brackets(tail)
            else:
                # 引号里是输入值（如「输入「abc」」），拿不到字段名就用通用名
                value = head
                prefix = text.split(head, 1)[0]
                target = _strip_brackets(
                    re.sub(r"(?:输入|填写|键入|录入)\s*[：:]?$", "", _clean_target(prefix))
                )
                if not target:
                    target = "输入框"
        elif not target and quotes:
            target = quotes[0]
    elif quotes and not target:
        target = quotes[0]

    if not target:
        target = _clean_target(text)

    return {"action": kind, "target": target[:120], "value": value[:120]}


def build_spec(
    case: TestCaseEntity,
    assessment: Dict[str, Any],
    framework: str = "playwright-pytest",
) -> Dict[str, Any]:
    """功能用例 → 结构化自动化用例规格。"""
    function_steps = normalize_steps(case.steps)
    auto_steps: List[Dict[str, Any]] = []
    assertions: List[str] = []

    for step in function_steps:
        parsed = parse_step(step["action"])
        auto_steps.append(
            {
                "step_number": len(auto_steps) + 1,
                "action": parsed["action"],
                "target": parsed["target"],
                "selector": "",
                "value": parsed["value"],
                "assertion": step["expected_result"],
                "source_step": step["action"],
            }
        )
        if step["expected_result"]:
            assertions.append(step["expected_result"])

    overall = (case.expected_result or "").strip()
    if overall and overall not in assertions:
        auto_steps.append(
            {
                "step_number": len(auto_steps) + 1,
                "action": "assert",
                "target": "整体结果",
                "selector": "",
                "value": "",
                "assertion": overall,
                "source_step": "整体预期结果",
            }
        )
        assertions.append(overall)

    variables: Dict[str, Any] = {}
    if isinstance(case.test_data, dict):
        variables = {str(key): value for key, value in case.test_data.items()}

    preconditions = case.preconditions if isinstance(case.preconditions, list) else []
    needs_locator = sum(1 for step in auto_steps if step["action"] != "wait")

    return {
        "title": case.title or "",
        "framework": framework,
        "preconditions": [str(item) for item in preconditions],
        "variables": variables,
        "steps": auto_steps,
        "assertions": assertions,
        "needs_locator": needs_locator,
    }


# ---------------------------------------------------------------------------
# 服务层
# ---------------------------------------------------------------------------


class AutomationService:
    """自动化用例的评估、转化、维护。"""

    def __init__(self, session: Session):
        self.session = session

    # -- 评估 -------------------------------------------------------------
    def _exec_counts(self, user_id: str, test_ids: Sequence[str]) -> Dict[str, int]:
        if not test_ids:
            return {}
        rows = (
            self.session.query(TestExecutionEntity.test_id, func.count(TestExecutionEntity.id))
            .filter(
                TestExecutionEntity.user_id == user_id,
                TestExecutionEntity.test_id.in_(list(test_ids)),
            )
            .group_by(TestExecutionEntity.test_id)
            .all()
        )
        return {test_id: int(count) for test_id, count in rows}

    def _suite_counts(self, user_id: str, test_ids: Sequence[str]) -> Dict[str, int]:
        if not test_ids:
            return {}
        rows = (
            self.session.query(SuiteCaseRelation.test_id, func.count(SuiteCaseRelation.id))
            .filter(
                SuiteCaseRelation.user_id == user_id,
                SuiteCaseRelation.test_id.in_(list(test_ids)),
            )
            .group_by(SuiteCaseRelation.test_id)
            .all()
        )
        return {test_id: int(count) for test_id, count in rows}

    def _converted_map(self, user_id: str, test_ids: Sequence[str]) -> Dict[str, AutomationCaseEntity]:
        if not test_ids:
            return {}
        rows = (
            self.session.query(AutomationCaseEntity)
            .filter(
                AutomationCaseEntity.user_id == user_id,
                AutomationCaseEntity.source_test_id.in_(list(test_ids)),
            )
            .order_by(AutomationCaseEntity.id.desc())
            .all()
        )
        result: Dict[str, AutomationCaseEntity] = {}
        for row in rows:
            result.setdefault(row.source_test_id, row)
        return result

    def assess_cases(
        self,
        user_id: str,
        project_id: Optional[str] = None,
        version_id: Optional[str] = None,
        keyword: Optional[str] = None,
        min_level: Optional[str] = None,
        include_unsuitable: bool = True,
    ) -> Dict[str, Any]:
        """批量评估（只读，不落库）。"""
        query = self.session.query(TestCaseEntity).filter(
            TestCaseEntity.user_id == user_id,
            TestCaseEntity.is_deleted == False,  # noqa: E712
        )
        if project_id:
            query = query.filter(TestCaseEntity.project_id == project_id)
        if version_id:
            query = query.filter(TestCaseEntity.version_id == version_id)
        if keyword:
            like = f"%{keyword}%"
            query = query.filter(TestCaseEntity.title.like(like))

        cases = query.all()
        test_ids = [case.test_id for case in cases]
        exec_counts = self._exec_counts(user_id, test_ids)
        suite_counts = self._suite_counts(user_id, test_ids)
        converted = self._converted_map(user_id, test_ids)

        items: List[Dict[str, Any]] = []
        for case in cases:
            assessment = assess_case(
                case,
                exec_count=exec_counts.get(case.test_id, 0),
                suite_count=suite_counts.get(case.test_id, 0),
            )
            if not include_unsuitable and assessment["level"] == LEVEL_UNSUITABLE:
                continue
            if min_level and LEVEL_RANK[assessment["level"]] < LEVEL_RANK.get(min_level, 0):
                continue
            converted_row = converted.get(case.test_id)
            items.append(
                {
                    "test_id": case.test_id,
                    "id": case.id,
                    "title": case.title,
                    "priority": _enum_value(case.priority),
                    "test_type": _enum_value(case.test_type),
                    "main_function": case.main_function,
                    "sub_function": case.sub_function,
                    "expected_result": case.expected_result,
                    "needs_update": bool(case.needs_update),
                    "exec_count": exec_counts.get(case.test_id, 0),
                    "suite_count": suite_counts.get(case.test_id, 0),
                    "source_hash": source_hash(case),
                    "converted": (
                        {
                            "auto_id": converted_row.auto_id,
                            "status": converted_row.status,
                            "needs_update": bool(converted_row.needs_update),
                        }
                        if converted_row
                        else None
                    ),
                    **assessment,
                }
            )

        items.sort(key=lambda item: (-item["score"], item["test_id"]))

        summary = {
            "total": len(items),
            "high": sum(1 for item in items if item["level"] == LEVEL_HIGH),
            "medium": sum(1 for item in items if item["level"] == LEVEL_MEDIUM),
            "low": sum(1 for item in items if item["level"] == LEVEL_LOW),
            "unsuitable": sum(1 for item in items if item["level"] == LEVEL_UNSUITABLE),
            "converted": sum(1 for item in items if item["converted"]),
        }
        return {"items": items, "summary": summary}

    # -- 转化 -------------------------------------------------------------
    def _next_auto_id(self, user_id: str) -> str:
        rows = (
            self.session.query(AutomationCaseEntity.auto_id)
            .filter(AutomationCaseEntity.user_id == user_id)
            .all()
        )
        max_no = 0
        for (value,) in rows:
            match = re.match(r"AT-(\d+)$", value or "")
            if match:
                max_no = max(max_no, int(match.group(1)))
        candidate = max_no + 1
        while True:
            auto_id = f"AT-{candidate:04d}"
            exists = (
                self.session.query(AutomationCaseEntity.id)
                .filter(AutomationCaseEntity.auto_id == auto_id)
                .first()
            )
            if not exists:
                return auto_id
            candidate += 1

    def convert(
        self,
        user_id: str,
        test_ids: Sequence[str],
        framework: str = "playwright-pytest",
        allow_low: bool = False,
        overwrite: bool = False,
    ) -> Dict[str, Any]:
        if not test_ids:
            return {"created": [], "updated": [], "skipped": [], "total": 0}

        cases = (
            self.session.query(TestCaseEntity)
            .filter(
                TestCaseEntity.user_id == user_id,
                TestCaseEntity.is_deleted == False,  # noqa: E712
                TestCaseEntity.test_id.in_(list(test_ids)),
            )
            .all()
        )
        by_id = {case.test_id: case for case in cases}
        existing = self._converted_map(user_id, list(test_ids))
        exec_counts = self._exec_counts(user_id, list(test_ids))
        suite_counts = self._suite_counts(user_id, list(test_ids))

        created: List[Dict[str, Any]] = []
        updated: List[Dict[str, Any]] = []
        skipped: List[Dict[str, str]] = []

        for test_id in test_ids:
            case = by_id.get(test_id)
            if case is None:
                skipped.append({"test_id": test_id, "reason": "用例不存在或不属于当前账号"})
                continue

            assessment = assess_case(
                case,
                exec_count=exec_counts.get(test_id, 0),
                suite_count=suite_counts.get(test_id, 0),
            )
            if assessment["blockers"]:
                skipped.append(
                    {"test_id": test_id, "reason": assessment["blockers"][0]["text"]}
                )
                continue
            if assessment["level"] == LEVEL_UNSUITABLE and not allow_low:
                skipped.append(
                    {
                        "test_id": test_id,
                        "reason": f"适配分仅 {assessment['score']}，建议先补稳定性或断言再自动化",
                    }
                )
                continue

            spec = build_spec(case, assessment, framework=framework)
            row = existing.get(test_id)
            if row is not None and not overwrite:
                skipped.append(
                    {"test_id": test_id, "reason": f"已转化为 {row.auto_id}，如需重算请选择覆盖"}
                )
                continue

            if row is None:
                row = AutomationCaseEntity(
                    auto_id=self._next_auto_id(user_id),
                    user_id=user_id,
                    source_test_id=test_id,
                )
                self.session.add(row)
                target_list = created
            else:
                target_list = updated

            row.project_id = case.project_id
            row.version_id = case.version_id
            row.title = spec["title"]
            row.framework = spec["framework"]
            row.status = row.status or "draft"
            row.fitness_score = assessment["score"]
            row.fitness_level = assessment["level"]
            row.fitness_reasons = assessment["reasons"]
            row.preconditions = spec["preconditions"]
            row.variables = spec["variables"]
            row.steps = spec["steps"]
            row.assertions = spec["assertions"]
            row.needs_locator = spec["needs_locator"]
            row.source_case_version = case.version or 1
            row.source_hash = source_hash(case)
            row.needs_update = False
            row.update_reason = None
            if not row.notes:
                row.notes = (
                    f"由功能用例 {test_id} 转化；共 {spec['needs_locator']} 处定位器待补充。"
                )
            self.session.flush()
            target_list.append(row.to_dict())

        self.session.flush()
        return {
            "created": created,
            "updated": updated,
            "skipped": skipped,
            "total": len(created) + len(updated),
        }

    # -- 查询与维护 -------------------------------------------------------
    def list_cases(
        self,
        user_id: str,
        project_id: Optional[str] = None,
        version_id: Optional[str] = None,
        status: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        query = self.session.query(AutomationCaseEntity).filter(
            AutomationCaseEntity.user_id == user_id
        )
        if project_id:
            query = query.filter(AutomationCaseEntity.project_id == project_id)
        if version_id:
            query = query.filter(AutomationCaseEntity.version_id == version_id)
        if status:
            query = query.filter(AutomationCaseEntity.status == status)
        rows = query.order_by(AutomationCaseEntity.auto_id.asc()).all()
        return [row.to_dict() for row in rows]

    def get_case(self, user_id: str, auto_id: str) -> Optional[AutomationCaseEntity]:
        return (
            self.session.query(AutomationCaseEntity)
            .filter(
                AutomationCaseEntity.user_id == user_id,
                AutomationCaseEntity.auto_id == auto_id,
            )
            .first()
        )

    def update_case(
        self, user_id: str, auto_id: str, payload: Dict[str, Any]
    ) -> Dict[str, Any]:
        row = self.get_case(user_id, auto_id)
        if row is None:
            raise LookupError("自动化用例不存在")

        if payload.get("title") is not None:
            row.title = str(payload["title"])[:300]
        if payload.get("status") is not None:
            status = str(payload["status"])
            if status not in {"draft", "ready", "disabled"}:
                raise ValueError(f"无效状态: {status}")
            if status == "ready" and (row.needs_locator or 0) > 0:
                raise ValueError("还有定位器未补充，不能标记为就绪")
            row.status = status
        if payload.get("framework") is not None:
            row.framework = str(payload["framework"])[:50]
        if payload.get("notes") is not None:
            row.notes = str(payload["notes"])
        if payload.get("variables") is not None and isinstance(payload["variables"], dict):
            row.variables = payload["variables"]
        if payload.get("steps") is not None:
            steps = payload["steps"]
            if not isinstance(steps, list):
                raise ValueError("steps 必须是数组")
            normalized: List[Dict[str, Any]] = []
            for index, item in enumerate(steps, start=1):
                if not isinstance(item, dict):
                    raise ValueError("每个步骤必须是对象")
                action = str(item.get("action") or "").strip()
                if not action:
                    raise ValueError(f"第 {index} 步缺少 action")
                normalized.append(
                    {
                        "step_number": index,
                        "action": action,
                        "target": str(item.get("target") or ""),
                        "selector": str(item.get("selector") or ""),
                        "value": str(item.get("value") or ""),
                        "assertion": str(item.get("assertion") or ""),
                        "source_step": item.get("source_step") or "",
                    }
                )
            row.steps = normalized
            row.needs_locator = sum(1 for step in normalized if step["action"] != "wait" and not step["selector"])
            if row.needs_locator == 0 and row.status == "draft":
                row.status = "ready"
            # 备注是转化时自动生成的，补完定位器后同步更新，避免写着「6 处待补」实际已经是 0
            if (row.notes or "").startswith("由功能用例"):
                row.notes = (
                    f"由功能用例 {row.source_test_id} 转化；"
                    + (
                        f"共 {row.needs_locator} 处定位器待补充。"
                        if row.needs_locator
                        else "定位器已补齐。"
                    )
                )

        self.session.flush()
        return row.to_dict()

    def delete_case(self, user_id: str, auto_id: str) -> Dict[str, Any]:
        row = self.get_case(user_id, auto_id)
        if row is None:
            raise LookupError("自动化用例不存在")
        test_id = row.source_test_id
        self.session.delete(row)
        self.session.flush()
        return {"success": True, "auto_id": auto_id, "source_test_id": test_id}

    # -- 漂移检测与同步 ---------------------------------------------------
    def check_drift(self, user_id: str) -> Dict[str, Any]:
        rows = (
            self.session.query(AutomationCaseEntity)
            .filter(AutomationCaseEntity.user_id == user_id)
            .all()
        )
        if not rows:
            return {"checked": 0, "drifted": []}

        test_ids = [row.source_test_id for row in rows]
        cases = (
            self.session.query(TestCaseEntity)
            .filter(
                TestCaseEntity.user_id == user_id,
                TestCaseEntity.test_id.in_(test_ids),
            )
            .all()
        )
        by_id = {case.test_id: case for case in cases}

        drifted: List[Dict[str, Any]] = []
        for row in rows:
            case = by_id.get(row.source_test_id)
            if case is None:
                row.needs_update = True
                row.update_reason = "源用例已删除"
                drifted.append(
                    {"auto_id": row.auto_id, "source_test_id": row.source_test_id, "reason": "源用例已删除"}
                )
                continue
            current = source_hash(case)
            if current != row.source_hash:
                row.needs_update = True
                row.update_reason = "源功能用例内容已变更，需重新同步步骤与断言"
                drifted.append(
                    {
                        "auto_id": row.auto_id,
                        "source_test_id": row.source_test_id,
                        "reason": "源用例内容已变更",
                    }
                )
            else:
                row.needs_update = False
                row.update_reason = None
        self.session.flush()
        return {"checked": len(rows), "drifted": drifted}

    def sync_case(self, user_id: str, auto_id: str) -> Dict[str, Any]:
        row = self.get_case(user_id, auto_id)
        if row is None:
            raise LookupError("自动化用例不存在")
        case = (
            self.session.query(TestCaseEntity)
            .filter(
                TestCaseEntity.user_id == user_id,
                TestCaseEntity.test_id == row.source_test_id,
            )
            .first()
        )
        if case is None:
            raise LookupError("源功能用例已删除，无法同步")

        # 先按 (源步骤, 动作) 记住已补的定位器，同步时尽量保留人工成果
        selector_map = {
            (str(step.get("source_step") or ""), str(step.get("action") or "")): step.get("selector") or ""
            for step in (row.steps or [])
            if step.get("selector")
        }

        exec_counts = self._exec_counts(user_id, [case.test_id])
        suite_counts = self._suite_counts(user_id, [case.test_id])
        assessment = assess_case(
            case,
            exec_count=exec_counts.get(case.test_id, 0),
            suite_count=suite_counts.get(case.test_id, 0),
        )
        spec = build_spec(case, assessment, framework=row.framework or "playwright-pytest")

        restored = 0
        for step in spec["steps"]:
            key = (str(step.get("source_step") or ""), str(step.get("action") or ""))
            selector = selector_map.get(key)
            if selector:
                step["selector"] = selector
                restored += 1

        row.title = spec["title"]
        row.fitness_score = assessment["score"]
        row.fitness_level = assessment["level"]
        row.fitness_reasons = assessment["reasons"]
        row.preconditions = spec["preconditions"]
        row.variables = spec["variables"]
        row.steps = spec["steps"]
        row.assertions = spec["assertions"]
        row.needs_locator = sum(
            1 for step in spec["steps"] if step["action"] != "wait" and not step["selector"]
        )
        row.source_case_version = case.version or 1
        row.source_hash = source_hash(case)
        row.needs_update = False
        row.update_reason = None
        self.session.flush()
        return {"automation": row.to_dict(), "restored_selectors": restored}

    # -- 概览 -------------------------------------------------------------
    def summary(self, user_id: str, project_id: Optional[str] = None, version_id: Optional[str] = None) -> Dict[str, Any]:
        data = self.assess_cases(user_id=user_id, project_id=project_id, version_id=version_id)
        rows = self.list_cases(user_id, project_id=project_id, version_id=version_id)
        return {
            "assessment": data["summary"],
            "automation": {
                "total": len(rows),
                "draft": sum(1 for row in rows if row["status"] == "draft"),
                "ready": sum(1 for row in rows if row["status"] == "ready"),
                "disabled": sum(1 for row in rows if row["status"] == "disabled"),
                "needs_locator": sum(int(row.get("needs_locator") or 0) for row in rows),
                "needs_update": sum(1 for row in rows if row["needs_update"]),
            },
        }

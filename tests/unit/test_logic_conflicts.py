"""条款-用例逻辑极性冲突检测（P5 专项修复）

对应真实冒烟暴露的缺陷：参数锚点全中、结构全合法，但语义读反——
PRD「运行中或暂停时均可修正」，用例断言「运行中修正被禁止」。
"""
import pytest

from services.test_planning_service import validate_cases
from utils.logic_conflicts import (
    detect_direction_conflicts,
    detect_logic_conflicts,
    extract_rule_clauses,
)
from utils.requirement_facts import build_fact_sheet

PRD = """
## 4.2 主钟与阶段
- 使用倒计时，支持 Start、Pause 和恢复。
- 运行中或暂停时均可按分钟 ±1、秒 ±1 修正。
- 修正范围为 `00:00～99:59`，不受当前配置节长限制。
- 主钟归零后不自动进入下一阶段。

## 4.3 计分
- 每队进球上限为 99，SOG 上限为 9999。
- SOG 达上限后仍可增加未达上限的进球，但 SOG 保持 9999。

| 字段 | 说明 |
| --- | --- |
| 计分面板 | 点球阶段隐藏 |
"""


def _case(**kwargs):
    base = {
        "case_no": "TC-0001",
        "title": "主钟运行中修正时间",
        "priority": "P0",
        "preconditions": ["主钟处于运行中"],
        "steps": ["启动主钟倒计时", "执行 +1 秒时间修正"],
        "expected_result": "时间修正生效，主钟显示值增加 1 秒。",
        "test_point_id": "tp-1",
    }
    base.update(kwargs)
    return base


@pytest.fixture(scope="module")
def clauses():
    return extract_rule_clauses(PRD)


def test_extract_rule_clauses_skips_tables_and_headings(clauses):
    texts = [item["text"] for item in clauses]
    assert all(not item.startswith("|") for item in texts)
    assert all(not item.startswith("#") for item in texts)
    assert any("均可按分钟" in item for item in texts)


def test_extract_rule_clauses_tags_polarity(clauses):
    by_text = {item["text"]: item for item in clauses}
    assert by_text["运行中或暂停时均可按分钟 ±1、秒 ±1 修正"].get("polarity") == 1
    assert by_text["主钟归零后不自动进入下一阶段"].get("polarity") == -1


def test_detects_forbidden_against_allowed(clauses):
    """PRD 允许运行中修正，用例断言被禁止 → 冲突。"""
    cases = [
        _case(
            title="主钟运行中禁止时间修正",
            expected_result="时间修正被禁止，MM:SS 不跳变，倒计时继续运行。",
        )
    ]
    report = detect_logic_conflicts(cases, clauses, PRD)
    assert report["conflict_count"] == 1
    conflict = report["conflicts"][0]
    assert conflict["kind"] == "strong_reject"
    assert conflict["clause_polarity"] == 1
    assert conflict["assertion_polarity"] == -1
    assert "修正" in conflict["assertion"]


def test_correct_assertion_is_not_flagged(clauses):
    """同一测试点、预期改成「修正生效」后不应再报冲突（负向验证）。"""
    cases = [_case(expected_result="时间修正生效，主钟显示值增加 1 秒。")]
    report = detect_logic_conflicts(cases, clauses, PRD)
    assert report["conflict_count"] == 0


def test_detects_direction_reversal(clauses):
    """PRD 用倒计时，用例断言递增。"""
    cases = [
        _case(
            title="主钟启动后从当前值递增",
            expected_result="点击启动后主钟计时方向为递增，显示值持续变大。",
        )
    ]
    report = detect_logic_conflicts(cases, clauses, PRD)
    assert report["by_kind"].get("direction") == 1
    assert report["conflicts"][0]["assertion"] == "递增"


def test_direction_ignores_sog_and_timestamp(clauses):
    """「SOG 递增」「每秒递增时间戳」是正确用法，不能算方向反转。"""
    cases = [
        _case(title="主钟运行中 SOG 递增", expected_result="每次射正后 SOG 递增 1。"),
        _case(
            case_no="TC-0002",
            title="真机录制时间戳校验",
            expected_result="测试画面包含每秒递增时间戳，接收端画面一致。",
        ),
    ]
    assert detect_direction_conflicts(cases, PRD) == []


def test_detects_strong_allow_against_reject(clauses):
    """PRD「SOG 达上限后仍可增加」，用例断言计分失败。"""
    cases = [
        _case(
            case_no="TC-0003",
            title="SOG 已达上限时普通计分被拒绝",
            expected_result="页面提示 SOG 已达上限且普通计分失败，普通计分记录不新增。",
        )
    ]
    report = detect_logic_conflicts(cases, clauses, PRD)
    assert report["conflict_count"] == 1
    assert "仍可增加" in report["conflicts"][0]["clause"]


def test_noun_modifier_is_not_treated_as_action(clauses):
    """「计分面板不可见」里的「计分」是定语，不能和「均可计分」配对。"""
    cases = [
        _case(
            case_no="TC-0004",
            title="点球阶段隐藏普通计分面板",
            expected_result="普通计分面板不可见，点球面板正常展示。",
        )
    ]
    assert detect_logic_conflicts(cases, clauses, PRD)["conflict_count"] == 0


def test_recover_failure_count_is_not_action(clauses):
    """「恢复失败计数」里的「恢复」是名词定语，不能和「支持…恢复」配对。"""
    cases = [
        _case(
            case_no="TC-0005",
            title="快照校验失败计数",
            expected_result="恢复失败计数从 0 变为 1。",
        )
    ]
    assert detect_logic_conflicts(cases, clauses, PRD)["conflict_count"] == 0


def test_switch_sport_background_is_not_negated_action(clauses):
    """「切换运动后入口隐藏」里被否定的是「隐藏」，不是「切换」。"""
    cases = [
        _case(
            case_no="TC-0006",
            title="运动选择控制入口显隐",
            expected_result="切换为运动B后规则配置入口隐藏且不可点击。",
        )
    ]
    assert detect_logic_conflicts(cases, clauses, PRD)["conflict_count"] == 0


def test_no_clauses_returns_empty():
    report = detect_logic_conflicts([_case()], [], "")
    assert report["conflict_count"] == 0
    assert report["conflicts"] == []


def test_validate_cases_exposes_logic_section():
    """校验报告要带 logic 段，并进入 quality_gate。"""
    cases = [
        _case(
            title="主钟运行中禁止时间修正",
            expected_result="时间修正被禁止，倒计时继续运行。",
        )
    ]
    facts = build_fact_sheet(PRD)
    report = validate_cases(
        cases, {"test_points": [{"test_point_id": "tp-1"}]}, facts=facts, requirement_text=PRD
    )
    assert report["logic"]["conflict_count"] == 1
    assert report["issues"][-1]["kind"] == "逻辑反转"
    assert report["quality_gate"]["passed"] is False
    metrics = {item["metric"] for item in report["quality_gate"]["failures"]}
    assert "logic_conflict_ratio" in metrics


def test_validate_cases_without_requirement_skips_logic():
    """未给原文时不产生 logic 段，保持旧行为。"""
    report = validate_cases([_case()], {"test_points": [{"test_point_id": "tp-1"}]})
    assert "logic" not in report

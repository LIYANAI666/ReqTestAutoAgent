"""需求事实卡与一致性审计（P5 专项修复）

对应真实冒烟暴露的缺陷：用例结构完整但参数与原文不符
（3950ms 写成 5 秒、GOAL 上限 99 写成 5、罚时 2:00 写成 20 秒）。
"""
import pytest

from utils.requirement_facts import (
    audit_cases,
    build_fact_sheet,
    extract_labels,
    extract_metrics,
    quality_gate,
    render_fact_block,
)

PRD = """
FR-019：有效普通进球触发约 3950ms 庆祝。
| 0～700ms | 得分队 Logo 从中心弹性放大 |
主钟剩余时间不少于 60 秒时显示 MM:SS；不足 60 秒时显示一位小数。
罚时时长可选 2:00、4:00、5:00，默认 2:00。
每队进球上限为 99，SOG 上限为 9999。
点击 Add Only 仅新增；POWER PLAY 标签显示优势方；主队、客队名称最多 4 个字符。
"""


def _case(**kwargs):
    base = {
        "case_no": "TC-0001",
        "title": "进球庆祝时序",
        "priority": "P0",
        "preconditions": ["比赛进行中"],
        "steps": ["提交进球", "观察水印"],
        "expected_result": "庆祝在 3950ms 内结束",
        "test_point_id": "tp-1",
    }
    base.update(kwargs)
    return base


def test_extract_metrics_normalizes_time_units():
    metrics = {item["raw"]: item for item in extract_metrics("罚时 2 分钟，也可填 2:00")}
    values = {(item["value"], item["unit"]) for item in metrics.values()}
    # 2 分钟 与 2:00 归一化成同一个 120 秒锚点
    assert (120.0, "s") in values


def test_extract_metrics_keeps_millisecond_anchors():
    raws = [item["raw"] for item in extract_metrics("触发约 3950ms 庆祝，淡出 700ms")]
    assert "3950ms" in raws and "700ms" in raws


def test_extract_labels_keeps_product_copy_and_drops_noise():
    labels = extract_labels("点击 Add Only 或 Add & Start；显示 MM:SS；优先级 P0；接口 API 返回")
    assert "Add Only" in labels
    assert "MM:SS" in labels
    assert "P0" not in labels and "API" not in labels


def test_render_fact_block_empty_when_no_facts():
    assert render_fact_block({}) == ""
    assert render_fact_block(None) == ""


def test_render_fact_block_carries_anchors_and_constraints():
    block = render_fact_block(build_fact_sheet(PRD))
    assert "3950ms" in block
    assert "禁止引入原文没有的角色" in block
    assert "表格型需求按行覆盖" in block


def test_audit_flags_parameter_replaced_by_approximation():
    facts = build_fact_sheet(PRD)
    cases = [_case(expected_result="庆祝总时长约 5 秒，1 秒内出现")]
    report = audit_cases(cases, facts, PRD)
    assert "3950ms" in report["missing_anchors"]
    assert any("5 秒" in item or "5秒" in item for item in report["ungrounded_metrics"])
    assert report["ungrounded_ratio"] > 0


def test_audit_ignores_tolerance_and_waiting_context():
    facts = build_fact_sheet(PRD)
    cases = [_case(
        steps=["等待 2 秒后观察水印", "核对时长，允许 ±0.5 秒误差"],
        expected_result="庆祝在 3950ms 内结束",
    )]
    report = audit_cases(cases, facts, PRD)
    assert report["ungrounded_metrics"] == []
    assert report["anchor_ratio"] > 0  # 单条用例只能覆盖部分锚点，不要求 1.0


def test_audit_flags_fabricated_entities():
    facts = build_fact_sheet(PRD)
    cases = [_case(steps=["为 A队 球员甲 记录罚时", "形成 5打3 优势"])]
    report = audit_cases(cases, facts, PRD)
    entities = {entity for item in report["fabricated_entity_cases"] for entity in item["entities"]}
    assert "A队" in entities
    assert "5打3" in entities


def test_quality_gate_fails_on_drifted_batch():
    gate = quality_gate({
        "total": 10,
        "anchor_ratio": 0.3,
        "ungrounded_ratio": 0.4,
        "fabricated_entity_cases": [{"case": "TC-1", "entities": ["A队"]}],
    })
    assert gate["passed"] is False
    assert {item["metric"] for item in gate["failures"]} == {
        "anchor_ratio", "ungrounded_ratio", "fabricated_ratio",
    }


def test_quality_gate_passes_on_grounded_batch():
    gate = quality_gate({
        "total": 10,
        "anchor_ratio": 0.9,
        "ungrounded_ratio": 0.0,
        "fabricated_entity_cases": [],
    })
    assert gate["passed"] is True


def test_validate_cases_adds_fidelity_only_when_facts_given():
    from services.test_planning_service import validate_cases

    plan = {"test_points": [{"test_point_id": "tp-1"}]}
    cases = [_case()]
    plain = validate_cases(cases, plan)
    assert "fidelity" not in plain and "quality_gate" not in plain

    enriched = validate_cases(cases, plan, facts=build_fact_sheet(PRD), requirement_text=PRD)
    assert 0 < enriched["fidelity"]["anchor_ratio"] < 1
    assert enriched["fidelity"]["ungrounded_ratio"] == 0
    # 单条用例覆盖不全锚点，闸门只在「锚点覆盖」上不通过，不涉及参数编造/虚构实体
    failures = {item["metric"] for item in enriched["quality_gate"]["failures"]}
    assert failures <= {"anchor_ratio"}
    # 结构校验口径不变：一致性指标不改变 valid 计数
    assert enriched["valid"] == plain["valid"] == 1


def test_extract_metrics_captures_bare_limits():
    """无单位的上限值（99 / 9999）也必须成为锚点，否则「SOG 上限」被写成抽象表述时无法发现"""
    metrics = list(extract_metrics("每队进球上限为 99，SOG 上限为 9999"))
    limits = {int(item["value"]) for item in metrics if item["unit"] == "limit"}
    assert {99, 9999} <= limits


def test_audit_flags_missing_limit_anchor():
    text = "SOG 上限为 9999。"
    facts = build_fact_sheet(text)
    report = audit_cases([_case(expected_result="SOG 达到上限后不再增加")], facts, text)
    assert report["missing_anchors"] == ["上限 9999"]


def test_case_prompt_accepts_fact_block():
    """CASE_PROMPT 含 {facts} 占位符，格式化不能抛 KeyError（JSON 花括号已转义）"""
    from orchestrator.graph.nodes import CASE_PROMPT

    prompt = CASE_PROMPT.format(main="计分", sub="普通计分", points="- ID: tp-1", facts="【需求事实卡】3950ms")
    assert "【需求事实卡】3950ms" in prompt
    assert '"test_point_id"' in prompt

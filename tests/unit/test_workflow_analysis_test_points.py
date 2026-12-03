"""回归：分析记录的测试点必须能读出来（键名 test_points_data vs test_points）

真实缺陷（2026-12-03 真实模型冒烟暴露）：
`WorkflowAnalysisEntity.to_dict()` 输出 `test_points_data`，但
`WorkflowService.build_mindmap()` 与 `analyze_requirement_facts()` 读的是
`analysis.get("test_points")`，恒为 None → 静默退化成空列表。
表现：真实模型下脑图只有根节点（total_nodes=1），根标签退化为 `ingest_text`
的默认 source_name「需求文本」，工作流在人工确认后直接 needs_user_input。

为什么单测没抓到：测试要么整体替身 `build_mindmap`，要么把 `test_points_data`
设为 `[]`，从未走「真实实体 to_dict() → 读取」这条路径；桩模型的固定 payload
又无条件返回带 children 的树，把空测试点掩盖了。
"""
import pytest

from data.entities.workflow_entity import WorkflowAnalysisEntity
from services.workflow_service import WorkflowService


POINTS = [
    {"label": "新人券领取", "priority": "P0", "description": "新用户可领满100减20券"},
    {"label": "累计上限校验", "priority": "P1", "description": "满5张后按钮置灰"},
]


def _entity_dict(points):
    """用真实实体构造 to_dict()，列名一旦改动这里会同步失败"""
    entity = WorkflowAnalysisEntity(
        id="x" * 32,
        analysis_id="AN-TEST-1",
        user_id="u-1",
        source_type="text",
        source_name="优惠券中心",
        summary="摘要",
        test_points_data=points,
        status="analyzed",
    )
    return entity.to_dict()


def test_entity_to_dict_key_is_test_points_data():
    """锁定实体输出键名，避免再次出现读写不一致"""
    data = _entity_dict(POINTS)
    assert "test_points_data" in data
    assert "test_points" not in data


def test_analysis_test_points_reads_entity_dict():
    """核心回归：to_dict() 的结果必须能读出非空测试点"""
    assert WorkflowService._analysis_test_points(_entity_dict(POINTS)) == POINTS


@pytest.mark.parametrize("value", [None, []])
def test_analysis_test_points_handles_empty(value):
    assert WorkflowService._analysis_test_points(_entity_dict(value)) == []


def test_analysis_test_points_tolerates_legacy_key():
    """兼容旧结构（历史调用方可能直接传 test_points）"""
    assert WorkflowService._analysis_test_points({"test_points": POINTS}) == POINTS


def test_build_mindmap_passes_test_points_to_llm(monkeypatch):
    """build_mindmap 必须把库里的测试点传进 LLM，而不是空列表"""
    service = WorkflowService()
    captured = {}

    monkeypatch.setattr(service, "_get_analysis", lambda *a, **k: _entity_dict(POINTS))
    monkeypatch.setattr(service, "_save_mindmap_entity", lambda *a, **k: None)

    def fake_build(analysis_id, source_name, test_points, user_id=None):
        captured["source_name"] = source_name
        captured["test_points"] = test_points
        return {"map_id": "MM-1", "root_node": {"node_id": "root"}, "total_nodes": 3}

    monkeypatch.setattr(service, "_build_mindmap_from_llm", fake_build)

    service.build_mindmap("AN-TEST-1", "u-1")

    assert captured["test_points"] == POINTS
    assert captured["source_name"] == "优惠券中心"

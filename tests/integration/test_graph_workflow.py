"""P3/P4 LangGraph 工作流集成测试

覆盖：
1. start 执行到 human_review_interrupt 并挂起
2. 重复查询状态不会重复执行上游节点
3. confirm 后继续 规划 → 分批生成 → 校验 → 落库
4. 覆盖缺失时只补 1 轮
"""
import pytest

from orchestrator.graph import nodes as graph_nodes
from orchestrator.graph.service import GraphWorkflowService


def _case_for(point):
    return {
        "title": f"{point['text']}场景验证",
        "test_point_id": point["test_point_id"],
        "priority": point["priority"],
        "preconditions": "已进入购物车页面",
        "steps": ["打开购物车页面", "执行对应操作"],
        "expected_result": "页面给出明确提示并可继续操作",
    }


class FakeWorkflowService:
    """替身：避免测试依赖真实 LLM 与数据库写入"""

    ingest_calls = 0
    build_calls = 0

    def ingest_text(self, text, user_id, source_name="需求文本", **kwargs):
        FakeWorkflowService.ingest_calls += 1
        return {
            "analysis_id": "AN-TEST-1",
            "source_name": source_name,
            "source_type": "text",
            "summary": "下单流程需求摘要",
            "test_points": [{"label": "未登录添加商品", "priority": "P0", "description": "提示登录"}],
        }

    def build_mindmap(self, analysis_id, user_id):
        FakeWorkflowService.build_calls += 1
        return {
            "map_id": "MM-TEST-1",
            "analysis_id": analysis_id,
            "total_nodes": 2,
            "root_node": {
                "node_id": "root",
                "node_type": "root",
                "text": "电商下单",
                "children": [
                    {"node_id": "tp-1", "node_type": "test_point", "text": "未登录添加商品", "priority": "P0"},
                ],
            },
        }


@pytest.fixture()
def graph_service(tmp_path, monkeypatch):
    FakeWorkflowService.ingest_calls = 0
    FakeWorkflowService.build_calls = 0

    monkeypatch.setattr(graph_nodes, "WorkflowService", FakeWorkflowService)
    monkeypatch.setattr(graph_nodes, "persist_confirmed_version", lambda state: "MV-TEST-1")
    monkeypatch.setattr(graph_nodes, "_save_cases", lambda cases, analysis_id, user_id, **kwargs: len(cases))
    monkeypatch.setattr(
        graph_nodes,
        "generate_cases_via_llm",
        lambda main, sub, points, fact_block="": [_case_for(points[0])],
    )

    return GraphWorkflowService(checkpoint_path=str(tmp_path / "checkpoints.db"))


def test_start_pauses_at_human_review(graph_service):
    state = graph_service.start(requirement_text="下单流程需求", user_id="u1")

    assert state["stage"] == "mindmap_review"
    assert state["status"] == "awaiting_mindmap_review"
    assert state["analysis_id"] == "AN-TEST-1"
    assert state["interrupt"] is not None
    assert state["interrupt"]["map_id"] == "MM-TEST-1"
    assert state["interrupt"]["root_node"]["node_id"] == "root"
    assert FakeWorkflowService.ingest_calls == 1
    assert FakeWorkflowService.build_calls == 1


def test_get_status_does_not_rerun_nodes(graph_service):
    started = graph_service.start(requirement_text="下单流程需求", user_id="u1")
    task_id = started["task_id"]

    for _ in range(3):
        state = graph_service.get_status(task_id)
        assert state["stage"] == "mindmap_review"

    assert FakeWorkflowService.ingest_calls == 1
    assert FakeWorkflowService.build_calls == 1


def test_confirm_runs_full_generation_chain(graph_service):
    started = graph_service.start(requirement_text="下单流程需求", user_id="u1")
    task_id = started["task_id"]

    state = graph_service.confirm(task_id, decision="confirm", comment="测试点齐全")

    assert state["stage"] == "completed"
    assert state["status"] == "completed"
    assert state["mindmap_version_id"] == "MV-TEST-1"
    assert state["review_decision"] == "confirm"
    # 恢复执行不得重跑上游节点
    assert FakeWorkflowService.ingest_calls == 1
    assert FakeWorkflowService.build_calls == 1


def test_confirm_with_edited_mindmap(graph_service):
    started = graph_service.start(requirement_text="下单流程需求", user_id="u1")
    task_id = started["task_id"]

    edited = {
        "map_id": "MM-TEST-1",
        "total_nodes": 2,
        "root_node": {
            "node_id": "root",
            "node_type": "root",
            "text": "电商下单（已调整）",
            "children": [
                {"node_id": "tp-1", "node_type": "test_point", "text": "未登录添加商品", "priority": "P0"},
            ],
        },
    }
    state = graph_service.confirm(task_id, decision="edit", map_data=edited)

    assert state["status"] == "completed"
    assert state["review_decision"] == "edit"


def test_missing_point_triggers_single_repair_round(graph_service, monkeypatch):
    def build_two_points(analysis_id, user_id):
        return {
            "map_id": "MM-TEST-2",
            "analysis_id": analysis_id,
            "total_nodes": 3,
            "root_node": {
                "node_id": "root",
                "node_type": "root",
                "text": "电商下单",
                "children": [
                    {"node_id": "tp-1", "node_type": "test_point", "text": "未登录添加商品", "priority": "P0"},
                    {"node_id": "tp-2", "node_type": "test_point", "text": "库存为0时不可下单", "priority": "P1"},
                ],
            },
        }

    monkeypatch.setattr(FakeWorkflowService, "build_mindmap", staticmethod(build_two_points))

    calls = {"count": 0}

    def fake_generate(main, sub, points, fact_block=""):
        calls["count"] += 1
        if calls["count"] == 1:
            return [_case_for(points[0])]
        return [_case_for(point) for point in points]

    monkeypatch.setattr(graph_nodes, "generate_cases_via_llm", fake_generate)

    started = graph_service.start(requirement_text="下单流程需求", user_id="u1")
    state = graph_service.confirm(started["task_id"], decision="confirm")

    assert calls["count"] == 2          # 首轮 + 1 轮补生成
    assert state["status"] == "completed"


def test_generation_failure_marks_failed_without_crash(graph_service, monkeypatch):
    def boom(main, sub, points, fact_block=""):
        raise RuntimeError("未配置LLM API密钥")

    monkeypatch.setattr(graph_nodes, "generate_cases_via_llm", boom)

    started = graph_service.start(requirement_text="下单流程需求", user_id="u1")
    state = graph_service.confirm(started["task_id"], decision="confirm")

    assert state["status"] == "failed"
    assert any("LLM" in str(item.get("reason", "")) for item in state["errors"])

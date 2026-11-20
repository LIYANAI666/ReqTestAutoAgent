"""
StateGraph单元测试 - 第3轮优化
"""
import pytest
from pydantic import BaseModel

from core.state_graph import (
    StateGraph,
    NodeStatus,
    NodeResult,
)


class TestState(BaseModel):
    """测试状态"""
    __test__ = False  # 这是被测数据模型，不是测试类
    counter: int = 0
    message: str = ""
    done: bool = False


class TestStateGraph:
    """StateGraph核心功能测试"""

    def test_simple_linear_graph(self):
        """测试简单线性图"""
        graph = StateGraph(TestState())

        def node_a(state: TestState) -> TestState:
            state.counter += 1
            state.message = "a"
            return state

        def node_b(state: TestState) -> TestState:
            state.counter += 1
            state.message = "b"
            return state

        graph.add_node("a", node_a)
        graph.add_node("b", node_b)
        graph.add_edge("a", "b")

        result = graph.run()

        assert result.counter == 2
        assert result.message == "b"

    def test_conditional_edge(self):
        """测试条件边"""
        graph = StateGraph(TestState())

        def node_a(state: TestState) -> TestState:
            state.counter += 1
            state.done = True
            return state

        def node_b(state: TestState) -> TestState:
            state.counter += 1
            return state

        graph.add_node("a", node_a)
        graph.add_node("b", node_b)
        graph.add_conditional_edge(
            "a",
            condition=lambda s: "done" if s.done else "retry",
            routes={"done": "__end__", "retry": "b"},
            default="b"
        )

        result = graph.run()

        assert result.counter == 1  # 仅执行a，条件跳转到__end__
        assert result.done is True

    def test_node_retry_on_failure(self):
        """测试节点失败重试"""
        graph = StateGraph(TestState())
        call_count = [0]

        def flaky_node(state: TestState) -> TestState:
            call_count[0] += 1
            if call_count[0] < 3:
                raise ValueError("模拟失败")
            state.counter += 1
            return state

        graph.add_node("flaky", flaky_node, max_retries=3)

        result = graph.run()

        assert call_count[0] == 3  # 重试3次
        assert result.counter == 1  # 最终成功

    def test_node_failure_after_max_retries(self):
        """测试节点超过最大重试次数后失败"""
        graph = StateGraph(TestState())

        def always_fail(state: TestState) -> TestState:
            raise ValueError("永远失败")

        graph.add_node("fail", always_fail, max_retries=2)

        result = graph.run()

        # 状态应保持初始值
        assert result.counter == 0

    def test_get_results(self):
        """测试获取执行结果"""
        graph = StateGraph(TestState())

        def node_a(state: TestState) -> TestState:
            state.counter += 1
            return state

        graph.add_node("a", node_a)

        graph.run()

        results = graph.get_results()
        assert len(results) == 1
        assert results[0].node_name == "a"
        assert results[0].status == NodeStatus.COMPLETED
        assert results[0].duration_ms >= 0

    def test_get_summary(self):
        """测试获取执行摘要"""
        graph = StateGraph(TestState())

        def node_a(state: TestState) -> TestState:
            state.counter += 1
            return state

        graph.add_node("a", node_a)

        graph.run()

        summary = graph.get_summary()
        assert summary["total_nodes"] == 1
        assert summary["executed"] == 1
        assert summary["completed"] == 1
        assert summary["failed"] == 0
        assert "total_duration_ms" in summary

    def test_cycle_detection(self):
        """测试循环检测"""
        graph = StateGraph(TestState())

        def node_a(state: TestState) -> TestState:
            state.counter += 1
            return state

        def node_b(state: TestState) -> TestState:
            state.counter += 1
            return state

        graph.add_node("a", node_a)
        graph.add_node("b", node_b)
        graph.add_edge("a", "b")
        graph.add_edge("b", "a")  # 形成循环

        result = graph.run()

        # 不会无限循环，应该在检测到循环后停止
        assert result.counter > 0

    def test_no_entry_point_error(self):
        """测试无入口点错误"""
        graph = StateGraph(TestState())
        graph._entry_point = None  # 清除自动设置的入口点

        with pytest.raises(ValueError, match="No entry point set"):
            graph.run()

    def test_set_entry_point(self):
        """测试手动设置入口点"""
        graph = StateGraph(TestState())

        def node_a(state: TestState) -> TestState:
            state.counter += 1
            return state

        def node_b(state: TestState) -> TestState:
            state.counter += 1
            return state

        graph.add_node("a", node_a)
        graph.add_node("b", node_b)
        graph.set_entry_point("b")  # 手动设置b为入口

        result = graph.run()

        assert result.counter == 1  # 仅执行b

    def test_node_timeout_not_implemented(self):
        """测试超时（当前未实现，验证不报错）"""
        graph = StateGraph(TestState())

        def node_a(state: TestState) -> TestState:
            state.counter += 1
            return state

        graph.add_node("a", node_a, timeout=1)

        result = graph.run()

        assert result.counter == 1
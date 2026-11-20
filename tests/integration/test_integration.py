"""
集成测试
验证编排器与各 Agent 的协作（对齐现行 AgentResult / WorkflowResult 契约）
"""
from unittest.mock import MagicMock

from agents.base import AgentResult
from orchestrator.main_orchestrator import MainOrchestrator
from orchestrator.workflow_state import WorkflowConfig, WorkflowStatus
from core.models.requirement import Requirement
from core.models.testcase import TestCase
from core.models.base import Priority, TestMethod


def requirement_result() -> AgentResult:
    """构造需求解析成功结果"""
    return AgentResult.success({
        "requirement": Requirement(
            req_id="REQ-TEST001",
            title="测试需求",
            content="测试内容"
        )
    })


def generator_result() -> AgentResult:
    """构造用例生成成功结果"""
    return AgentResult.success(
        {
            "test_cases": [
                TestCase(
                    test_id="TC-001",
                    title="测试用例",
                    test_method=TestMethod.EQUIVALENCE_CLASS,
                    priority=Priority.P1
                )
            ]
        },
        metrics={"total_cases": 1, "coverage": 80}
    )


def build_orchestrator(config: WorkflowConfig = None) -> MainOrchestrator:
    """用 mock Agent 构建编排器，避免真实 LLM 与数据库写入"""
    orchestrator = MainOrchestrator(config=config or WorkflowConfig())

    orchestrator._parser_agent = MagicMock()
    orchestrator._parser_agent.run.return_value = requirement_result()

    orchestrator._generator_agent = MagicMock()
    orchestrator._generator_agent.run.return_value = generator_result()

    orchestrator._bug_correlator = MagicMock()
    orchestrator._bug_correlator.run.return_value = AgentResult.success(
        {"exception_test_cases": [], "similar_bugs": []}
    )

    orchestrator._change_detector = MagicMock()
    orchestrator._change_detector.execute.return_value = AgentResult.success({
        "changes": [],
        "affected_test_cases": [],
        "impact_analysis": {}
    })

    # 不落库，保证集成测试可重复执行
    orchestrator._execute_finalization = lambda state: None
    return orchestrator


class TestOrchestratorIntegration:
    """编排器集成测试"""

    def test_full_workflow_execution(self):
        """完整工作流：解析 -> 生成 -> 完成"""
        result = build_orchestrator().execute_full_workflow(
            requirement_text="测试需求文本",
            project_id="proj-test"
        )

        assert result.status == WorkflowStatus.COMPLETED
        assert result.total_test_cases == 1
        assert result.workflow_id.startswith("WF-")
        assert result.requirement_id == "REQ-TEST001"

    def test_workflow_state_tracking(self):
        """工作流结束后各阶段耗时被记录"""
        result = build_orchestrator().execute_full_workflow(
            requirement_text="测试需求文本",
            project_id="proj-test"
        )

        assert result.status == WorkflowStatus.COMPLETED
        assert "parsing" in result.stage_durations
        assert "generating" in result.stage_durations

    def test_workflow_with_bug_correlation(self):
        """带历史 BUG 时统计相似 BUG 与异常用例"""
        orchestrator = build_orchestrator()
        orchestrator._bug_correlator.run.return_value = AgentResult.success(
            {
                "exception_test_cases": [
                    TestCase(test_id="TC-EX001", title="异常登录场景")
                ],
                "similar_bugs": [{"bug": {"bug_id": "BUG-001"}, "similarity": 0.9}]
            },
            metrics={"exception_count": 1, "similar_bugs_count": 1}
        )

        result = orchestrator.execute_full_workflow(
            requirement_text="登录功能需求",
            project_id="proj-test",
            historical_bugs=[{"bug_id": "BUG-001"}]
        )

        assert result.exception_cases_count == 1
        assert result.similar_bugs_count == 1
        assert result.total_test_cases == 2

    def test_workflow_with_change_detection(self):
        """开启变更检测且有历史版本时，结果标记变更"""
        config = WorkflowConfig(enable_change_detection=True)
        orchestrator = build_orchestrator(config=config)
        orchestrator._change_detector.execute.return_value = AgentResult.success({
            "changes": [{"field": "密码长度", "old": "6-16", "new": "8-20"}],
            "affected_test_cases": [{"test_id": "TC-001"}],
            "impact_analysis": {"overall_impact": "中"}
        })

        result = orchestrator.execute_full_workflow(
            requirement_text="密码长度8-20字符",
            project_id="proj-test",
            previous_requirement=Requirement(
                req_id="REQ-TEST001",
                title="登录功能",
                content="密码长度6-16字符"
            )
        )

        assert result.change_detected is True
        assert result.affected_test_cases_count == 1

    def test_workflow_error_handling(self):
        """解析失败时返回 FAILED 并携带错误信息"""
        orchestrator = build_orchestrator()
        orchestrator._parser_agent.run.return_value = AgentResult.failure("解析失败")

        result = orchestrator.execute_full_workflow(
            requirement_text="测试需求",
            project_id="proj-test"
        )

        assert result.status == WorkflowStatus.FAILED
        assert any("解析失败" in err for err in result.errors)

    def test_workflow_config_disable_stages(self):
        """关闭 BUG 关联与变更检测后，相关统计为 0"""
        config = WorkflowConfig(
            enable_parsing=True,
            enable_generation=True,
            enable_bug_correlation=False,
            enable_change_detection=False
        )

        result = build_orchestrator(config=config).execute_full_workflow(
            requirement_text="测试需求文本",
            project_id="proj-test"
        )

        assert result.status == WorkflowStatus.COMPLETED
        assert result.exception_cases_count == 0
        assert result.similar_bugs_count == 0

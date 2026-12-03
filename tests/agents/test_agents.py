"""
Agent单元测试
对齐现行契约：所有 Agent 通过 execute(input_data, **kwargs) 返回 AgentResult
"""
import pytest
from unittest.mock import patch

from agents.base import BaseAgent
from agents.requirement.requirement_parser_agent import RequirementParserAgent
from agents.requirement.deep_analyzer_agent import DeepAnalyzerAgent
from agents.testcase.test_generator_agent import TestGeneratorAgent
from agents.bug.bug_correlator_agent import BugCorrelatorAgent, BugAnalyzerAgent

from core.models.requirement import Requirement, FunctionPoint
from core.models.testcase import TestCase
from core.models.base import Priority, TestMethod


def make_requirement(req_id: str = "REQ-001", title: str = "登录功能") -> Requirement:
    """构造测试用需求对象"""
    return Requirement(req_id=req_id, title=title, content="用户登录系统")


class DummyAgent(BaseAgent):
    """最小可实例化的 Agent，用于验证基类行为"""

    def __init__(self):
        super().__init__(name="BaseAgent", description="基础Agent")

    def execute(self, input_data, **kwargs):
        raise NotImplementedError

    def validate_input(self, input_data) -> bool:
        return True


class TestBaseAgent:
    """基础Agent测试"""

    def test_base_agent_is_abstract(self):
        """BaseAgent 是抽象类，不能直接实例化"""
        with pytest.raises(TypeError):
            BaseAgent(name="test")

    def test_subclass_metadata_and_execute(self):
        """子类可正常初始化并暴露名称、描述"""
        agent = DummyAgent()

        assert agent.name == "BaseAgent"
        assert agent.description == "基础Agent"

        with pytest.raises(NotImplementedError):
            agent.execute("test")


class TestRequirementParserAgent:
    """需求解析Agent测试"""

    def test_execute_success(self):
        """测试需求解析成功"""
        analysis = {
            "function_points": [
                {
                    "name": "登录功能",
                    "description": "用户登录系统",
                    "input_fields": ["用户名", "密码"],
                    "output_fields": ["登录结果"],
                    "business_rules": ["规则1"]
                }
            ],
            "business_rules": ["规则1"],
            "exception_scenarios": ["异常场景1"],
            "input_fields": [
                {"name": "用户名", "type": "string", "constraints": "非空", "required": True}
            ],
            "output_fields": ["登录结果"]
        }

        agent = RequirementParserAgent()
        with patch.object(agent, "_analyze_requirement", return_value=analysis), \
                patch.object(agent, "_generate_summary", return_value="登录需求摘要"), \
                patch.object(agent, "_extract_input_fields", return_value=[]):
            result = agent.run({"text": "用户登录功能需求"})

        assert result.is_success(), result.error
        requirement = result.data["requirement"]
        assert isinstance(requirement, Requirement)
        assert requirement.title == "登录功能"
        assert requirement.req_id.startswith("REQ-")
        assert len(requirement.function_points) == 1
        assert result.metrics["function_points_count"] == 1

    def test_empty_text_returns_failure(self):
        """空需求文本应返回失败，而不是抛异常"""
        agent = RequirementParserAgent()
        result = agent.run({"text": ""})

        assert not result.is_success()
        assert result.error


class TestTestGeneratorAgent:
    """测试用例生成Agent测试"""

    def _build_agent(self) -> TestGeneratorAgent:
        """构造只返回一条等价类用例的 Agent，避免依赖真实 LLM"""
        agent = TestGeneratorAgent()
        agent._generate_equivalence_class_cases = lambda req: [
            TestCase(
                test_id="TC-001",
                title="正常登录",
                module="登录模块",
                test_method=TestMethod.EQUIVALENCE_CLASS,
                priority=Priority.P0
            )
        ]
        agent._generate_boundary_value_cases = lambda req: []
        agent._generate_scenario_cases = lambda req: []
        agent._generate_exception_cases = lambda req: []
        return agent

    def test_execute_generates_test_cases(self):
        """测试用例生成成功"""
        requirement = make_requirement()
        requirement.function_points = [FunctionPoint(name="登录", description="用户登录")]

        result = self._build_agent().run(requirement)

        assert result.is_success()
        assert len(result.data["test_cases"]) == 1
        assert result.data["test_cases"][0].title == "正常登录"
        assert result.metrics["total_cases"] == 1

    def test_execute_rejects_invalid_input(self):
        """非 Requirement 输入应返回失败"""
        result = TestGeneratorAgent().run("not-a-requirement")

        assert not result.is_success()
        assert result.error


class TestBugCorrelatorAgent:
    """BUG关联Agent测试"""

    def test_execute_correlates_bugs(self):
        """测试BUG关联成功"""
        requirement = make_requirement()
        agent = BugCorrelatorAgent()

        with patch.object(agent, "_find_similar_bugs", return_value=[]), \
                patch.object(agent, "_analyze_bug_patterns", return_value={"patterns": []}), \
                patch.object(agent, "_generate_exception_test_cases", return_value=[]), \
                patch.object(agent, "_assess_risk", return_value={"risk_level": "低"}):
            result = agent.run({"requirement": requirement, "historical_bugs": []})

        assert result.is_success(), result.error
        assert result.data["requirement_id"] == requirement.req_id
        assert result.data["similar_bugs"] == []

    def test_execute_rejects_missing_requirement(self):
        """缺少需求对象时应返回失败"""
        result = BugCorrelatorAgent().run({})

        assert not result.is_success()
        assert result.error

    def test_exception_cases_built_from_requirement(self):
        """无历史BUG时，需求异常场景应真实落成异常用例（回归：TestCase 缺 test_id 直接抛错）"""
        requirement = Requirement(
            req_id="REQ-EXC-001",
            title="下单用券",
            content="下单时使用优惠券抵扣",
            exception_scenarios=["并发提交时重复抵扣", "券过期后仍被选用"],
        )

        result = BugCorrelatorAgent().run(
            {"requirement": requirement, "historical_bugs": []}
        )

        assert result.is_success(), result.error
        cases = result.data["exception_test_cases"]
        assert len(cases) == 2
        assert all(case.test_id for case in cases)
        assert len({case.test_id for case in cases}) == 2
        assert {case.exception_scenario for case in cases} == set(
            requirement.exception_scenarios
        )


@pytest.mark.parametrize(
    "agent_cls",
    [
        RequirementParserAgent,
        DeepAnalyzerAgent,
        TestGeneratorAgent,
        BugCorrelatorAgent,
        BugAnalyzerAgent,
    ],
)
def test_agent_init_keeps_prompt_manager_and_lazy_client(agent_cls):
    """回归：__init__ 必须持有 prompt_manager；LLM 客户端不得在 __init__ 里捕获。

    客户端若在 __init__ 捕获，模块级单例服务会把首个请求用户的模型配置
    泄漏给后续所有用户；前置的冒烟脚本曾因此报
    "'RequirementParserAgent' object has no attribute '_prompt_manager'"。
    """
    agent = agent_cls()

    assert agent._prompt_manager is not None
    assert "_llm_client" not in vars(agent), "LLM 客户端必须按调用时解析，不能缓存在实例上"
    assert agent._llm_client is not None

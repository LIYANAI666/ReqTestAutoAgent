"""
Agent单元测试
测试各个Agent的核心功能
"""
import pytest
from unittest.mock import MagicMock, patch

from agents.base_agent import BaseAgent
from agents.requirement_parser_agent import RequirementParserAgent
from agents.test_generator_agent import TestGeneratorAgent
from agents.bug_correlator_agent import BugCorrelatorAgent
from agents.change_detection_agent import ChangeDetectionAgent

from core.models.requirement import Requirement
from core.models.testcase import TestCase
from core.models.base import Priority, TestMethod


class TestBaseAgent:
    """基础Agent测试"""

    def test_base_agent_initialization(self):
        """测试基础Agent初始化"""
        agent = BaseAgent()
        
        assert agent.name == "BaseAgent"
        assert agent.description == "基础Agent"

    def test_base_agent_execute(self):
        """测试基础Agent执行方法"""
        agent = BaseAgent()
        
        with pytest.raises(NotImplementedError):
            agent.execute("test")


class TestRequirementParserAgent:
    """需求解析Agent测试"""

    def test_parse_requirement_success(self):
        """测试需求解析成功"""
        with patch("agents.requirement_parser_agent.RequirementParserAgent._call_llm") as mock_call:
            mock_call.return_value = {
                "title": "登录功能",
                "description": "用户登录系统",
                "function_points": ["功能点1"],
                "business_rules": ["规则1"],
                "exception_scenarios": ["异常场景1"],
                "input_fields": ["用户名", "密码"],
                "output_fields": ["登录结果"]
            }
            
            agent = RequirementParserAgent()
            result = agent.parse_requirement("用户登录功能需求")
            
            assert isinstance(result, Requirement)
            assert result.title == "登录功能"
            assert len(result.function_points) == 1

    def test_parse_requirement_with_file(self, temp_file):
        """测试从文件解析需求"""
        with patch("agents.requirement_parser_agent.RequirementParserAgent._call_llm") as mock_call:
            mock_call.return_value = {
                "title": "文件需求",
                "description": "从文件解析的需求",
                "function_points": [],
                "business_rules": [],
                "exception_scenarios": [],
                "input_fields": [],
                "output_fields": []
            }
            
            agent = RequirementParserAgent()
            result = agent.parse_requirement_from_file(temp_file)
            
            assert isinstance(result, Requirement)
            assert result.title == "文件需求"


class TestTestGeneratorAgent:
    """测试用例生成Agent测试"""

    def test_generate_test_cases_success(self):
        """测试用例生成成功"""
        requirement = Requirement(
            req_id="REQ-001",
            title="登录功能",
            content="用户登录系统",
            function_points=["登录验证"],
            business_rules=["用户名密码验证"],
            input_fields=["用户名", "密码"]
        )
        
        with patch("agents.test_generator_agent.TestGeneratorAgent._call_llm") as mock_call:
            mock_call.return_value = {
                "test_cases": [
                    {
                        "test_id": "TC-001",
                        "title": "正常登录",
                        "module": "登录模块",
                        "test_method": "等价类划分",
                        "priority": "P0",
                        "preconditions": ["系统正常"],
                        "steps": [
                            {"step_number": 1, "action": "输入用户名", "expected_result": "输入成功"},
                            {"step_number": 2, "action": "输入密码", "expected_result": "输入成功"},
                            {"step_number": 3, "action": "点击登录", "expected_result": "登录成功"}
                        ],
                        "expected_result": "跳转到首页"
                    }
                ],
                "metrics": {"total_cases": 1, "coverage": 80}
            }
            
            agent = TestGeneratorAgent()
            test_cases, metrics = agent.generate_test_cases(requirement)
            
            assert isinstance(test_cases, list)
            assert len(test_cases) == 1
            assert isinstance(test_cases[0], TestCase)
            assert test_cases[0].title == "正常登录"

    def test_generate_with_multiple_methods(self):
        """测试使用多种测试方法生成"""
        requirement = Requirement(
            req_id="REQ-002",
            title="搜索功能",
            content="用户搜索内容"
        )
        
        with patch("agents.test_generator_agent.TestGeneratorAgent._call_llm") as mock_call:
            mock_call.return_value = {
                "test_cases": [],
                "metrics": {"total_cases": 0, "coverage": 0}
            }
            
            agent = TestGeneratorAgent()
            test_cases, metrics = agent.generate_test_cases(
                requirement,
                test_methods=["equivalence_class", "boundary_value"]
            )
            
            assert isinstance(test_cases, list)


class TestBugCorrelatorAgent:
    """BUG关联Agent测试"""

    def test_find_similar_bugs(self):
        """测试查找相似BUG"""
        requirement = Requirement(
            req_id="REQ-001",
            title="登录功能",
            content="用户登录系统"
        )
        
        mock_bugs = [
            {"bug_id": "BUG-001", "title": "登录失败", "description": "登录功能异常"},
            {"bug_id": "BUG-002", "title": "密码错误", "description": "密码验证失败"}
        ]
        
        with patch("agents.bug_correlator_agent.BugCorrelatorAgent._find_similar_bugs") as mock_find:
            mock_find.return_value = mock_bugs
            
            agent = BugCorrelatorAgent()
            result = agent.find_similar_bugs(requirement, mock_bugs)
            
            assert isinstance(result, list)
            assert len(result) == 2

    def test_generate_exception_cases(self):
        """测试生成异常场景用例"""
        requirement = Requirement(
            req_id="REQ-001",
            title="登录功能",
            content="用户登录系统"
        )
        
        similar_bugs = [
            {"bug_id": "BUG-001", "title": "空密码登录", "description": "空密码导致崩溃"}
        ]
        
        with patch("agents.bug_correlator_agent.BugCorrelatorAgent._call_llm") as mock_call:
            mock_call.return_value = {
                "exception_cases": [
                    {
                        "test_id": "TC-EX001",
                        "title": "空密码登录测试",
                        "module": "登录模块",
                        "test_method": "错误推测法",
                        "priority": "P1",
                        "preconditions": [],
                        "steps": [
                            {"step_number": 1, "action": "输入用户名", "expected_result": "输入成功"},
                            {"step_number": 2, "action": "输入空密码", "expected_result": "输入成功"},
                            {"step_number": 3, "action": "点击登录", "expected_result": "提示错误"}
                        ],
                        "expected_result": "不应崩溃"
                    }
                ]
            }
            
            agent = BugCorrelatorAgent()
            exception_cases = agent.generate_exception_cases(requirement, similar_bugs)
            
            assert isinstance(exception_cases, list)
            assert len(exception_cases) == 1


class TestChangeDetectionAgent:
    """变更检测Agent测试"""

    def test_detect_changes(self):
        """测试变更检测"""
        old_requirement = Requirement(
            req_id="REQ-001",
            title="登录功能",
            content="用户名3-20字符，密码6-16字符"
        )
        
        new_requirement = Requirement(
            req_id="REQ-001",
            title="登录功能",
            content="用户名3-20字符，密码8-20字符"
        )
        
        with patch("agents.change_detection_agent.ChangeDetectionAgent._call_llm") as mock_call:
            mock_call.return_value = {
                "changes_detected": True,
                "change_type": "MODIFICATION",
                "changed_fields": ["密码长度要求"],
                "impacted_test_cases": ["TC-001", "TC-002"],
                "suggestions": ["更新密码长度相关测试用例"]
            }
            
            agent = ChangeDetectionAgent()
            result = agent.detect_changes(old_requirement, new_requirement)
            
            assert result["changes_detected"] is True
            assert result["change_type"] == "MODIFICATION"
            assert len(result["impacted_test_cases"]) == 2

    def test_no_changes_detected(self):
        """测试无变更检测"""
        requirement1 = Requirement(
            req_id="REQ-001",
            title="登录功能",
            content="相同内容"
        )
        
        requirement2 = Requirement(
            req_id="REQ-001",
            title="登录功能",
            content="相同内容"
        )
        
        with patch("agents.change_detection_agent.ChangeDetectionAgent._call_llm") as mock_call:
            mock_call.return_value = {
                "changes_detected": False,
                "change_type": "NONE",
                "changed_fields": [],
                "impacted_test_cases": [],
                "suggestions": []
            }
            
            agent = ChangeDetectionAgent()
            result = agent.detect_changes(requirement1, requirement2)
            
            assert result["changes_detected"] is False
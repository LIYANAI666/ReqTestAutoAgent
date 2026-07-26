"""
集成测试
测试多个组件之间的协作
"""
import pytest
from unittest.mock import MagicMock, patch

from orchestrator.main_orchestrator import MainOrchestrator, get_orchestrator
from orchestrator.workflow_state import WorkflowState, WorkflowStage, WorkflowStatus
from core.models.requirement import Requirement
from core.models.testcase import TestCase
from core.models.base import Priority, TestMethod


class TestOrchestratorIntegration:
    """编排器集成测试"""

    def test_full_workflow_execution(self):
        """测试完整工作流执行"""
        with patch("orchestrator.main_orchestrator.RequirementParserAgent") as MockParser, \
             patch("orchestrator.main_orchestrator.TestGeneratorAgent") as MockGenerator, \
             patch("orchestrator.main_orchestrator.BugCorrelatorAgent") as MockBugCorrelator, \
             patch("orchestrator.main_orchestrator.ChangeDetectionAgent") as MockChangeDetector, \
             patch("orchestrator.main_orchestrator.RequirementService") as MockReqService, \
             patch("orchestrator.main_orchestrator.TestCaseService") as MockTestCaseService:
            
            # 设置mock返回值
            mock_parser = MockParser.return_value
            mock_parser.parse_requirement.return_value = Requirement(
                req_id="REQ-TEST001",
                title="测试需求",
                content="测试内容"
            )
            
            mock_generator = MockGenerator.return_value
            mock_generator.generate_test_cases.return_value = (
                [TestCase(test_id="TC-001", title="测试用例")],
                {"total_cases": 1, "coverage": 80}
            )
            
            mock_bug_correlator = MockBugCorrelator.return_value
            mock_bug_correlator.find_similar_bugs.return_value = []
            mock_bug_correlator.generate_exception_cases.return_value = []
            
            mock_change_detector = MockChangeDetector.return_value
            mock_change_detector.detect_changes.return_value = {
                "changes_detected": False,
                "change_type": "NONE"
            }
            
            mock_req_service = MockReqService.return_value
            mock_req_service.save_requirement.return_value = {"requirement_id": "REQ-TEST001"}
            
            mock_testcase_service = MockTestCaseService.return_value
            mock_testcase_service.save_test_cases.return_value = ["TC-001"]
            
            # 执行工作流
            orchestrator = MainOrchestrator()
            result = orchestrator.execute_full_workflow(
                requirement_text="测试需求文本",
                project_id="proj-test"
            )
            
            # 验证结果
            assert result.success is True
            assert result.total_test_cases == 1
            assert result.workflow_id is not None

    def test_workflow_state_tracking(self):
        """测试工作流状态跟踪"""
        with patch("orchestrator.main_orchestrator.RequirementParserAgent") as MockParser, \
             patch("orchestrator.main_orchestrator.TestGeneratorAgent") as MockGenerator, \
             patch("orchestrator.main_orchestrator.BugCorrelatorAgent") as MockBugCorrelator, \
             patch("orchestrator.main_orchestrator.ChangeDetectionAgent") as MockChangeDetector, \
             patch("orchestrator.main_orchestrator.RequirementService") as MockReqService, \
             patch("orchestrator.main_orchestrator.TestCaseService") as MockTestCaseService:
            
            # 设置mock返回值
            MockParser.return_value.parse_requirement.return_value = Requirement(
                req_id="REQ-TEST001",
                title="测试需求",
                content="测试内容"
            )
            
            MockGenerator.return_value.generate_test_cases.return_value = (
                [TestCase(test_id="TC-001", title="测试用例")],
                {"total_cases": 1, "coverage": 80}
            )
            
            MockBugCorrelator.return_value.find_similar_bugs.return_value = []
            MockBugCorrelator.return_value.generate_exception_cases.return_value = []
            
            MockChangeDetector.return_value.detect_changes.return_value = {
                "changes_detected": False,
                "change_type": "NONE"
            }
            
            MockReqService.return_value.save_requirement.return_value = {"requirement_id": "REQ-TEST001"}
            MockTestCaseService.return_value.save_test_cases.return_value = ["TC-001"]
            
            # 执行工作流并获取状态
            orchestrator = MainOrchestrator()
            result = orchestrator.execute_full_workflow(
                requirement_text="测试需求文本",
                project_id="proj-test"
            )
            
            # 验证状态
            assert result.status == "completed"
            assert "parsing" in result.stage_durations
            assert "generating" in result.stage_durations

    def test_workflow_with_bug_correlation(self):
        """测试带BUG关联的工作流"""
        from core.models.bug import Bug
        from core.models.base import BugSeverity, BugStatus
        
        mock_bugs = [
            Bug(
                bug_id="BUG-001",
                title="登录失败BUG",
                description="登录功能异常",
                module="登录模块",
                bug_type="功能缺陷",
                severity=BugSeverity.HIGH,
                status=BugStatus.NEW
            )
        ]
        
        with patch("orchestrator.main_orchestrator.RequirementParserAgent") as MockParser, \
             patch("orchestrator.main_orchestrator.TestGeneratorAgent") as MockGenerator, \
             patch("orchestrator.main_orchestrator.BugCorrelatorAgent") as MockBugCorrelator, \
             patch("orchestrator.main_orchestrator.ChangeDetectionAgent") as MockChangeDetector, \
             patch("orchestrator.main_orchestrator.RequirementService") as MockReqService, \
             patch("orchestrator.main_orchestrator.TestCaseService") as MockTestCaseService:
            
            MockParser.return_value.parse_requirement.return_value = Requirement(
                req_id="REQ-TEST001",
                title="登录功能",
                content="登录功能需求"
            )
            
            MockGenerator.return_value.generate_test_cases.return_value = (
                [TestCase(test_id="TC-001", title="正常登录")],
                {"total_cases": 1, "coverage": 80}
            )
            
            MockBugCorrelator.return_value.find_similar_bugs.return_value = mock_bugs
            MockBugCorrelator.return_value.generate_exception_cases.return_value = [
                TestCase(test_id="TC-EX001", title="异常登录场景")
            ]
            
            MockChangeDetector.return_value.detect_changes.return_value = {
                "changes_detected": False,
                "change_type": "NONE"
            }
            
            MockReqService.return_value.save_requirement.return_value = {"requirement_id": "REQ-TEST001"}
            MockTestCaseService.return_value.save_test_cases.return_value = ["TC-001", "TC-EX001"]
            
            # 执行工作流
            orchestrator = MainOrchestrator()
            result = orchestrator.execute_full_workflow(
                requirement_text="登录功能需求",
                project_id="proj-test",
                historical_bugs=mock_bugs
            )
            
            # 验证结果
            assert result.exception_cases_count == 1
            assert result.similar_bugs_count == 1

    def test_workflow_with_change_detection(self):
        """测试带变更检测的工作流"""
        old_requirement = Requirement(
            req_id="REQ-TEST001",
            title="登录功能",
            content="密码长度6-16字符"
        )
        
        new_requirement = Requirement(
            req_id="REQ-TEST001",
            title="登录功能",
            content="密码长度8-20字符"
        )
        
        with patch("orchestrator.main_orchestrator.RequirementParserAgent") as MockParser, \
             patch("orchestrator.main_orchestrator.TestGeneratorAgent") as MockGenerator, \
             patch("orchestrator.main_orchestrator.BugCorrelatorAgent") as MockBugCorrelator, \
             patch("orchestrator.main_orchestrator.ChangeDetectionAgent") as MockChangeDetector, \
             patch("orchestrator.main_orchestrator.RequirementService") as MockReqService, \
             patch("orchestrator.main_orchestrator.TestCaseService") as MockTestCaseService:
            
            MockParser.return_value.parse_requirement.return_value = new_requirement
            
            MockGenerator.return_value.generate_test_cases.return_value = (
                [TestCase(test_id="TC-001", title="密码测试")],
                {"total_cases": 1, "coverage": 80}
            )
            
            MockBugCorrelator.return_value.find_similar_bugs.return_value = []
            MockBugCorrelator.return_value.generate_exception_cases.return_value = []
            
            MockChangeDetector.return_value.detect_changes.return_value = {
                "changes_detected": True,
                "change_type": "MODIFICATION",
                "changed_fields": ["密码长度"],
                "impacted_test_cases": ["TC-001"],
                "suggestions": ["更新密码测试用例"]
            }
            
            MockReqService.return_value.save_requirement.return_value = {"requirement_id": "REQ-TEST001"}
            MockTestCaseService.return_value.save_test_cases.return_value = ["TC-001"]
            
            # 执行工作流
            orchestrator = MainOrchestrator()
            result = orchestrator.execute_full_workflow(
                requirement_text="密码长度8-20字符",
                project_id="proj-test",
                previous_requirement=old_requirement
            )
            
            # 验证结果
            assert result.change_detected is True

    def test_workflow_error_handling(self):
        """测试工作流错误处理"""
        with patch("orchestrator.main_orchestrator.RequirementParserAgent") as MockParser:
            MockParser.return_value.parse_requirement.side_effect = Exception("解析失败")
            
            orchestrator = MainOrchestrator()
            result = orchestrator.execute_full_workflow(
                requirement_text="测试需求",
                project_id="proj-test"
            )
            
            # 验证错误处理
            assert result.success is False
            assert "error" in result.message.lower()

    def test_workflow_config_disable_stages(self):
        """测试禁用某些阶段的工作流"""
        with patch("orchestrator.main_orchestrator.RequirementParserAgent") as MockParser, \
             patch("orchestrator.main_orchestrator.TestGeneratorAgent") as MockGenerator, \
             patch("orchestrator.main_orchestrator.RequirementService") as MockReqService, \
             patch("orchestrator.main_orchestrator.TestCaseService") as MockTestCaseService:
            
            MockParser.return_value.parse_requirement.return_value = Requirement(
                req_id="REQ-TEST001",
                title="测试需求",
                content="测试内容"
            )
            
            MockGenerator.return_value.generate_test_cases.return_value = (
                [TestCase(test_id="TC-001", title="测试用例")],
                {"total_cases": 1, "coverage": 80}
            )
            
            MockReqService.return_value.save_requirement.return_value = {"requirement_id": "REQ-TEST001"}
            MockTestCaseService.return_value.save_test_cases.return_value = ["TC-001"]
            
            # 创建禁用BUG关联和变更检测的配置
            from orchestrator.main_orchestrator import WorkflowConfig
            config = WorkflowConfig(
                enable_parsing=True,
                enable_generation=True,
                enable_bug_correlation=False,
                enable_change_detection=False
            )
            
            orchestrator = MainOrchestrator(config=config)
            result = orchestrator.execute_full_workflow(
                requirement_text="测试需求文本",
                project_id="proj-test"
            )
            
            # 验证结果
            assert result.success is True
            assert result.exception_cases_count == 0
            assert result.similar_bugs_count == 0
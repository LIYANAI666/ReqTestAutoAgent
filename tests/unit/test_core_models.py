"""
核心模型单元测试
测试需求、测试用例、BUG等核心数据模型
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from core.models.requirement import Requirement
from core.models.testcase import TestCase
from core.models.base import TestStep, FunctionPoint, InputField, OutputField
from core.models.bug import Bug
from core.models.base import Priority, TestMethod, TestCaseStatus, BugSeverity, BugStatus


class TestRequirementModel:
    """需求模型测试"""

    def test_requirement_creation(self):
        """测试需求对象创建"""
        req = Requirement(
            req_id="REQ-001",
            title="测试需求",
            description="测试描述",
            content="测试内容",
            module="测试模块",
            version="1.0",
            priority=Priority.P1,
            function_points=[
                FunctionPoint(name="功能点1", description="功能描述1"),
                FunctionPoint(name="功能点2", description="功能描述2")
            ],
            business_rules=["规则1"],
            exception_scenarios=["异常场景1"],
            input_fields=[InputField(name="输入1", field_type="string")],
            output_fields=[OutputField(name="输出1", field_type="string")]
        )
        
        assert req.req_id == "REQ-001"
        assert req.title == "测试需求"
        assert req.priority == Priority.P1
        assert len(req.function_points) == 2

    def test_requirement_default_values(self):
        """测试需求默认值"""
        req = Requirement(
            req_id="REQ-002",
            title="测试需求"
        )
        
        assert req.version == "1.0"
        assert req.priority == Priority.P1
        assert req.function_points == []
        assert req.business_rules == []


class TestTestCaseModel:
    """测试用例模型测试"""

    def test_test_case_creation(self):
        """测试用例对象创建"""
        steps = [
            TestStep(step_number=1, action="操作1", expected_result="结果1"),
            TestStep(step_number=2, action="操作2", expected_result="结果2")
        ]
        
        tc = TestCase(
            test_id="TC-001",
            title="测试用例",
            description="测试描述",
            module="测试模块",
            test_method=TestMethod.EQUIVALENCE_CLASS,
            priority=Priority.P0,
            status=TestCaseStatus.GENERATED,
            preconditions=["前置条件"],
            steps=steps,
            expected_result="预期结果",
            tags=["标签1"]
        )
        
        assert tc.test_id == "TC-001"
        assert tc.test_method == TestMethod.EQUIVALENCE_CLASS
        assert len(tc.steps) == 2
        assert tc.steps[0].action == "操作1"

    def test_test_step_creation(self):
        """测试步骤对象创建"""
        step = TestStep(
            step_number=1,
            action="点击按钮",
            expected_result="页面跳转"
        )
        
        assert step.step_number == 1
        assert step.action == "点击按钮"
        assert step.expected_result == "页面跳转"

    def test_test_data_field(self):
        """测试用例数据字段"""
        tc = TestCase(
            test_id="TC-001",
            title="测试用例",
            test_data={"username": "test", "password": "123456"}
        )
        
        assert tc.test_data["username"] == "test"
        assert tc.test_data["password"] == "123456"


class TestBugModel:
    """BUG模型测试"""

    def test_bug_creation(self):
        """测试BUG对象创建"""
        bug = Bug(
            bug_id="BUG-001",
            title="测试BUG",
            description="BUG描述",
            module="测试模块",
            bug_type="功能缺陷",
            severity=BugSeverity.CRITICAL,
            status=BugStatus.NEW,
            reproduction_steps=["步骤1", "步骤2"],
            similar_requirements=["REQ-001"]
        )
        
        assert bug.bug_id == "BUG-001"
        assert bug.severity == BugSeverity.CRITICAL
        assert bug.status == BugStatus.NEW
        assert len(bug.reproduction_steps) == 2

    def test_bug_severity_values(self):
        """测试BUG严重程度值"""
        assert BugSeverity.BLOCKER.value == "blocker"
        assert BugSeverity.CRITICAL.value == "critical"
        assert BugSeverity.MAJOR.value == "major"
        assert BugSeverity.MINOR.value == "minor"
        assert BugSeverity.TRIVIAL.value == "trivial"


class TestBaseEnums:
    """基础枚举测试"""

    def test_priority_enum(self):
        """测试优先级枚举"""
        assert Priority.P0.value == "P0"
        assert Priority.P1.value == "P1"
        assert Priority.P2.value == "P2"
        assert Priority.P3.value == "P3"

    def test_test_method_enum(self):
        """测试测试方法枚举"""
        assert TestMethod.EQUIVALENCE_CLASS.value == "等价类划分"
        assert TestMethod.BOUNDARY_VALUE.value == "边界值分析"
        assert TestMethod.SCENARIO.value == "场景法"
        assert TestMethod.ERROR_GUESSING.value == "错误推测法"

    def test_test_case_status_enum(self):
        """测试用例状态枚举"""
        assert TestCaseStatus.GENERATED.value == "generated"
        assert TestCaseStatus.REVIEWING.value == "reviewing"
        assert TestCaseStatus.APPROVED.value == "approved"


class TestFunctionPointModel:
    """功能点模型测试"""

    def test_function_point_creation(self):
        """测试功能点对象创建"""
        fp = FunctionPoint(
            name="登录功能",
            description="用户登录系统",
            input_fields=[
                InputField(name="username", field_type="string", required=True),
                InputField(name="password", field_type="string", required=True)
            ],
            output_fields=[
                OutputField(name="token", field_type="string")
            ],
            business_rules=["用户名长度3-20字符"]
        )
        
        assert fp.name == "登录功能"
        assert len(fp.input_fields) == 2
        assert len(fp.output_fields) == 1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
"""
测试用例生成Agent
根据需求自动生成测试用例
"""
from typing import Any, Dict, List, Optional, Set
from datetime import datetime
import json

from agents.base import BaseAgent, AgentResult
from integrations.llm import get_llm_client, get_prompt_manager
from core.models.requirement import Requirement
from core.models.testcase import (
    TestCase, TestStep, TestMethod, Priority
)
from core.models.base import InputField
from utils.logger import get_logger

logger = get_logger(__name__)


class TestGeneratorAgent(BaseAgent):
    """
    测试用例生成Agent
    
    基于需求自动生成测试用例，支持多种测试方法
    """
    __test__ = False  # 避免 pytest 因 Test 前缀误收集
    
    def __init__(self):
        super().__init__(
            name="test_generator",
            description="根据需求生成测试用例",
            max_retries=3,
            timeout=180
        )

        self._prompt_manager = get_prompt_manager()

    @property
    def _llm_client(self):
        """按调用时解析客户端：Service 为模块级单例，若在 __init__ 里捕获，会把首个请求用户的模型配置泄漏给后续所有用户"""
        return get_llm_client(task="generation")
    
    def validate_input(self, input_data: Any) -> bool:
        """
        验证输入数据
        
        Args:
            input_data: 输入数据
        
        Returns:
            验证是否通过
        """
        if isinstance(input_data, Requirement):
            return True
        
        if isinstance(input_data, dict):
            if "requirement" in input_data:
                return isinstance(input_data["requirement"], Requirement)
            if "function_points" in input_data:
                return True
        
        return False
    
    def execute(self, input_data: Any, **kwargs) -> AgentResult:
        """
        执行测试用例生成
        
        Args:
            input_data: 输入数据（Requirement对象或包含requirement的字典）
            **kwargs: 额外参数
        
        Returns:
            Agent执行结果
        """
        # 提取Requirement
        if isinstance(input_data, Requirement):
            requirement = input_data
        elif isinstance(input_data, dict):
            requirement = input_data.get("requirement")
        else:
            return AgentResult.failure("无效的输入数据类型")
        
        if not requirement:
            return AgentResult.failure("未提供有效的需求对象")
        
        self._context.add_step("start_generation", {
            "requirement_id": requirement.req_id
        })
        
        try:
            # 获取指定的测试方法
            test_methods = kwargs.get("test_methods", [
                TestMethod.EQUIVALENCE_CLASS,
                TestMethod.BOUNDARY_VALUE,
                TestMethod.SCENARIO
            ])
            
            # 获取优先级
            priority_filter = kwargs.get("priority_filter", None)
            
            # 生成所有测试用例
            all_test_cases = []
            
            # 1. 生成等价类测试用例
            if TestMethod.EQUIVALENCE_CLASS in test_methods:
                ec_cases = self._generate_equivalence_class_cases(requirement)
                all_test_cases.extend(ec_cases)
                self._context.add_step("equivalence_class", {
                    "count": len(ec_cases)
                })
            
            # 2. 生成边界值测试用例
            if TestMethod.BOUNDARY_VALUE in test_methods:
                bv_cases = self._generate_boundary_value_cases(requirement)
                all_test_cases.extend(bv_cases)
                self._context.add_step("boundary_value", {
                    "count": len(bv_cases)
                })
            
            # 3. 生成场景测试用例
            if TestMethod.SCENARIO in test_methods:
                scenario_cases = self._generate_scenario_cases(requirement)
                all_test_cases.extend(scenario_cases)
                self._context.add_step("scenario_test", {
                    "count": len(scenario_cases)
                })
            
            # 4. 生成异常场景测试用例
            exception_cases = self._generate_exception_cases(requirement)
            all_test_cases.extend(exception_cases)
            self._context.add_step("exception_cases", {
                "count": len(exception_cases)
            })
            
            # 5. 根据优先级过滤
            if priority_filter:
                all_test_cases = self._filter_by_priority(all_test_cases, priority_filter)
            
            # 6. 去重
            all_test_cases = self._deduplicate_cases(all_test_cases)
            
            # 7. 分配用例ID
            for idx, case in enumerate(all_test_cases, 1):
                if not case.test_id:
                    case.test_id = f"TC{requirement.req_id[:8]}{idx:03d}"
            
            self._context.add_step("generation_complete", {
                "total_cases": len(all_test_cases)
            })
            
            return AgentResult.success(
                data={
                    "test_cases": all_test_cases,
                    "requirement_id": requirement.req_id,
                    "test_methods_used": [m.value for m in test_methods]
                },
                metrics={
                    "total_cases": len(all_test_cases),
                    "equivalence_class_count": len([c for c in all_test_cases if c.test_method == TestMethod.EQUIVALENCE_CLASS]),
                    "boundary_value_count": len([c for c in all_test_cases if c.test_method == TestMethod.BOUNDARY_VALUE]),
                    "scenario_test_count": len([c for c in all_test_cases if c.test_method == TestMethod.SCENARIO]),
                    "exception_count": len([c for c in all_test_cases if c.exception_scenario])
                }
            )
        
        except Exception as e:
            logger.opt(exception=True).error(f"测试用例生成失败: {str(e)}")
            return AgentResult.failure(f"测试用例生成失败: {str(e)}")
    
    def _generate_equivalence_class_cases(self, requirement: Requirement) -> List[TestCase]:
        """
        生成等价类测试用例
        
        Args:
            requirement: 需求对象
        
        Returns:
            测试用例列表
        """
        test_cases = []
        
        # 遍历功能点和输入字段
        for fp in requirement.function_points:
            for field in requirement.input_fields:
                # 生成等价类
                ec_cases = self._generate_equivalence_class_for_field(fp, field)
                test_cases.extend(ec_cases)
        
        # 如果没有具体字段，生成基于功能点的通用等价类
        if not test_cases and requirement.function_points:
            ec_cases = self._generate_general_equivalence_cases(requirement)
            test_cases.extend(ec_cases)
        
        return test_cases
    
    def _generate_equivalence_class_for_field(self, fp, field) -> List[TestCase]:
        """
        为单个字段生成等价类测试用例
        
        Args:
            fp: 功能点
            field: 输入字段
        
        Returns:
            测试用例列表
        """
        test_cases = []
        
        try:
            # 调用LLM生成等价类
            template = self._prompt_manager.get("equivalence_class_generation")
            
            if template:
                formatted = template.format(
                    field_name=field.name,
                    field_type=field.field_type,
                    constraints=field.constraints or "无"
                )
                result = self._llm_client.generate(formatted)
                
                ec_data = json.loads(result)
                
                # 转换为测试用例
                for ec in ec_data.get("valid_equivalence_classes", []):
                    case = TestCase(
                        title=f"{fp.name}-{field.name}-有效等价类-{ec['class_id']}",
                        module=fp.name,
                        test_method=TestMethod.EQUIVALENCE_CLASS,
                        preconditions=["系统正常登录"],
                        steps=self._create_steps_from_equivalence_class(ec, field),
                        test_data={"input": ec.get("representative_values", [])},
                        expected_result=ec.get("reason", ""),
                        priority=self._infer_priority_from_field(field),
                        tags=["等价类", field.name, fp.name]
                    )
                    test_cases.append(case)
                
                for ec in ec_data.get("invalid_equivalence_classes", []):
                    case = TestCase(
                        title=f"{fp.name}-{field.name}-无效等价类-{ec['class_id']}",
                        module=fp.name,
                        test_method=TestMethod.EQUIVALENCE_CLASS,
                        preconditions=["系统正常登录"],
                        steps=self._create_steps_from_equivalence_class(ec, field, is_valid=False),
                        test_data={"input": ec.get("representative_values", [])},
                        expected_result="应提示错误信息",
                        priority=Priority.P1,
                        tags=["等价类", "无效", field.name]
                    )
                    test_cases.append(case)
        
        except Exception as e:
            logger.warning(f"生成字段等价类失败: {field.name}, {str(e)}")
        
        return test_cases
    
    def _create_steps_from_equivalence_class(self, ec_data: Dict, field: InputField, is_valid: bool = True) -> List[TestStep]:
        """
        从等价类数据创建测试步骤
        
        Args:
            ec_data: 等价类数据
            field: 输入字段
            is_valid: 是否为有效等价类
        
        Returns:
            测试步骤列表
        """
        values = ec_data.get("representative_values", ["测试值"])
        first_value = values[0] if values else "测试值"
        
        steps = [
            TestStep(
                step_number=1,
                action=f"进入{field.name}功能模块",
                expected_result="成功进入"
            ),
            TestStep(
                step_number=2,
                action=f"输入{field.name}为: {first_value}",
                expected_result="输入成功" if is_valid else "输入失败或提示错误"
            ),
            TestStep(
                step_number=3,
                action="点击提交/确认按钮",
                expected_result="系统响应正常" if is_valid else "提示错误信息"
            )
        ]
        
        return steps
    
    def _generate_general_equivalence_cases(self, requirement: Requirement) -> List[TestCase]:
        """
        生成通用的等价类测试用例
        
        Args:
            requirement: 需求对象
        
        Returns:
            测试用例列表
        """
        test_cases = []
        
        for fp in requirement.function_points:
            # 有效输入测试
            test_cases.append(TestCase(
                title=f"{fp.name}-正常输入",
                module=fp.name,
                test_method=TestMethod.EQUIVALENCE_CLASS,
                preconditions=["系统正常登录", "测试数据准备完毕"],
                steps=[
                    TestStep(step_number=1, action=f"进入{fp.name}模块", expected_result="成功进入"),
                    TestStep(step_number=2, action="输入有效数据", expected_result="数据校验通过"),
                    TestStep(step_number=3, action="提交操作", expected_result="操作成功")
                ],
                test_data={"type": "valid"},
                expected_result="功能正常执行",
                priority=Priority.P0,
                tags=["等价类", "正常", fp.name]
            ))
            
            # 无效输入测试
            test_cases.append(TestCase(
                title=f"{fp.name}-无效输入",
                module=fp.name,
                test_method=TestMethod.EQUIVALENCE_CLASS,
                preconditions=["系统正常登录"],
                steps=[
                    TestStep(step_number=1, action=f"进入{fp.name}模块", expected_result="成功进入"),
                    TestStep(step_number=2, action="输入无效数据（如空值、特殊字符）", expected_result="数据校验失败"),
                    TestStep(step_number=3, action="尝试提交", expected_result="提示错误信息")
                ],
                test_data={"type": "invalid"},
                expected_result="提示相应错误信息",
                priority=Priority.P1,
                tags=["等价类", "无效", fp.name]
            ))
        
        return test_cases
    
    def _generate_boundary_value_cases(self, requirement: Requirement) -> List[TestCase]:
        """
        生成边界值测试用例
        
        Args:
            requirement: 需求对象
        
        Returns:
            测试用例列表
        """
        test_cases = []
        
        # 遍历功能点
        for fp in requirement.function_points:
            # 检查是否有数值类型的输入字段
            has_numeric = any(
                f.field_type in ["integer", "float", "number"]
                for f in requirement.input_fields
            )
            
            if has_numeric:
                # 生成边界值用例
                test_cases.append(TestCase(
                    title=f"{fp.name}-边界值测试",
                    module=fp.name,
                    test_method=TestMethod.BOUNDARY_VALUE,
                    preconditions=["系统正常登录"],
                    steps=[
                        TestStep(step_number=1, action=f"进入{fp.name}模块", expected_result="成功进入"),
                        TestStep(step_number=2, action="输入边界值数据（最小值、最大值）", expected_result="接受边界值"),
                        TestStep(step_number=3, action="输入边界外数据（最小值-1、最大值+1）", expected_result="拒绝或提示警告")
                    ],
                    test_data={"boundary_test": True},
                    expected_result="边界值处理正确",
                    priority=Priority.P1,
                    tags=["边界值", fp.name]
                ))
            else:
                # 生成通用边界测试
                test_cases.append(TestCase(
                    title=f"{fp.name}-边界条件测试",
                    module=fp.name,
                    test_method=TestMethod.BOUNDARY_VALUE,
                    preconditions=["系统正常登录"],
                    steps=[
                        TestStep(step_number=1, action=f"进入{fp.name}模块", expected_result="成功进入"),
                        TestStep(step_number=2, action="测试空输入", expected_result="提示必填"),
                        TestStep(step_number=3, action="测试超长输入", expected_result="截断或提示长度超限")
                    ],
                    test_data={"boundary_conditions": ["空", "超长"]},
                    expected_result="边界条件处理正确",
                    priority=Priority.P2,
                    tags=["边界值", fp.name]
                ))
        
        return test_cases
    
    def _generate_scenario_cases(self, requirement: Requirement) -> List[TestCase]:
        """
        生成场景测试用例
        
        Args:
            requirement: 需求对象
        
        Returns:
            测试用例列表
        """
        test_cases = []
        
        try:
            # 构建业务流描述
            business_flows = []
            for fp in requirement.function_points:
                business_flows.append(f"- {fp.name}: {fp.description}")
            
            business_rules = [r.description for r in requirement.business_rules]
            
            # 调用LLM生成场景
            template = self._prompt_manager.get("scenario_test_generation")
            
            if template:
                formatted = template.format(
                    business_flow="\n".join(business_flows),
                    alternative_flows="\n".join(business_rules)
                )
                result = self._llm_client.generate(formatted)
                
                scenario_data = json.loads(result)
                
                # 转换场景为测试用例
                for sc in scenario_data.get("scenarios", []):
                    steps = [
                        TestStep(
                            step_number=idx + 1,
                            action=step,
                            expected_result=""
                        )
                        for idx, step in enumerate(sc.get("flow", []))
                    ]
                    
                    case = TestCase(
                        title=sc.get("title", "未命名场景"),
                        module=sc.get("title", "").split("-")[0].strip(),
                        test_method=TestMethod.SCENARIO,
                        preconditions=["系统正常登录"],
                        steps=steps,
                        test_data=sc.get("test_data", {}),
                        expected_result=sc.get("expected_result", ""),
                        priority=Priority[sc.get("priority", "P1")],
                        tags=["场景测试"]
                    )
                    test_cases.append(case)
        
        except Exception as e:
            logger.warning(f"生成场景测试用例失败: {str(e)}")
        
        # 如果LLM生成失败，生成默认场景
        if not test_cases:
            for fp in requirement.function_points:
                test_cases.append(TestCase(
                    title=f"{fp.name}-主流程测试",
                    module=fp.name,
                    test_method=TestMethod.SCENARIO,
                    preconditions=["系统正常登录", "测试数据准备完毕"],
                    steps=[
                        TestStep(step_number=1, action=f"进入{fp.name}模块", expected_result="成功进入"),
                        TestStep(step_number=2, action="按照正常流程操作", expected_result="流程顺利完成"),
                        TestStep(step_number=3, action="验证结果", expected_result="结果符合预期")
                    ],
                    test_data={"scenario": "main_flow"},
                    expected_result="主流程执行成功",
                    priority=Priority.P0,
                    tags=["场景测试", "主流程", fp.name]
                ))
        
        return test_cases
    
    def _generate_exception_cases(self, requirement: Requirement) -> List[TestCase]:
        """
        生成异常场景测试用例
        
        Args:
            requirement: 需求对象
        
        Returns:
            测试用例列表
        """
        test_cases = []
        
        # 基于需求中的异常场景
        for exception in requirement.exception_scenarios:
            test_cases.append(TestCase(
                title=f"异常-{exception}",
                module=exception.split("-")[0] if "-" in exception else "通用",
                test_method=TestMethod.ERROR_GUESSING,
                preconditions=["系统正常登录"],
                steps=[
                    TestStep(step_number=1, action="进入相关功能模块", expected_result="成功进入"),
                    TestStep(step_number=2, action=f"触发异常场景: {exception}", expected_result="系统正确处理"),
                    TestStep(step_number=3, action="验证错误处理", expected_result="错误提示清晰合理")
                ],
                test_data={"exception": exception},
                expected_result="异常被正确处理",
                priority=Priority.P1,
                exception_scenario=exception,
                tags=["异常测试", exception]
            ))
        
        # 生成通用异常场景
        common_exceptions = [
            "网络中断",
            "服务超时",
            "数据为空",
            "并发冲突",
            "权限不足"
        ]
        
        for exc in common_exceptions:
            if exc not in requirement.exception_scenarios:
                test_cases.append(TestCase(
                    title=f"异常-{exc}",
                    module="通用",
                    test_method=TestMethod.ERROR_GUESSING,
                    preconditions=["系统正常登录"],
                    steps=[
                        TestStep(step_number=1, action=f"模拟{exc}场景", expected_result="触发异常"),
                        TestStep(step_number=2, action="观察系统响应", expected_result="给出友好提示"),
                        TestStep(step_number=3, action="恢复正常后重试", expected_result="操作成功")
                    ],
                    test_data={"exception": exc},
                    expected_result="异常处理得当",
                    priority=Priority.P2,
                    exception_scenario=exc,
                    tags=["异常测试", exc]
                ))
        
        return test_cases
    
    def _filter_by_priority(self, test_cases: List[TestCase], priority_filter: Set[Priority]) -> List[TestCase]:
        """
        按优先级过滤测试用例
        
        Args:
            test_cases: 测试用例列表
            priority_filter: 优先级集合
        
        Returns:
            过滤后的测试用例列表
        """
        return [c for c in test_cases if c.priority in priority_filter]
    
    def _deduplicate_cases(self, test_cases: List[TestCase]) -> List[TestCase]:
        """
        测试用例去重
        
        Args:
            test_cases: 测试用例列表
        
        Returns:
            去重后的测试用例列表
        """
        seen = set()
        unique_cases = []
        
        for case in test_cases:
            # 使用标题和模块作为唯一标识
            key = (case.title, case.module, case.test_method)
            
            if key not in seen:
                seen.add(key)
                unique_cases.append(case)
        
        return unique_cases
    
    def _infer_priority_from_field(self, field: InputField) -> Priority:
        """
        根据字段推断优先级
        
        Args:
            field: 输入字段
        
        Returns:
            优先级
        """
        if field.required:
            return Priority.P1
        return Priority.P2


class UITestGeneratorAgent(TestGeneratorAgent):
    """
    UI测试用例生成Agent
    
    专门生成UI测试用例
    """
    
    def __init__(self):
        super().__init__()
        self.name = "ui_test_generator"
        self.description = "生成UI测试用例"
    
    def execute(self, input_data: Any, **kwargs) -> AgentResult:
        """执行UI测试用例生成"""
        kwargs["test_methods"] = [
            TestMethod.EQUIVALENCE_CLASS,
            TestMethod.BOUNDARY_VALUE,
            TestMethod.SCENARIO
        ]
        
        result = super().execute(input_data, **kwargs)
        
        # 添加UI特定的测试用例
        if result.is_success():
            ui_specific_cases = self._generate_ui_specific_cases(input_data)
            result.data["test_cases"].extend(ui_specific_cases)
            result.metrics["ui_specific_count"] = len(ui_specific_cases)
        
        return result
    
    def _generate_ui_specific_cases(self, input_data: Any) -> List[TestCase]:
        """生成UI特定的测试用例"""
        test_cases = []
        requirement = self._get_requirement(input_data)
        
        if not requirement:
            return test_cases
        
        for fp in requirement.function_points:
            # 布局测试
            test_cases.append(TestCase(
                title=f"{fp.name}-UI布局测试",
                module=fp.name,
                test_method=TestMethod.SCENARIO,
                preconditions=["浏览器正常启动"],
                steps=[
                    TestStep(step_number=1, action="进入页面", expected_result="页面正常加载"),
                    TestStep(step_number=2, action="检查页面布局", expected_result="布局整齐、无错位"),
                    TestStep(step_number=3, action="检查响应式布局", expected_result="不同分辨率下正常显示")
                ],
                test_data={"ui_test": True},
                expected_result="UI显示正常",
                priority=Priority.P2,
                tags=["UI测试", "布局"]
            ))
        
        return test_cases
    
    def _get_requirement(self, input_data: Any) -> Optional[Requirement]:
        """提取Requirement"""
        if isinstance(input_data, Requirement):
            return input_data
        if isinstance(input_data, dict):
            return input_data.get("requirement")
        return None


class APITestGeneratorAgent(TestGeneratorAgent):
    """
    API测试用例生成Agent
    
    专门生成API测试用例
    """
    
    def __init__(self):
        super().__init__()
        self.name = "api_test_generator"
        self.description = "生成API测试用例"
    
    def execute(self, input_data: Any, **kwargs) -> AgentResult:
        """执行API测试用例生成"""
        result = super().execute(input_data, **kwargs)
        
        # 添加API特定的测试用例
        if result.is_success():
            api_specific_cases = self._generate_api_specific_cases(input_data)
            result.data["test_cases"].extend(api_specific_cases)
            result.metrics["api_specific_count"] = len(api_specific_cases)
        
        return result
    
    def _generate_api_specific_cases(self, input_data: Any) -> List[TestCase]:
        """生成API特定的测试用例"""
        test_cases = []
        requirement = self._get_requirement(input_data)
        
        if not requirement:
            return test_cases
        
        for fp in requirement.function_points:
            # 请求参数测试
            test_cases.append(TestCase(
                title=f"{fp.name}-API参数验证",
                module=fp.name,
                test_method=TestMethod.EQUIVALENCE_CLASS,
                preconditions=["API服务运行正常"],
                steps=[
                    TestStep(step_number=1, action=f"发送API请求到{fp.name}", expected_result="请求成功"),
                    TestStep(step_number=2, action="测试必填参数缺失", expected_result="返回400错误"),
                    TestStep(step_number=3, action="测试参数类型错误", expected_result="返回422错误")
                ],
                test_data={"api_test": True},
                expected_result="参数验证正确",
                priority=Priority.P1,
                tags=["API测试", "参数验证"]
            ))
            
            # 认证测试
            test_cases.append(TestCase(
                title=f"{fp.name}-API认证测试",
                module=fp.name,
                test_method=TestMethod.ERROR_GUESSING,
                preconditions=["API服务运行正常"],
                steps=[
                    TestStep(step_number=1, action="不带Token访问", expected_result="返回401未授权"),
                    TestStep(step_number=2, action="Token过期访问", expected_result="返回401并提示Token过期"),
                    TestStep(step_number=3, action="使用无效Token访问", expected_result="返回401")
                ],
                test_data={"auth_test": True},
                expected_result="认证检查正确",
                priority=Priority.P1,
                tags=["API测试", "认证"]
            ))
        
        return test_cases
    
    def _get_requirement(self, input_data: Any) -> Optional[Requirement]:
        """提取Requirement"""
        if isinstance(input_data, Requirement):
            return input_data
        if isinstance(input_data, dict):
            return input_data.get("requirement")
        return None

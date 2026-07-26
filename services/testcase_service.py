"""
测试用例服务
提供测试用例生成的业务逻辑
"""
from typing import Any, Dict, List, Optional, Set
from datetime import datetime

from agents.testcase.test_generator_agent import (
    TestGeneratorAgent,
    UITestGeneratorAgent,
    APITestGeneratorAgent
)
from core.models.requirement import Requirement
from core.models.testcase import TestCase, TestMethod, Priority
from integrations.llm import get_embedding_client
from utils.logger import get_logger

logger = get_logger(__name__)


class TestCaseService:
    """
    测试用例服务
    
    封装测试用例生成的业务逻辑
    """
    
    def __init__(self):
        self._generator = TestGeneratorAgent()
        self._ui_generator = UITestGeneratorAgent()
        self._api_generator = APITestGeneratorAgent()
        self._embedding_client = get_embedding_client()
    
    def generate_test_cases(
        self,
        requirement: Requirement,
        test_methods: Optional[List[TestMethod]] = None,
        priority_filter: Optional[Set[Priority]] = None
    ) -> Dict[str, Any]:
        """
        生成测试用例
        
        Args:
            requirement: 需求对象
            test_methods: 测试方法列表
            priority_filter: 优先级过滤器
        
        Returns:
            生成结果
        """
        kwargs = {}
        if test_methods:
            kwargs["test_methods"] = test_methods
        if priority_filter:
            kwargs["priority_filter"] = priority_filter
        
        result = self._generator.run(requirement, **kwargs)
        
        if result.is_success():
            test_cases = result.data.get("test_cases", [])
            
            # 生成向量
            for case in test_cases:
                case.vector_content = self._generate_vector(case)
            
            return {
                "success": True,
                "test_cases": test_cases,
                "test_methods_used": result.data.get("test_methods_used", []),
                "metrics": result.metrics
            }
        else:
            return {
                "success": False,
                "error": result.error,
                "metrics": result.metrics
            }
    
    def generate_ui_test_cases(
        self,
        requirement: Requirement
    ) -> Dict[str, Any]:
        """
        生成UI测试用例
        
        Args:
            requirement: 需求对象
        
        Returns:
            生成结果
        """
        result = self._ui_generator.run(requirement)
        
        if result.is_success():
            test_cases = result.data.get("test_cases", [])
            
            # 生成向量
            for case in test_cases:
                case.vector_content = self._generate_vector(case)
            
            return {
                "success": True,
                "test_cases": test_cases,
                "metrics": result.metrics
            }
        else:
            return {
                "success": False,
                "error": result.error,
                "metrics": result.metrics
            }
    
    def generate_api_test_cases(
        self,
        requirement: Requirement
    ) -> Dict[str, Any]:
        """
        生成API测试用例
        
        Args:
            requirement: 需求对象
        
        Returns:
            生成结果
        """
        result = self._api_generator.run(requirement)
        
        if result.is_success():
            test_cases = result.data.get("test_cases", [])
            
            # 生成向量
            for case in test_cases:
                case.vector_content = self._generate_vector(case)
            
            return {
                "success": True,
                "test_cases": test_cases,
                "metrics": result.metrics
            }
        else:
            return {
                "success": False,
                "error": result.error,
                "metrics": result.metrics
            }
    
    def generate_combined_test_cases(
        self,
        requirement: Requirement
    ) -> Dict[str, Any]:
        """
        生成组合测试用例（UI + API）
        
        Args:
            requirement: 需求对象
        
        Returns:
            生成结果
        """
        # 并行生成UI和API测试用例
        ui_result = self.generate_ui_test_cases(requirement)
        api_result = self.generate_api_test_cases(requirement)
        
        all_cases = []
        all_cases.extend(ui_result.get("test_cases", []))
        all_cases.extend(api_result.get("test_cases", []))
        
        # 合并指标
        combined_metrics = {
            "total_cases": len(all_cases),
            "ui_cases": ui_result.get("metrics", {}).get("total_cases", 0),
            "api_cases": api_result.get("metrics", {}).get("total_cases", 0)
        }
        
        return {
            "success": True,
            "test_cases": all_cases,
            "ui_metrics": ui_result.get("metrics", {}),
            "api_metrics": api_result.get("metrics", {}),
            "combined_metrics": combined_metrics
        }
    
    def _generate_vector(self, test_case: TestCase) -> List[float]:
        """
        生成测试用例向量
        
        Args:
            test_case: 测试用例
        
        Returns:
            向量
        """
        try:
            text_parts = [
                test_case.title or "",
                test_case.module or "",
                test_case.description or "",
                test_case.expected_result or ""
            ]
            
            # 添加步骤描述
            for step in test_case.steps:
                text_parts.append(step.action or "")
                text_parts.append(step.expected_result or "")
            
            combined_text = " ".join(filter(None, text_parts))
            
            if combined_text:
                return self._embedding_client.embed_text(combined_text)
            else:
                return []
        
        except Exception as e:
            logger.warning(f"生成测试用例向量失败: {str(e)}")
            return []
    
    def export_test_cases(
        self,
        test_cases: List[TestCase],
        format: str = "dict"
    ) -> Any:
        """
        导出测试用例
        
        Args:
            test_cases: 测试用例列表
            format: 导出格式（dict/json/pytest）
        
        Returns:
            导出结果
        """
        if format == "dict":
            return [case.model_dump() for case in test_cases]
        elif format == "json":
            import json
            return json.dumps(
                [case.model_dump(mode="json") for case in test_cases],
                ensure_ascii=False,
                indent=2
            )
        elif format == "pytest":
            return self._export_as_pytest(test_cases)
        else:
            raise ValueError(f"不支持的导出格式: {format}")
    
    def _export_as_pytest(self, test_cases: List[TestCase]) -> str:
        """
        导出为pytest格式
        
        Args:
            test_cases: 测试用例列表
        
        Returns:
            pytest代码
        """
        lines = [
            '"""',
            "自动生成的测试用例",
            f"生成时间: {datetime.now().isoformat()}",
            f"用例数量: {len(test_cases)}",
            '"""',
            "",
            "import pytest",
            "",
            ""
        ]
        
        # 按模块分组
        modules = {}
        for case in test_cases:
            module = case.module or "default"
            if module not in modules:
                modules[module] = []
            modules[module].append(case)
        
        for module, cases in modules.items():
            lines.append(f'class Test{module.replace(" ", "").title()}:')
            lines.append(f'    """{module}模块测试用例"""')
            lines.append("")
            
            for case in cases:
                # 生成测试函数名
                func_name = case.title.lower().replace(" ", "_").replace("-", "_")
                func_name = f"test_{func_name}"
                
                lines.append(f'    def {func_name}(self):')
                lines.append(f'        """{case.title}"""')
                lines.append("")
                
                # 添加优先级标记
                if case.priority:
                    lines.append(f'        # 优先级: {case.priority.value}')
                
                # 添加步骤
                lines.append("        # 测试步骤:")
                for step in case.steps:
                    lines.append(f"        # {step.step_number}. {step.action}")
                    lines.append(f"        #    预期: {step.expected_result}")
                
                lines.append("")
                lines.append("        pass")
                lines.append("")
        
        return "\n".join(lines)
    
    def calculate_coverage(
        self,
        test_cases: List[TestCase],
        requirement: Requirement
    ) -> Dict[str, Any]:
        """
        计算测试覆盖率
        
        Args:
            test_cases: 测试用例列表
            requirement: 需求对象
        
        Returns:
            覆盖率报告
        """
        # 功能点覆盖
        covered_functions = set()
        for case in test_cases:
            if case.module:
                covered_functions.add(case.module)
        
        function_coverage = len(covered_functions) / max(len(requirement.function_points), 1)
        
        # 测试方法覆盖
        methods_used = set(case.test_method for case in test_cases)
        all_methods = set(TestMethod)
        method_coverage = len(methods_used) / len(all_methods)
        
        # 优先级分布
        priority_distribution = {}
        for case in test_cases:
            p = case.priority.value if case.priority else "unknown"
            priority_distribution[p] = priority_distribution.get(p, 0) + 1
        
        return {
            "total_cases": len(test_cases),
            "function_coverage": round(function_coverage * 100, 2),
            "method_coverage": round(method_coverage * 100, 2),
            "methods_used": [m.value for m in methods_used],
            "priority_distribution": priority_distribution
        }
    
    def _convert_to_domain(self, model) -> TestCase:
        """
        将数据库模型转换为领域模型
        
        Args:
            model: 数据库模型
        
        Returns:
            TestCase领域模型
        """
        from core.models.testcase import TestStep, TestData
        from core.models.base import Priority, TestCaseStatus, TestMethod
        
        # 解析步骤
        steps = []
        if hasattr(model, 'steps') and model.steps:
            for step_data in model.steps:
                if isinstance(step_data, dict):
                    steps.append(TestStep(**step_data))
                else:
                    steps.append(step_data)
        
        # 解析测试数据
        test_data = None
        if hasattr(model, 'test_data') and model.test_data:
            if isinstance(model.test_data, dict):
                test_data = TestData(data=model.test_data)
            else:
                test_data = model.test_data
        
        # 创建TestCase对象
        return TestCase(
            test_id=model.test_id,
            title=model.title or '',
            description=model.description or '',
            module=model.module,
            requirement_id=model.requirement_id,
            project_id=model.project_id,
            test_method=TestMethod(model.test_method) if model.test_method else TestMethod.EQUIVALENCE_CLASS,
            priority=Priority(model.priority) if model.priority else Priority.P2,
            status=TestCaseStatus(model.status) if model.status else TestCaseStatus.GENERATED,
            preconditions=model.preconditions or [],
            steps=steps,
            expected_result=model.expected_result,
            test_data=test_data,
            exception_scenario=getattr(model, 'exception_scenario', None),
            tags=getattr(model, 'tags', []) or [],
            needs_update=getattr(model, 'needs_update', False),
            update_reason=getattr(model, 'update_reason', None)
        )


# 全局服务实例
_testcase_service: Optional[TestCaseService] = None


def get_testcase_service() -> TestCaseService:
    """
    获取全局测试用例服务实例
    
    Returns:
        TestCaseService实例
    """
    global _testcase_service
    if _testcase_service is None:
        _testcase_service = TestCaseService()
    return _testcase_service
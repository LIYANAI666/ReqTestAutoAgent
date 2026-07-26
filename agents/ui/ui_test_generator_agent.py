"""
UI测试用例生成Agent
从需求描述生成UI测试用例和Playwright测试代码
"""
from typing import List, Dict, Any, Optional
from datetime import datetime

from agents.base.base_agent import BaseAgent
from core.models.requirement import Requirement
from core.models.ui_test import (
    UITestCase,
    UITestSuite,
    UITestStep,
    UIAction,
    UIActionType,
    BrowserType,
    PlaywrightCodeConfig,
)
from utils.ui_parser.element_parser import UIElementParser
from utils.ui_parser.playwright_generator import generate_playwright_code


class UITestGeneratorAgent(BaseAgent):
    """UI测试用例生成Agent"""
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        初始化UI测试用例生成Agent
        
        Args:
            config: Agent配置
        """
        super().__init__(
            name="UITestGeneratorAgent",
            description="从需求描述生成UI测试用例和Playwright测试代码",
            config=config
        )
        self.element_parser = UIElementParser()
        self.default_config = PlaywrightCodeConfig(
            use_page_object=True,
            use_fixtures=True,
            screenshot_on_failure=True,
            headless=True,
        )
    
    def generate_ui_test_cases(
        self,
        requirement: Requirement,
        ui_description: Optional[str] = None,
        test_data: Optional[Dict[str, Any]] = None
    ) -> List[UITestCase]:
        """
        从需求生成UI测试用例
        
        Args:
            requirement: 需求对象
            ui_description: UI描述（可选，如果需求中没有包含）
            test_data: 测试数据
        
        Returns:
            UI测试用例列表
        """
        # 解析UI描述
        ui_info = self._parse_ui_description(ui_description or requirement.content)
        
        # 生成测试用例
        test_cases = []
        
        # 1. 正常流程测试用例
        normal_case = self._generate_normal_flow_case(requirement, ui_info, test_data)
        test_cases.append(normal_case)
        
        # 2. 边界值测试用例
        boundary_cases = self._generate_boundary_cases(requirement, ui_info, test_data)
        test_cases.extend(boundary_cases)
        
        # 3. 异常场景测试用例
        exception_cases = self._generate_exception_cases(requirement, ui_info, test_data)
        test_cases.extend(exception_cases)
        
        return test_cases
    
    def _parse_ui_description(self, description: str) -> Dict[str, Any]:
        """解析UI描述"""
        return self.element_parser.parse_page_description(description)
    
    def _generate_normal_flow_case(
        self,
        requirement: Requirement,
        ui_info: Dict[str, Any],
        test_data: Optional[Dict[str, Any]]
    ) -> UITestCase:
        """生成正常流程测试用例"""
        steps = []
        step_num = 1
        
        # 模拟用户正常操作流程
        interactions = ui_info.get("interactions", [])
        
        for interaction in interactions[:5]:  # 最多5步
            action_type = self._map_interaction_to_action(interaction.get("type", ""))
            
            step = UITestStep(
                step_number=step_num,
                action=UIAction(
                    action_type=action_type,
                    description=f"执行{interaction.get('name', '操作')}",
                    value=test_data.get(interaction.get("name", "")) if test_data else None
                ),
                expected_result="操作成功"
            )
            steps.append(step)
            step_num += 1
        
        # 如果没有交互步骤，生成默认步骤
        if not steps:
            steps = [
                UITestStep(
                    step_number=1,
                    action=UIAction(
                        action_type=UIActionType.CLICK,
                        description="点击页面主按钮"
                    ),
                    expected_result="页面响应正常"
                ),
                UITestStep(
                    step_number=2,
                    action=UIAction(
                        action_type=UIActionType.WAIT,
                        description="等待页面加载",
                        timeout=2
                    ),
                    expected_result="页面加载完成"
                ),
            ]
        
        return UITestCase(
            test_id=f"UI-{requirement.req_id}-001",
            title=f"{requirement.title} - 正常流程",
            description=f"验证{requirement.title}的正常使用流程",
            page=requirement.module or "unknown",
            preconditions=["页面已加载", "用户已登录"],
            steps=steps,
            expected_results=["所有操作正常执行", "页面响应符合预期"],
            test_data=test_data or {},
            priority="P0",
            tags=["UI", "正常流程", "冒烟测试"]
        )
    
    def _generate_boundary_cases(
        self,
        requirement: Requirement,
        ui_info: Dict[str, Any],
        test_data: Optional[Dict[str, Any]]
    ) -> List[UITestCase]:
        """生成边界值测试用例"""
        cases = []
        
        # 边界值测试用例1：最大/最小输入
        cases.append(UITestCase(
            test_id=f"UI-{requirement.req_id}-002",
            title=f"{requirement.title} - 边界值测试",
            description="验证输入边界值时的行为",
            page=requirement.module or "unknown",
            preconditions=["页面已加载"],
            steps=[
                UITestStep(
                    step_number=1,
                    action=UIAction(
                        action_type=UIActionType.TYPE,
                        description="输入最大长度文本",
                        value="A" * 255
                    ),
                    expected_result="输入被截断或提示过长"
                ),
                UITestStep(
                    step_number=2,
                    action=UIAction(
                        action_type=UIActionType.CLICK,
                        description="提交表单"
                    ),
                    expected_result="显示验证错误或提交成功"
                ),
            ],
            expected_results=["系统正确处理边界值"],
            priority="P1",
            tags=["UI", "边界值"]
        ))
        
        # 边界值测试用例2：空输入
        cases.append(UITestCase(
            test_id=f"UI-{requirement.req_id}-003",
            title=f"{requirement.title} - 空输入测试",
            description="验证必填项为空时的行为",
            page=requirement.module or "unknown",
            preconditions=["页面已加载"],
            steps=[
                UITestStep(
                    step_number=1,
                    action=UIAction(
                        action_type=UIActionType.CLICK,
                        description="点击提交按钮"
                    ),
                    expected_result="显示必填项提示"
                ),
            ],
            expected_results=["系统正确提示必填项"],
            priority="P1",
            tags=["UI", "边界值", "异常"]
        ))
        
        return cases
    
    def _generate_exception_cases(
        self,
        requirement: Requirement,
        ui_info: Dict[str, Any],
        test_data: Optional[Dict[str, Any]]
    ) -> List[UITestCase]:
        """生成异常场景测试用例"""
        cases = []
        
        # 异常场景1：并发操作
        cases.append(UITestCase(
            test_id=f"UI-{requirement.req_id}-004",
            title=f"{requirement.title} - 并发操作测试",
            description="验证快速连续点击时的行为",
            page=requirement.module or "unknown",
            preconditions=["页面已加载"],
            steps=[
                UITestStep(
                    step_number=1,
                    action=UIAction(
                        action_type=UIActionType.CLICK,
                        description="快速连续点击按钮2次"
                    ),
                    expected_result="只触发一次操作"
                ),
            ],
            expected_results=["系统防止重复提交"],
            priority="P2",
            tags=["UI", "异常", "并发"]
        ))
        
        # 异常场景2：网络延迟
        cases.append(UITestCase(
            test_id=f"UI-{requirement.req_id}-005",
            title=f"{requirement.title} - 网络异常测试",
            description="验证网络异常时的行为",
            page=requirement.module or "unknown",
            preconditions=["页面已加载"],
            steps=[
                UITestStep(
                    step_number=1,
                    action=UIAction(
                        action_type=UIActionType.CLICK,
                        description="提交表单"
                    ),
                    expected_result="显示加载状态"
                ),
                UITestStep(
                    step_number=2,
                    action=UIAction(
                        action_type=UIActionType.WAIT,
                        description="等待超时",
                        timeout=30
                    ),
                    expected_result="显示超时提示"
                ),
            ],
            expected_results=["系统正确处理网络异常"],
            priority="P2",
            tags=["UI", "异常", "网络"]
        ))
        
        return cases
    
    def _map_interaction_to_action(self, interaction_type: str) -> UIActionType:
        """将交互类型映射到动作类型"""
        mapping = {
            "button": UIActionType.CLICK,
            "input": UIActionType.TYPE,
            "select": UIActionType.SELECT,
            "link": UIActionType.CLICK,
            "checkbox": UIActionType.CHECK,
            "radio": UIActionType.CLICK,
        }
        return mapping.get(interaction_type.lower(), UIActionType.CLICK)
    
    def generate_test_suite(
        self,
        requirement: Requirement,
        test_cases: List[UITestCase],
        browsers: Optional[List[BrowserType]] = None,
        base_url: str = "http://localhost:3000"
    ) -> UITestSuite:
        """
        生成UI测试套件
        
        Args:
            requirement: 需求对象
            test_cases: 测试用例列表
            browsers: 浏览器列表
            base_url: 基础URL
        
        Returns:
            UI测试套件
        """
        return UITestSuite(
            suite_id=f"UITEST-{requirement.req_id}",
            name=f"{requirement.title} UI测试套件",
            description=f"针对{requirement.title}的完整UI测试套件",
            project_id=requirement.project_id or "default",
            test_cases=test_cases,
            browsers=browsers or [BrowserType.CHROME],
            base_url=base_url
        )
    
    def generate_playwright_code(
        self,
        test_suite: UITestSuite,
        config: Optional[PlaywrightCodeConfig] = None
    ) -> Dict[str, str]:
        """
        生成Playwright测试代码
        
        Args:
            test_suite: UI测试套件
            config: Playwright配置
        
        Returns:
            代码文件字典
        """
        return generate_playwright_code(
            test_suite=test_suite,
            config=config or self.default_config
        )
    
    def execute(
        self,
        requirement: Requirement,
        ui_description: Optional[str] = None,
        test_data: Optional[Dict[str, Any]] = None,
        browsers: Optional[List[BrowserType]] = None,
        base_url: str = "http://localhost:3000",
        generate_code: bool = True
    ) -> Dict[str, Any]:
        """
        执行UI测试用例生成
        
        Args:
            requirement: 需求对象
            ui_description: UI描述
            test_data: 测试数据
            browsers: 浏览器列表
            base_url: 基础URL
            generate_code: 是否生成Playwright代码
        
        Returns:
            生成结果 {
                'test_cases': List[UITestCase],
                'test_suite': UITestSuite,
                'playwright_code': Dict[str, str],
                'metrics': Dict[str, Any]
            }
        """
        # 1. 生成测试用例
        test_cases = self.generate_ui_test_cases(
            requirement=requirement,
            ui_description=ui_description,
            test_data=test_data
        )
        
        # 2. 生成测试套件
        test_suite = self.generate_test_suite(
            requirement=requirement,
            test_cases=test_cases,
            browsers=browsers,
            base_url=base_url
        )
        
        # 3. 生成Playwright代码
        playwright_code = {}
        if generate_code:
            playwright_code = self.generate_playwright_code(test_suite)
        
        # 4. 生成指标
        metrics = self._calculate_metrics(test_cases, test_suite)
        
        return {
            "test_cases": test_cases,
            "test_suite": test_suite,
            "playwright_code": playwright_code,
            "metrics": metrics
        }
    
    def _calculate_metrics(
        self,
        test_cases: List[UITestCase],
        test_suite: UITestSuite
    ) -> Dict[str, Any]:
        """计算测试指标"""
        total_steps = sum(len(tc.steps) for tc in test_cases)
        priority_dist = {}
        for tc in test_cases:
            priority_dist[tc.priority] = priority_dist.get(tc.priority, 0) + 1
        
        return {
            "total_cases": len(test_cases),
            "total_steps": total_steps,
            "browsers": [b.value for b in test_suite.browsers],
            "priority_distribution": priority_dist,
            "avg_steps_per_case": round(total_steps / len(test_cases), 1) if test_cases else 0,
        }

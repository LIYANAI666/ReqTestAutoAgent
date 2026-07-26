"""
综合测试用例生成Agent模块
包含集成测试、系统测试、回归测试、性能测试、安全测试、冒烟测试、兼容性测试、可用性测试、探索性测试的生成能力
"""
from typing import List, Dict, Any, Optional
from datetime import datetime

from agents.base import BaseAgent, AgentResult
from core.models.requirement import Requirement
from core.models.testcase import TestCase, TestStep, TestMethod, Priority
from core.models.base import TestCaseType


# ==================== 集成测试用例生成Agent ====================

class IntegrationTestGeneratorAgent(BaseAgent):
    """集成测试用例生成Agent"""
    
    def __init__(self):
        super().__init__(
            name="integration_test_generator",
            description="生成集成测试用例，验证模块间交互"
        )
    
    def validate_input(self, input_data: Any) -> bool:
        """验证输入数据"""
        if isinstance(input_data, Requirement):
            return True
        if isinstance(input_data, dict) and "requirement" in input_data:
            return True
        return False
    
    def execute(self, input_data: Any, **kwargs) -> AgentResult:
        """执行集成测试用例生成"""
        if isinstance(input_data, Requirement):
            requirement = input_data
        elif isinstance(input_data, dict):
            requirement = input_data.get("requirement")
        else:
            return AgentResult.failure("无效输入")
        
        test_cases = []
        
        # 分析模块依赖关系
        dependencies = self._analyze_module_dependencies(requirement)
        
        # 生成集成测试用例
        for idx, dep in enumerate(dependencies):
            test_cases.append(TestCase(
                test_id=f"IT-{requirement.req_id}-{idx+1:03d}",
                title=f"{requirement.title}-{dep['name']}集成测试",
                description=f"验证{dep['source']}与{dep['target']}之间的集成",
                test_type=TestCaseType.INTEGRATION,
                test_method=TestMethod.SCENARIO,
                priority=Priority.P1,
                preconditions=[f"{dep['source']}服务正常运行", f"{dep['target']}服务正常运行"],
                steps=self._generate_integration_steps(dep),
                expected_result=f"{dep['source']}与{dep['target']}集成正常",
                tags=["集成测试", dep['source'], dep['target']]
            ))
        
        return AgentResult.success({
            "test_cases": test_cases,
            "requirement_id": requirement.req_id
        }, {
            "total_cases": len(test_cases)
        })
    
    def _analyze_module_dependencies(self, requirement: Requirement) -> List[Dict]:
        """分析模块依赖关系"""
        dependencies = []
        
        # 从功能点提取依赖
        for fp in requirement.function_points:
            # 假设功能点之间存在依赖
            for i, input_field in enumerate(fp.input_fields):
                if i > 0:
                    dependencies.append({
                        "name": f"{fp.name}-数据流转",
                        "source": fp.name,
                        "target": input_field.name,
                        "description": f"{fp.name}的输出作为{input_field.name}的输入"
                    })
        
        # 添加数据库和缓存依赖
        dependencies.extend([{
            "name": "数据库集成",
            "source": requirement.title,
            "target": "数据库",
            "description": "验证数据持久化"
        }, {
            "name": "缓存集成",
            "source": requirement.title,
            "target": "缓存",
            "description": "验证缓存读写"
        }])
        
        return dependencies
    
    def _generate_integration_steps(self, dependency: Dict) -> List[TestStep]:
        """生成集成测试步骤"""
        return [
            TestStep(step_number=1, action=f"准备{dependency['source']}测试数据", expected_result="数据准备完成"),
            TestStep(step_number=2, action=f"调用{dependency['source']}接口", expected_result="接口调用成功"),
            TestStep(step_number=3, action=f"验证{dependency['target']}数据更新", expected_result="数据同步正确"),
            TestStep(step_number=4, action=f"验证返回结果正确性", expected_result="结果符合预期")
        ]


# ==================== 系统测试用例生成Agent ====================

class SystemTestGeneratorAgent(BaseAgent):
    """系统测试用例生成Agent"""
    
    def __init__(self):
        super().__init__(
            name="system_test_generator",
            description="生成系统测试用例，验证完整业务流程"
        )
    
    def validate_input(self, input_data: Any) -> bool:
        """验证输入数据"""
        if isinstance(input_data, Requirement):
            return True
        if isinstance(input_data, dict) and "requirement" in input_data:
            return True
        return False
    
    def execute(self, input_data: Any, **kwargs) -> AgentResult:
        """执行系统测试用例生成"""
        if isinstance(input_data, Requirement):
            requirement = input_data
        elif isinstance(input_data, dict):
            requirement = input_data.get("requirement")
        else:
            return AgentResult.failure("无效输入")
        
        test_cases = []
        
        # 生成端到端场景测试
        scenarios = self._generate_end_to_end_scenarios(requirement)
        
        for idx, scenario in enumerate(scenarios):
            test_cases.append(TestCase(
                test_id=f"ST-{requirement.req_id}-{idx+1:03d}",
                title=f"{requirement.title}-{scenario['name']}",
                description=scenario['description'],
                test_type=TestCaseType.SYSTEM,
                test_method=TestMethod.SCENARIO,
                priority=Priority.P0,
                preconditions=["系统已启动", "测试数据已准备"],
                steps=[TestStep(step_number=i+1, action=step, expected_result="成功") 
                       for i, step in enumerate(scenario['steps'])],
                expected_result=scenario['expected'],
                tags=["系统测试", "端到端", scenario['name']]
            ))
        
        return AgentResult.success({
            "test_cases": test_cases,
            "requirement_id": requirement.req_id
        }, {
            "total_cases": len(test_cases)
        })
    
    def _generate_end_to_end_scenarios(self, requirement: Requirement) -> List[Dict]:
        """生成端到端场景"""
        scenarios = []
        
        # 主流程场景
        main_flow = {
            "name": "主流程测试",
            "description": "验证核心业务流程",
            "steps": [],
            "expected": "主流程执行成功"
        }
        
        # 构建流程步骤
        for fp in requirement.function_points:
            main_flow["steps"].append(f"进入{fp.name}模块")
            main_flow["steps"].append(f"执行{fp.name}操作")
        
        scenarios.append(main_flow)
        
        # 异常流程场景
        scenarios.append({
            "name": "异常流程测试",
            "description": "验证异常场景处理",
            "steps": [
                f"进入{requirement.title}模块",
                "触发异常条件",
                "验证错误处理"
            ],
            "expected": "异常处理正确"
        })
        
        # 数据一致性场景
        scenarios.append({
            "name": "数据一致性测试",
            "description": "验证跨模块数据一致性",
            "steps": [
                "执行业务操作",
                "验证数据库数据",
                "验证缓存数据",
                "验证日志记录"
            ],
            "expected": "所有数据一致"
        })
        
        return scenarios


# ==================== 回归测试用例生成Agent ====================

class RegressionTestGeneratorAgent(BaseAgent):
    """回归测试用例生成Agent"""
    
    def __init__(self):
        super().__init__(
            name="regression_test_generator",
            description="生成回归测试用例，确保修改不影响现有功能"
        )
    
    def validate_input(self, input_data: Any) -> bool:
        """验证输入数据"""
        if isinstance(input_data, Requirement):
            return True
        if isinstance(input_data, dict) and "requirement" in input_data:
            return True
        return False
    
    def execute(self, input_data: Any, **kwargs) -> AgentResult:
        """执行回归测试用例生成"""
        if isinstance(input_data, dict) and "changed_requirements" in input_data:
            changed_reqs = input_data["changed_requirements"]
        elif isinstance(input_data, Requirement):
            changed_reqs = [input_data]
        else:
            return AgentResult.failure("无效输入")
        
        test_cases = []
        
        for req in changed_reqs:
            # 识别受影响的模块
            affected_modules = self._identify_affected_modules(req)
            
            for module in affected_modules:
                # 生成回归测试用例
                test_cases.append(TestCase(
                    test_id=f"RT-{req.req_id}-{module['name'][:3].upper()}",
                    title=f"{req.title}-{module['name']}回归测试",
                    description=f"验证{req.title}变更不影响{module['name']}",
                    test_type=TestCaseType.REGRESSION,
                    test_method=TestMethod.SCENARIO,
                    priority=Priority.P1,
                    preconditions=["系统已启动"],
                    steps=self._generate_regression_steps(module),
                    expected_result=f"{module['name']}功能正常",
                    tags=["回归测试", module['name'], f"关联需求:{req.req_id}"]
                ))
        
        return AgentResult.success({
            "test_cases": test_cases,
            "affected_modules_count": len({tc.tags[1] for tc in test_cases})
        }, {
            "total_cases": len(test_cases)
        })
    
    def _identify_affected_modules(self, requirement: Requirement) -> List[Dict]:
        """识别受影响的模块"""
        modules = []
        
        # 添加当前需求的功能模块
        for fp in requirement.function_points:
            modules.append({
                "name": fp.name,
                "type": "function",
                "impact_level": "high"
            })
        
        # 添加关联模块
        modules.extend([
            {"name": "数据库", "type": "infrastructure", "impact_level": "medium"},
            {"name": "缓存", "type": "infrastructure", "impact_level": "medium"},
            {"name": "API接口", "type": "interface", "impact_level": "high"},
        ])
        
        return modules
    
    def _generate_regression_steps(self, module: Dict) -> List[TestStep]:
        """生成回归测试步骤"""
        return [
            TestStep(step_number=1, action=f"进入{module['name']}模块", expected_result="成功进入"),
            TestStep(step_number=2, action="执行基础功能验证", expected_result="功能正常"),
            TestStep(step_number=3, action="验证核心业务逻辑", expected_result="逻辑正确"),
            TestStep(step_number=4, action="验证边界条件", expected_result="边界处理正确")
        ]


# ==================== 性能测试用例生成Agent ====================

class PerformanceTestGeneratorAgent(BaseAgent):
    """性能测试用例生成Agent"""
    
    def __init__(self):
        super().__init__(
            name="performance_test_generator",
            description="生成性能测试用例，验证系统性能指标"
        )
    
    def validate_input(self, input_data: Any) -> bool:
        """验证输入数据"""
        if isinstance(input_data, Requirement):
            return True
        if isinstance(input_data, dict) and "requirement" in input_data:
            return True
        return False
    
    def execute(self, input_data: Any, **kwargs) -> AgentResult:
        """执行性能测试用例生成"""
        if isinstance(input_data, Requirement):
            requirement = input_data
        elif isinstance(input_data, dict):
            requirement = input_data.get("requirement")
        else:
            return AgentResult.failure("无效输入")
        
        test_cases = []
        
        # 生成性能测试场景
        scenarios = self._generate_performance_scenarios(requirement)
        
        for idx, scenario in enumerate(scenarios):
            test_cases.append(TestCase(
                test_id=f"PT-{requirement.req_id}-{idx+1:03d}",
                title=f"{requirement.title}-{scenario['name']}",
                description=scenario['description'],
                test_type=TestCaseType.PERFORMANCE,
                test_method=TestMethod.SCENARIO,
                priority=Priority.P2,
                preconditions=["性能测试环境就绪", "监控工具已启动"],
                steps=[TestStep(step_number=i+1, action=step, expected_result="") 
                       for i, step in enumerate(scenario['steps'])],
                expected_result=scenario['expected'],
                tags=["性能测试", scenario['name']],
                test_data={
                    "concurrency": scenario.get("concurrency", 100),
                    "duration": scenario.get("duration", "30m"),
                    "thresholds": scenario.get("thresholds", {})
                }
            ))
        
        return AgentResult.success({
            "test_cases": test_cases,
            "requirement_id": requirement.req_id
        }, {
            "total_cases": len(test_cases)
        })
    
    def _generate_performance_scenarios(self, requirement: Requirement) -> List[Dict]:
        """生成性能测试场景"""
        scenarios = []
        
        # 基准性能测试
        scenarios.append({
            "name": "基准性能测试",
            "description": "验证基础性能指标",
            "steps": [
                f"模拟100用户并发访问{requirement.title}",
                "持续30分钟",
                "记录响应时间和吞吐量"
            ],
            "expected": "响应时间<200ms，吞吐量>1000req/s",
            "concurrency": 100,
            "duration": "30m",
            "thresholds": {"response_time": "200ms", "throughput": "1000req/s"}
        })
        
        # 压力测试
        scenarios.append({
            "name": "压力测试",
            "description": "验证系统极限能力",
            "steps": [
                "逐步增加并发用户至系统瓶颈",
                "记录系统各项指标",
                "验证系统稳定性"
            ],
            "expected": "系统在高负载下稳定运行",
            "concurrency": 500,
            "duration": "15m",
            "thresholds": {"max_concurrent_users": 500}
        })
        
        # 稳定性测试
        scenarios.append({
            "name": "稳定性测试",
            "description": "验证长时间运行稳定性",
            "steps": [
                "模拟50用户持续访问24小时",
                "监控资源消耗",
                "验证无内存泄漏"
            ],
            "expected": "系统稳定运行24小时",
            "concurrency": 50,
            "duration": "24h",
            "thresholds": {"memory_leak": "0", "crash_count": "0"}
        })
        
        return scenarios


# ==================== 安全测试用例生成Agent ====================

class SecurityTestGeneratorAgent(BaseAgent):
    """安全测试用例生成Agent"""
    
    def __init__(self):
        super().__init__(
            name="security_test_generator",
            description="生成安全测试用例，验证系统安全性"
        )
    
    def validate_input(self, input_data: Any) -> bool:
        """验证输入数据"""
        if isinstance(input_data, Requirement):
            return True
        if isinstance(input_data, dict) and "requirement" in input_data:
            return True
        return False
    
    def execute(self, input_data: Any, **kwargs) -> AgentResult:
        """执行安全测试用例生成"""
        if isinstance(input_data, Requirement):
            requirement = input_data
        elif isinstance(input_data, dict):
            requirement = input_data.get("requirement")
        else:
            return AgentResult.failure("无效输入")
        
        test_cases = []
        
        # 生成安全测试场景
        scenarios = self._generate_security_scenarios(requirement)
        
        for idx, scenario in enumerate(scenarios):
            test_cases.append(TestCase(
                test_id=f"SEC-{requirement.req_id}-{idx+1:03d}",
                title=f"{requirement.title}-{scenario['name']}",
                description=scenario['description'],
                test_type=TestCaseType.SECURITY,
                test_method=TestMethod.ERROR_GUESSING,
                priority=Priority.P1,
                preconditions=["安全测试环境就绪"],
                steps=[TestStep(step_number=i+1, action=step, expected_result="") 
                       for i, step in enumerate(scenario['steps'])],
                expected_result=scenario['expected'],
                tags=["安全测试", scenario['name']],
                test_data={"payloads": scenario.get("payloads", [])}
            ))
        
        return AgentResult.success({
            "test_cases": test_cases,
            "requirement_id": requirement.req_id
        }, {
            "total_cases": len(test_cases)
        })
    
    def _generate_security_scenarios(self, requirement: Requirement) -> List[Dict]:
        """生成安全测试场景"""
        scenarios = []
        
        # SQL注入测试
        scenarios.append({
            "name": "SQL注入防护测试",
            "description": "验证系统对SQL注入攻击的防护能力",
            "steps": [
                "在输入框输入恶意SQL语句",
                "提交请求",
                "验证系统响应"
            ],
            "expected": "系统拒绝请求并提示错误，不执行恶意SQL",
            "payloads": ["' OR '1'='1", "' UNION SELECT * FROM users--"]
        })
        
        # XSS攻击测试
        scenarios.append({
            "name": "XSS攻击防护测试",
            "description": "验证系统对XSS攻击的防护能力",
            "steps": [
                "在输入框输入恶意脚本",
                "提交请求",
                "验证页面渲染"
            ],
            "expected": "脚本被过滤，页面正常显示",
            "payloads": ["<script>alert('XSS')</script>", "<img src=x onerror=alert(1)>"]
        })
        
        # 认证测试
        scenarios.append({
            "name": "认证绕过测试",
            "description": "验证系统认证机制的安全性",
            "steps": [
                "尝试绕过登录直接访问受保护页面",
                "使用伪造Token访问",
                "验证访问控制"
            ],
            "expected": "访问被拒绝，提示未授权",
            "payloads": []
        })
        
        # 敏感信息泄露测试
        scenarios.append({
            "name": "敏感信息泄露测试",
            "description": "验证敏感信息不会泄露",
            "steps": [
                "检查页面源码中的敏感信息",
                "检查API响应中的敏感信息",
                "检查错误信息中的敏感信息"
            ],
            "expected": "无敏感信息泄露",
            "payloads": []
        })
        
        return scenarios


# ==================== 兼容性测试用例生成Agent ====================

class CompatibilityTestGeneratorAgent(BaseAgent):
    """兼容性测试用例生成Agent"""
    
    def __init__(self):
        super().__init__(
            name="compatibility_test_generator",
            description="生成兼容性测试用例，验证跨平台兼容性"
        )
    
    def validate_input(self, input_data: Any) -> bool:
        """验证输入数据"""
        if isinstance(input_data, Requirement):
            return True
        if isinstance(input_data, dict) and "requirement" in input_data:
            return True
        return False
    
    def execute(self, input_data: Any, **kwargs) -> AgentResult:
        """执行兼容性测试用例生成"""
        if isinstance(input_data, Requirement):
            requirement = input_data
        elif isinstance(input_data, dict):
            requirement = input_data.get("requirement")
        else:
            return AgentResult.failure("无效输入")
        
        test_cases = []
        
        # 生成兼容性测试矩阵
        matrix = self._generate_compatibility_matrix()
        
        for browser in matrix["browsers"]:
            for device in matrix["devices"]:
                test_cases.append(TestCase(
                    test_id=f"CT-{requirement.req_id}-{browser['id']}-{device['id']}",
                    title=f"{requirement.title}-{browser['name']}-{device['name']}兼容性测试",
                    description=f"验证{requirement.title}在{browser['name']}-{device['name']}环境下的兼容性",
                    test_type=TestCaseType.COMPATIBILITY,
                    test_method=TestMethod.SCENARIO,
                    priority=Priority.P2,
                    preconditions=[f"{browser['name']}浏览器已安装", f"{device['name']}环境就绪"],
                    steps=[
                        TestStep(step_number=1, action=f"在{device['name']}上打开{browser['name']}", expected_result="浏览器启动成功"),
                        TestStep(step_number=2, action=f"访问{requirement.title}页面", expected_result="页面加载成功"),
                        TestStep(step_number=3, action="执行核心操作", expected_result="操作正常"),
                        TestStep(step_number=4, action="验证页面布局", expected_result="布局正确")
                    ],
                    expected_result=f"{browser['name']}-{device['name']}环境下功能正常",
                    tags=["兼容性测试", browser['name'], device['name']]
                ))
        
        return AgentResult.success({
            "test_cases": test_cases,
            "requirement_id": requirement.req_id
        }, {
            "total_cases": len(test_cases),
            "browser_count": len(matrix["browsers"]),
            "device_count": len(matrix["devices"])
        })
    
    def _generate_compatibility_matrix(self) -> Dict:
        """生成兼容性测试矩阵"""
        return {
            "browsers": [
                {"id": "chrome", "name": "Chrome", "version": "latest"},
                {"id": "firefox", "name": "Firefox", "version": "latest"},
                {"id": "safari", "name": "Safari", "version": "latest"},
                {"id": "edge", "name": "Edge", "version": "latest"}
            ],
            "devices": [
                {"id": "desktop", "name": "桌面端"},
                {"id": "tablet", "name": "平板"},
                {"id": "mobile", "name": "移动端"}
            ]
        }


# ==================== 冒烟测试用例生成Agent ====================

class SmokeTestGeneratorAgent(BaseAgent):
    """冒烟测试用例生成Agent"""
    
    def __init__(self):
        super().__init__(
            name="smoke_test_generator",
            description="生成冒烟测试用例，快速验证核心功能"
        )
    
    def validate_input(self, input_data: Any) -> bool:
        """验证输入数据"""
        if isinstance(input_data, Requirement):
            return True
        if isinstance(input_data, dict) and "requirement" in input_data:
            return True
        return False
    
    def execute(self, input_data: Any, **kwargs) -> AgentResult:
        """执行冒烟测试用例生成"""
        if isinstance(input_data, Requirement):
            requirement = input_data
        elif isinstance(input_data, dict):
            requirement = input_data.get("requirement")
        else:
            return AgentResult.failure("无效输入")
        
        test_cases = []
        
        # 生成冒烟测试用例（筛选核心功能）
        core_features = self._identify_core_features(requirement)
        
        for idx, feature in enumerate(core_features):
            test_cases.append(TestCase(
                test_id=f"SMK-{requirement.req_id}-{idx+1:03d}",
                title=f"{requirement.title}-{feature['name']}冒烟测试",
                description=f"快速验证{feature['name']}核心功能",
                test_type=TestCaseType.SMOKE,
                test_method=TestMethod.SCENARIO,
                priority=Priority.P0,
                preconditions=["系统已部署完成"],
                steps=[TestStep(step_number=i+1, action=step, expected_result="成功") 
                       for i, step in enumerate(feature['steps'])],
                expected_result=f"{feature['name']}功能正常",
                tags=["冒烟测试", feature['name']]
            ))
        
        return AgentResult.success({
            "test_cases": test_cases,
            "requirement_id": requirement.req_id
        }, {
            "total_cases": len(test_cases)
        })
    
    def _identify_core_features(self, requirement: Requirement) -> List[Dict]:
        """识别核心功能"""
        features = []
        
        # 核心业务功能
        for fp in requirement.function_points[:3]:  # 最多3个核心功能点
            features.append({
                "name": fp.name,
                "steps": [
                    f"进入{fp.name}模块",
                    "执行核心操作",
                    "验证结果"
                ]
            })
        
        # 如果没有功能点，添加通用检查
        if not features:
            features = [{
                "name": "系统启动",
                "steps": ["验证系统服务启动", "验证数据库连接", "验证API服务"]
            }]
        
        return features


# ==================== 可用性测试用例生成Agent ====================

class UsabilityTestGeneratorAgent(BaseAgent):
    """可用性测试用例生成Agent"""
    
    def __init__(self):
        super().__init__(
            name="usability_test_generator",
            description="生成可用性测试用例，评估用户体验"
        )
    
    def validate_input(self, input_data: Any) -> bool:
        """验证输入数据"""
        if isinstance(input_data, Requirement):
            return True
        if isinstance(input_data, dict) and "requirement" in input_data:
            return True
        return False
    
    def execute(self, input_data: Any, **kwargs) -> AgentResult:
        """执行可用性测试用例生成"""
        if isinstance(input_data, Requirement):
            requirement = input_data
        elif isinstance(input_data, dict):
            requirement = input_data.get("requirement")
        else:
            return AgentResult.failure("无效输入")
        
        test_cases = []
        
        # 生成可用性检查项
        checkpoints = self._generate_usability_checkpoints()
        
        for idx, checkpoint in enumerate(checkpoints):
            test_cases.append(TestCase(
                test_id=f"US-{requirement.req_id}-{idx+1:03d}",
                title=f"{requirement.title}-{checkpoint['name']}",
                description=checkpoint['description'],
                test_type=TestCaseType.USABILITY,
                test_method=TestMethod.SCENARIO,
                priority=Priority.P3,
                preconditions=["测试环境就绪"],
                steps=[TestStep(step_number=i+1, action=step, expected_result="") 
                       for i, step in enumerate(checkpoint['steps'])],
                expected_result=checkpoint['expected'],
                tags=["可用性测试", checkpoint['name']]
            ))
        
        return AgentResult.success({
            "test_cases": test_cases,
            "requirement_id": requirement.req_id
        }, {
            "total_cases": len(test_cases)
        })
    
    def _generate_usability_checkpoints(self) -> List[Dict]:
        """生成可用性检查项"""
        return [
            {
                "name": "页面加载速度",
                "description": "验证页面加载时间",
                "steps": ["访问页面", "记录加载时间", "检查资源加载"],
                "expected": "页面加载时间<3秒"
            },
            {
                "name": "操作流程便捷性",
                "description": "验证核心操作步骤数",
                "steps": ["执行核心任务", "记录步骤数", "评估操作复杂度"],
                "expected": "核心任务步骤≤3步"
            },
            {
                "name": "错误提示清晰度",
                "description": "验证错误提示信息",
                "steps": ["触发错误场景", "检查错误提示", "评估提示质量"],
                "expected": "错误提示清晰易懂"
            },
            {
                "name": "视觉设计",
                "description": "验证页面视觉效果",
                "steps": ["检查页面布局", "验证颜色对比度", "评估视觉层次"],
                "expected": "布局整齐、对比度达标"
            },
            {
                "name": "可访问性",
                "description": "验证无障碍访问能力",
                "steps": ["使用屏幕阅读器测试", "验证键盘导航", "检查ARIA标签"],
                "expected": "支持无障碍访问"
            }
        ]


# ==================== 探索性测试指导生成Agent ====================

class ExploratoryTestGeneratorAgent(BaseAgent):
    """探索性测试用例生成Agent"""
    
    def __init__(self):
        super().__init__(
            name="exploratory_test_generator",
            description="生成探索性测试用例，发现潜在问题"
        )
    
    def validate_input(self, input_data: Any) -> bool:
        """验证输入数据"""
        if isinstance(input_data, Requirement):
            return True
        if isinstance(input_data, dict) and "requirement" in input_data:
            return True
        return False
    
    def execute(self, input_data: Any, **kwargs) -> AgentResult:
        """执行探索性测试指导生成"""
        if isinstance(input_data, Requirement):
            requirement = input_data
        elif isinstance(input_data, dict):
            requirement = input_data.get("requirement")
        else:
            return AgentResult.failure("无效输入")
        
        # 生成探索性测试指导
        guidance = self._generate_exploratory_guidance(requirement)
        
        return AgentResult.success({
            "guidance": guidance,
            "requirement_id": requirement.req_id,
            "exploration_areas_count": len(guidance["exploration_areas"])
        }, {})
    
    def _generate_exploratory_guidance(self, requirement: Requirement) -> Dict:
        """生成探索性测试指导"""
        return {
            "title": f"{requirement.title}探索性测试指导",
            "objective": f"探索{requirement.title}的潜在问题和边界情况",
            "scope": [fp.name for fp in requirement.function_points],
            "timebox": "60分钟",
            "exploration_areas": [
                {
                    "area": "边界条件探索",
                    "description": "测试输入边界值、空值、超长值等",
                    "techniques": ["边界值分析", "等价类划分"],
                    "questions": [
                        "输入最小值会发生什么？",
                        "输入最大值会发生什么？",
                        "空输入如何处理？",
                        "特殊字符输入如何处理？"
                    ]
                },
                {
                    "area": "异常场景探索",
                    "description": "测试异常和错误场景",
                    "techniques": ["错误推测法", "压力测试"],
                    "questions": [
                        "网络中断时系统如何响应？",
                        "服务超时如何处理？",
                        "并发操作会导致数据不一致吗？",
                        "权限不足时如何提示？"
                    ]
                },
                {
                    "area": "用户体验探索",
                    "description": "从用户角度探索使用体验",
                    "techniques": ["启发式评估", "场景模拟"],
                    "questions": [
                        "操作流程是否直观？",
                        "界面布局是否合理？",
                        "错误提示是否友好？",
                        "响应速度是否可接受？"
                    ]
                },
                {
                    "area": "数据一致性探索",
                    "description": "验证数据在各模块间的一致性",
                    "techniques": ["数据追踪", "状态验证"],
                    "questions": [
                        "数据写入后能否正确读取？",
                        "缓存和数据库是否同步？",
                        "删除操作是否级联正确？",
                        "事务回滚是否正常？"
                    ]
                },
                {
                    "area": "兼容性探索",
                    "description": "测试不同环境下的表现",
                    "techniques": ["环境矩阵测试"],
                    "questions": [
                        "不同浏览器表现是否一致？",
                        "不同分辨率下显示是否正常？",
                        "不同网络环境下性能如何？"
                    ]
                }
            ],
            "report_template": {
                "issues_found": [],
                "positive_findings": [],
                "suggestions": [],
                "risk_assessment": ""
            }
        }


# ==================== 综合测试用例生成器 ====================

class ComprehensiveTestGeneratorAgent(BaseAgent):
    """综合测试用例生成Agent"""
    
    def __init__(self):
        super().__init__(
            name="comprehensive_test_generator",
            description="根据需求生成多种类型的测试用例"
        )
        self.agents = {
            TestCaseType.INTEGRATION: IntegrationTestGeneratorAgent(),
            TestCaseType.SYSTEM: SystemTestGeneratorAgent(),
            TestCaseType.REGRESSION: RegressionTestGeneratorAgent(),
            TestCaseType.PERFORMANCE: PerformanceTestGeneratorAgent(),
            TestCaseType.SECURITY: SecurityTestGeneratorAgent(),
            TestCaseType.COMPATIBILITY: CompatibilityTestGeneratorAgent(),
            TestCaseType.SMOKE: SmokeTestGeneratorAgent(),
            TestCaseType.USABILITY: UsabilityTestGeneratorAgent(),
            TestCaseType.EXPLORATORY: ExploratoryTestGeneratorAgent(),
        }
    
    def validate_input(self, input_data: Any) -> bool:
        """验证输入数据"""
        if isinstance(input_data, Requirement):
            return True
        if isinstance(input_data, dict) and "requirement" in input_data:
            return True
        return False
    
    def execute(self, input_data: Any, **kwargs) -> AgentResult:
        """执行综合测试用例生成"""
        test_types = kwargs.get("test_types", [])
        results = {}
        
        for test_type in test_types:
            # 处理字符串和枚举两种输入格式
            if isinstance(test_type, str):
                # 查找对应的枚举类型
                for enum_type in TestCaseType:
                    if enum_type.value == test_type:
                        test_type = enum_type
                        break
            agent = self.agents.get(test_type)
            if agent:
                result = agent.execute(input_data, **kwargs)
                results[test_type.value if hasattr(test_type, 'value') else test_type] = result.data
        
        return AgentResult.success(results, {
            "generated_types": len(results),
            "total_cases": sum(len(r.get("test_cases", [])) for r in results.values())
        })


# 导出所有Agent
__all__ = [
    "IntegrationTestGeneratorAgent",
    "SystemTestGeneratorAgent",
    "RegressionTestGeneratorAgent",
    "PerformanceTestGeneratorAgent",
    "SecurityTestGeneratorAgent",
    "CompatibilityTestGeneratorAgent",
    "SmokeTestGeneratorAgent",
    "UsabilityTestGeneratorAgent",
    "ExploratoryTestGeneratorAgent",
    "ComprehensiveTestGeneratorAgent",
]

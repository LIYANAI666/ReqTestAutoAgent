"""
测试综合测试用例生成Agent
验证所有测试类型是否可以正常工作
"""
from core.models.requirement import Requirement
from core.models.base import FunctionPoint, InputField, TestCaseType
from agents.testcase.comprehensive_test_generator import (
    IntegrationTestGeneratorAgent,
    SystemTestGeneratorAgent,
    RegressionTestGeneratorAgent,
    PerformanceTestGeneratorAgent,
    SecurityTestGeneratorAgent,
    CompatibilityTestGeneratorAgent,
    SmokeTestGeneratorAgent,
    UsabilityTestGeneratorAgent,
    ExploratoryTestGeneratorAgent,
    ComprehensiveTestGeneratorAgent
)

# 创建测试需求
test_requirement = Requirement(
    req_id="TEST-001",
    title="用户登录功能",
    description="实现用户登录功能，包括用户名密码登录、验证码验证等",
    function_points=[
        FunctionPoint(
            name="用户名密码登录",
            description="用户通过用户名和密码进行登录",
            input_fields=[
                InputField(
                    name="username",
                    field_type="string",
                    constraints="3-20个字符",
                    required=True,
                    description="用户名"
                ),
                InputField(
                    name="password",
                    field_type="string",
                    constraints="6-20个字符",
                    required=True,
                    description="密码"
                )
            ],
            output_fields=[],
            business_rules=["密码必须加密存储", "连续失败3次锁定账户"]
        )
    ],
    business_rules=[],
    exception_scenarios=["网络中断", "密码错误", "账户锁定"]
)

print("=" * 80)
print("测试综合测试用例生成Agent")
print("=" * 80)

# 测试各个Agent
agents_to_test = [
    ("集成测试Agent", IntegrationTestGeneratorAgent()),
    ("系统测试Agent", SystemTestGeneratorAgent()),
    ("回归测试Agent", RegressionTestGeneratorAgent()),
    ("性能测试Agent", PerformanceTestGeneratorAgent()),
    ("安全测试Agent", SecurityTestGeneratorAgent()),
    ("兼容性测试Agent", CompatibilityTestGeneratorAgent()),
    ("冒烟测试Agent", SmokeTestGeneratorAgent()),
    ("可用性测试Agent", UsabilityTestGeneratorAgent()),
    ("探索性测试Agent", ExploratoryTestGeneratorAgent())
]

for agent_name, agent in agents_to_test:
    print(f"\n测试 {agent_name}...")
    try:
        result = agent.execute(test_requirement)
        if result.is_success():
            test_cases = result.data.get("test_cases", [])
            print(f"[OK] {agent_name} 生成成功，共生成 {len(test_cases)} 个测试用例")
            
            # 显示前3个测试用例
            for i, case in enumerate(test_cases[:3], 1):
                print(f"  {i}. {case.title} (优先级: {case.priority})")
        else:
            print(f"[FAIL] {agent_name} 生成失败: {result.error}")
    except Exception as e:
        print(f"[ERROR] {agent_name} 执行异常: {str(e)}")

# 测试综合Agent
print("\n" + "=" * 80)
print("测试综合测试用例生成Agent")
print("=" * 80)

try:
    comprehensive_agent = ComprehensiveTestGeneratorAgent()
    result = comprehensive_agent.execute(
        test_requirement,
        test_types=["集成测试", "系统测试", "回归测试", "性能测试", "安全测试"]
    )
    
    if result.is_success():
        print("[OK] 综合测试用例生成成功")
        
        # 显示统计信息
        results = result.data
        print("\n生成统计:")
        for test_type, data in results.items():
            test_cases = data.get("test_cases", [])
            print(f"  {test_type}: {len(test_cases)} 个用例")
        
        total_cases = sum(len(data.get("test_cases", [])) for data in results.values())
        print(f"\n总计生成: {total_cases} 个测试用例")
    else:
        print(f"[FAIL] 综合测试用例生成失败: {result.error}")
        
except Exception as e:
    print(f"[ERROR] 综合Agent执行异常: {str(e)}")

print("\n" + "=" * 80)
print("测试完成")
print("=" * 80)

# 显示支持的测试类型
print("\n支持的测试类型:")
for test_type in TestCaseType:
    print(f"  - {test_type.value}")
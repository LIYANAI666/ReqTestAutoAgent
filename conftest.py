"""
pytest配置和fixtures
提供测试所需的公共配置和mock对象
"""
import pytest
import tempfile
import os
import sys
from unittest.mock import MagicMock, patch

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 延迟导入核心模块
@pytest.fixture
def mock_requirement():
    """创建mock需求对象"""
    from core.models.requirement import Requirement
    from core.models.base import Priority
    
    return Requirement(
        req_id="REQ-TEST001",
        title="测试需求",
        description="测试需求描述",
        content="测试需求内容",
        module="测试模块",
        version="v1.0",
        priority=Priority.P1,
        function_points=[],
        business_rules=[],
        exception_scenarios=["异常场景1"],
        input_fields=[],
        output_fields=["输出字段1"]
    )


@pytest.fixture
def mock_test_case():
    """创建mock测试用例"""
    from core.models.testcase import TestCase
    from core.models.base import Priority, TestMethod
    
    return TestCase(
        test_id="TC-TEST001",
        title="测试用例标题",
        description="测试用例描述",
        module="测试模块",
        test_method=TestMethod.EQUIVALENCE_CLASS,
        priority=Priority.P1,
        preconditions=["前置条件1"],
        steps=[],
        expected_result="预期结果",
        tags=["测试", "自动化"]
    )


@pytest.fixture
def mock_bug():
    """创建mock BUG对象"""
    from core.models.bug import Bug
    from core.models.base import BugSeverity, BugStatus
    
    return Bug(
        bug_id="BUG-TEST001",
        title="测试BUG",
        description="测试BUG描述",
        module="测试模块",
        bug_type="功能缺陷",
        severity=BugSeverity.HIGH,
        status=BugStatus.NEW,
        reproduction_steps=["步骤1", "步骤2"]
    )


@pytest.fixture
def mock_llm_client():
    """创建mock LLM客户端"""
    mock = MagicMock()
    mock.generate.return_value = '{"result": "success"}'
    mock.run_chain.return_value = '{"result": "success"}'
    return mock


@pytest.fixture
def mock_embedding_client():
    """创建mock嵌入客户端"""
    mock = MagicMock()
    mock.embed_text.return_value = [0.1] * 384
    return mock


@pytest.fixture
def mock_vector_store():
    """创建mock向量存储"""
    mock = MagicMock()
    mock.search.return_value = []
    mock.add.return_value = None
    mock.delete.return_value = None
    return mock


@pytest.fixture
def temp_file():
    """创建临时文件"""
    fd, path = tempfile.mkstemp(suffix=".txt")
    try:
        with os.fdopen(fd, 'w') as f:
            f.write("测试内容")
        yield path
    finally:
        if os.path.exists(path):
            os.remove(path)


@pytest.fixture
def sample_requirement_text():
    """示例需求文本"""
    return """用户登录功能需求

功能描述：
- 用户可以通过用户名和密码登录系统
- 用户名长度为3-20个字符
- 密码长度为6-16个字符，必须包含大小写字母和数字
- 连续输错3次密码，账号锁定5分钟

输入字段：
- 用户名（必填）
- 密码（必填）

输出：
- 登录成功：跳转到首页
- 登录失败：显示错误信息

业务规则：
1. 用户名必须唯一
2. 密码需要加密存储
3. 登录成功后生成session"""


@pytest.fixture
def sample_test_cases():
    """示例测试用例列表"""
    from core.models.testcase import TestCase, TestStep
    from core.models.base import Priority, TestMethod
    
    return [
        TestCase(
            test_id="TC-001",
            title="正常登录",
            module="登录模块",
            test_method=TestMethod.EQUIVALENCE_CLASS,
            priority=Priority.P0,
            preconditions=["系统正常运行"],
            steps=[
                TestStep(step_number=1, action="输入正确用户名", expected_result="输入成功"),
                TestStep(step_number=2, action="输入正确密码", expected_result="输入成功"),
                TestStep(step_number=3, action="点击登录按钮", expected_result="跳转到首页")
            ],
            expected_result="成功登录系统"
        ),
        TestCase(
            test_id="TC-002",
            title="密码错误登录",
            module="登录模块",
            test_method=TestMethod.EQUIVALENCE_CLASS,
            priority=Priority.P1,
            preconditions=["系统正常运行"],
            steps=[
                TestStep(step_number=1, action="输入正确用户名", expected_result="输入成功"),
                TestStep(step_number=2, action="输入错误密码", expected_result="输入成功"),
                TestStep(step_number=3, action="点击登录按钮", expected_result="显示错误信息")
            ],
            expected_result="提示密码错误"
        )
    ]
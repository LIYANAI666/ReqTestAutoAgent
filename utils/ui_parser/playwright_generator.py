"""
Playwright测试代码生成器
将UI测试用例转换为可执行的Playwright测试代码
"""
from typing import List, Dict, Any, Optional
import textwrap

from core.models.ui_test import (
    UITestCase,
    UITestSuite,
    UITestStep,
    UIAction,
    UIActionType,
    BrowserType,
    PlaywrightCodeConfig,
    ElementLocatorType,
)


class PlaywrightCodeGenerator:
    """Playwright代码生成器"""
    
    # 定位器类型到Playwright方法的映射
    LOCATOR_METHODS = {
        ElementLocatorType.ID: "get_by_id",
        ElementLocatorType.NAME: "get_by_name",
        ElementLocatorType.CSS: "locator",
        ElementLocatorType.XPATH: "locator",
        ElementLocatorType.TEXT: "get_by_text",
        ElementLocatorType.PARTIAL_TEXT: "get_by_text",
        ElementLocatorType.LINK_TEXT: "get_by_role",
    }
    
    # 动作类型到Playwright方法的映射
    ACTION_METHODS = {
        UIActionType.CLICK: "click",
        UIActionType.DOUBLE_CLICK: "dblclick",
        UIActionType.RIGHT_CLICK: "click(button='right')",
        UIActionType.HOVER: "hover",
        UIActionType.TYPE: "fill",
        UIActionType.SELECT: "select_option",
        UIActionType.CHECK: "check",
        UIActionType.UNCHECK: "uncheck",
        UIActionType.UPLOAD: "set_input_files",
        UIActionType.SCROLL: "scroll",
        UIActionType.SCREENSHOT: "screenshot",
        UIActionType.ACCEPT_ALERT: "dialog.accept",
        UIActionType.DISMISS_ALERT: "dialog.dismiss",
    }
    
    def __init__(self, config: Optional[PlaywrightCodeConfig] = None):
        """
        初始化代码生成器
        
        Args:
            config: Playwright代码配置
        """
        self.config = config or PlaywrightCodeConfig()
    
    def generate_locator_code(self, locator: Dict[ElementLocatorType, str]) -> str:
        """
        生成定位器代码
        
        Args:
            locator: 定位器字典
        
        Returns:
            定位器代码字符串
        """
        for locator_type, value in locator.items():
            if locator_type == ElementLocatorType.ID:
                return f'page.get_by_id("{value}")'
            elif locator_type == ElementLocatorType.NAME:
                return f'page.get_by_name("{value}")'
            elif locator_type == ElementLocatorType.CSS:
                return f'page.locator("{value}")'
            elif locator_type == ElementLocatorType.XPATH:
                return f'page.locator("{value}")'
            elif locator_type == ElementLocatorType.TEXT:
                return f'page.get_by_text("{value}")'
            elif locator_type == ElementLocatorType.PARTIAL_TEXT:
                return f'page.get_by_text("{value}", exact=False)'
            elif locator_type == ElementLocatorType.LINK_TEXT:
                return f'page.get_by_role("link", name="{value}")'
        
        return "page.locator('unknown')"
    
    def generate_action_code(self, action: UIAction, element_code: str) -> str:
        """
        生成动作代码
        
        Args:
            action: UI动作
            element_code: 元素代码
        
        Returns:
            动作代码字符串
        """
        action_type = action.action_type
        
        if action_type == UIActionType.TYPE:
            return f'{element_code}.fill("{action.value or ""}")'
        elif action_type == UIActionType.SELECT:
            if action.options:
                return f'{element_code}.select_option({action.options})'
            elif action.value:
                return f'{element_code}.select_option("{action.value}")'
            return f'{element_code}.select_option()'
        elif action_type == UIActionType.CLICK:
            timeout = action.timeout or 10
            return f'{element_code}.click(timeout={timeout * 1000})'
        elif action_type == UIActionType.DOUBLE_CLICK:
            return f'{element_code}.dblclick()'
        elif action_type == UIActionType.HOVER:
            return f'{element_code}.hover()'
        elif action_type == UIActionType.CHECK:
            return f'{element_code}.check()'
        elif action_type == UIActionType.UNCHECK:
            return f'{element_code}.uncheck()'
        elif action_type == UIActionType.UPLOAD:
            return f'{element_code}.set_input_files("{action.value or ""}")'
        elif action_type == UIActionType.SCREENSHOT:
            return f'{element_code}.screenshot()'
        elif action_type == UIActionType.ASSERT:
            return f'# Assertion: {action.value}'
        elif action_type == UIActionType.WAIT:
            return f'page.wait_for_timeout({action.timeout or 1000})'
        else:
            return f'# Unsupported action: {action_type}'
    
    def generate_test_step_code(self, step: UITestStep) -> str:
        """
        生成测试步骤代码
        
        Args:
            step: UI测试步骤
        
        Returns:
            步骤代码字符串
        """
        action = step.action
        element_code = "page"  # 默认使用page
        
        # 如果有定位器，生成元素代码
        if action.locator_type and action.locator_value:
            locator_dict = {action.locator_type: action.locator_value}
            element_code = self.generate_locator_code(locator_dict)
        
        # 生成动作代码
        action_code = self.generate_action_code(action, element_code)
        
        # 添加注释
        lines = [f"    # Step {step.step_number}: {action.description or action.action_type.value}"]
        lines.append(f"    {action_code}")
        
        # 如果有预期结果，添加断言
        if step.expected_result:
            lines.append(f'    # Expected: {step.expected_result}')
        
        return "\n".join(lines)
    
    def generate_test_case_code(self, test_case: UITestCase) -> str:
        """
        生成单个测试用例代码
        
        Args:
            test_case: UI测试用例
        
        Returns:
            测试用例代码字符串
        """
        lines = [
            f"def test_{self._to_snake_case(test_case.test_id)}({self._get_browser_param(test_case.browser)}):",
            f'    """{test_case.title}"""',
            "",
            "    # Go to page",
            f'    await page.goto("{test_case.page}")',
            "",
        ]
        
        # 添加前置条件
        if test_case.preconditions:
            lines.append("    # Preconditions")
            for precondition in test_case.preconditions:
                lines.append(f"    # - {precondition}")
            lines.append("")
        
        # 添加测试步骤
        lines.append("    # Test steps")
        for step in test_case.steps:
            step_code = self.generate_test_step_code(step)
            lines.append(step_code)
            lines.append("")
        
        # 添加预期结果断言
        if test_case.expected_results:
            lines.append("    # Expected results")
            for result in test_case.expected_results:
                lines.append(f'    # - {result}')
        
        return "\n".join(lines)
    
    def generate_page_object_code(self, page_name: str, elements: List[Dict[str, Any]]) -> str:
        """
        生成Page Object模式代码
        
        Args:
            page_name: 页面名称
            elements: 元素列表
        
        Returns:
            Page Object代码字符串
        """
        class_name = self._to_pascal_case(page_name)
        
        lines = [
            f"class {class_name}Page:",
            f'    """{page_name} Page Object"""',
            "",
            f"    def __init__(self, page):",
            f"        self.page = page",
            "",
        ]
        
        # 生成元素定位器
        for elem in elements:
            name = elem.get("name", "unknown")
            locators = elem.get("locators", [])
            if locators:
                first_locator = locators[0]
                locator_type = list(first_locator.keys())[0]
                locator_value = list(first_locator.values())[0]
                method = self.LOCATOR_METHODS.get(locator_type, "locator")
                if method == "locator":
                    lines.append(f"    @property")
                    lines.append(f"    def {self._to_snake_case(name)}(self):")
                    lines.append(f'        return self.page.locator("{locator_value}")')
                else:
                    lines.append(f"    @property")
                    lines.append(f"    def {self._to_snake_case(name)}(self):")
                    lines.append(f'        return self.page.{method}("{locator_value}")')
                lines.append("")
        
        # 生成常用方法
        lines.extend([
            "    def navigate_to(self, url):",
            "        self.page.goto(url)",
            "",
            "    def take_screenshot(self, name):",
            '        self.page.screenshot(path=f"screenshots/{name}.png")',
            "",
        ])
        
        return "\n".join(lines)
    
    def generate_fixture_code(self) -> str:
        """生成pytest fixture代码"""
        code = '''import pytest
from playwright.sync_api import sync_playwright, expect


@pytest.fixture(scope="session")
def browser_context_args(browser_context_args):
    """Configure browser context"""
    return {
        **browser_context_args,
        "viewport": {"width": 1920, "height": 1080},
        "locale": "zh-CN",
    }


@pytest.fixture
def page(browser):
    """Create a new page for each test"""
    context = browser.new_context()
    page = context.new_page()
    yield page
    context.close()


@pytest.fixture
def ui_page(page):
    """Create a UI page with common utilities"""
    class UIPage:
        def __init__(self, page):
            self.page = page
        
        def navigate(self, url):
            self.page.goto(url)
        
        def take_screenshot(self, name="screenshot"):
            self.page.screenshot(path=f"screenshots/{name}.png")
        
        def wait_for_element(self, selector, timeout=5000):
            self.page.wait_for_selector(selector, timeout=timeout)
    
    return UIPage(page)
'''
        return textwrap.dedent(code).strip()
    
    def generate_conftest_code(self, base_url: str = "http://localhost:3000") -> str:
        """
        生成conftest.py代码
        
        Args:
            base_url: 基础URL
        
        Returns:
            conftest代码字符串
        """
        browser = "chromium"
        headless = str(self.config.headless).lower()
        
        code = '''# Automatically created by PlaywrightCodeGenerator
import pytest
from playwright.sync_api import sync_playwright


@pytest.fixture(scope="session")
def browser():
    """Create browser instance"""
    with sync_playwright() as p:
        browser = p.%s.launch(headless=%s)
        yield browser
        browser.close()


@pytest.fixture(scope="session")
def base_url():
    """Base URL for the application"""
    return "%s"
''' % (browser, headless, base_url)
        
        return textwrap.dedent(code).strip()
    
    def generate_test_suite_code(self, test_suite: UITestSuite) -> str:
        """
        生成完整测试套件代码
        
        Args:
            test_suite: UI测试套件
        
        Returns:
            测试套件代码字符串
        """
        lines = [
            '=' * 60,
            f'# UI Test Suite: {test_suite.name}',
            f'# Generated by ReqTestAutoAgent',
            '=' * 60,
            "",
            "# Imports",
            "import pytest",
            "from playwright.sync_api import sync_playwright, expect",
            "",
        ]
        
        # 添加配置
        if self.config.use_fixtures:
            lines.extend([
                "# Fixtures are defined in conftest.py",
                "",
            ])
        
        # 添加测试类
        lines.append(f"class Test{self._to_pascal_case(test_suite.name)}:")
        lines.append(f'    """{test_suite.description or test_suite.name}"""')
        lines.append("")
        
        # 添加setup
        lines.append("    @pytest.fixture(autouse=True)")
        lines.append("    def setup(self, page):")
        lines.append(f'        self.base_url = "{test_suite.base_url}"')
        lines.append("        self.page = page")
        lines.append("")
        
        # 添加测试用例
        for test_case in test_suite.test_cases:
            test_code = self.generate_test_case_code(test_case)
            # 缩进并添加到lines
            for line in test_code.split("\n"):
                lines.append(f"    {line}")
            lines.append("")
        
        # 添加conftest代码
        lines.append("")
        lines.append("# " + "=" * 50)
        lines.append("# conftest.py content:")
        lines.append("# " + "=" * 50)
        lines.append(self.generate_conftest_code(test_suite.base_url))
        
        return "\n".join(lines)
    
    def _to_snake_case(self, name: str) -> str:
        """转换为snake_case"""
        # 简单实现
        import re
        name = re.sub(r'[^a-zA-Z0-9]', '_', name)
        name = re.sub(r'([A-Z])', r'_\1', name)
        return name.lower().strip('_')
    
    def _to_pascal_case(self, name: str) -> str:
        """转换为PascalCase"""
        import re
        words = re.split(r'[_\-\s]+', name)
        return ''.join(word.capitalize() for word in words if word)
    
    def _get_browser_param(self, browser: BrowserType) -> str:
        """获取浏览器参数"""
        return "page"


def generate_playwright_code(
    test_suite: UITestSuite,
    config: Optional[PlaywrightCodeConfig] = None
) -> Dict[str, str]:
    """
    生成Playwright测试代码
    
    Args:
        test_suite: UI测试套件
        config: 配置
    
    Returns:
        包含不同文件的代码字典 {
            'conftest.py': str,
            'test_example.py': str,
            'pages/home_page.py': str,
        }
    """
    generator = PlaywrightCodeGenerator(config)
    
    result = {
        'conftest.py': generator.generate_conftest_code(test_suite.base_url),
        'fixtures.py': generator.generate_fixture_code(),
    }
    
    # 生成测试文件
    test_file_name = f"test_{generator._to_snake_case(test_suite.name)}.py"
    result[test_file_name] = generator.generate_test_suite_code(test_suite)
    
    return result

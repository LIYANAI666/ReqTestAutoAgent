"""
UI测试数据模型
定义UI测试用例、页面元素等数据结构
"""
from typing import Optional, List, Dict, Any
from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field
from enum import Enum


class BrowserType(str, Enum):
    """浏览器类型枚举"""
    CHROME = "chrome"
    FIREFOX = "firefox"
    SAFARI = "safari"
    EDGE = "edge"


class ElementLocatorType(str, Enum):
    """元素定位器类型枚举"""
    ID = "id"
    NAME = "name"
    CSS = "css"
    XPATH = "xpath"
    CLASS = "class"
    TAG = "tag"
    TEXT = "text"
    PARTIAL_TEXT = "partial_text"
    LINK_TEXT = "link_text"


class UIComponentType(str, Enum):
    """UI组件类型枚举"""
    BUTTON = "button"
    INPUT = "input"
    SELECT = "select"
    CHECKBOX = "checkbox"
    RADIO = "radio"
    LINK = "link"
    TABLE = "table"
    FORM = "form"
    MODAL = "modal"
    DROPDOWN = "dropdown"
    TABS = "tabs"
    CARD = "card"
    NAVIGATION = "navigation"
    ALERT = "alert"
    TOAST = "toast"
    OTHER = "other"


class UIActionType(str, Enum):
    """UI动作类型枚举"""
    CLICK = "click"
    DOUBLE_CLICK = "double_click"
    RIGHT_CLICK = "right_click"
    HOVER = "hover"
    TYPE = "type"
    SELECT = "select"
    CHECK = "check"
    UNCHECK = "uncheck"
    UPLOAD = "upload"
    DRAG = "drag"
    SCROLL = "scroll"
    SWITCH_FRAME = "switch_frame"
    ACCEPT_ALERT = "accept_alert"
    DISMISS_ALERT = "dismiss_alert"
    WAIT = "wait"
    ASSERT = "assert"
    SCREENSHOT = "screenshot"


class UIAction(BaseModel):
    """UI动作模型"""
    action_type: UIActionType = Field(..., description="动作类型")
    locator_type: Optional[ElementLocatorType] = Field(None, description="定位器类型")
    locator_value: Optional[str] = Field(None, description="定位器值")
    value: Optional[str] = Field(None, description="动作值（如输入内容）")
    options: Optional[List[str]] = Field(None, description="选项列表（如select选项）")
    timeout: Optional[int] = Field(10, description="超时时间（秒）")
    description: Optional[str] = Field(None, description="动作描述")


class UIElement(BaseModel):
    """UI元素模型"""
    name: str = Field(..., description="元素名称")
    component_type: UIComponentType = Field(..., description="组件类型")
    locators: List[Dict[ElementLocatorType, str]] = Field(
        default_factory=list,
        description="定位器列表（支持多个定位器）"
    )
    attributes: Dict[str, str] = Field(
        default_factory=dict,
        description="元素属性"
    )
    parent_locator: Optional[Dict[ElementLocatorType, str]] = Field(
        None,
        description="父元素定位器"
    )
    is_visible: bool = Field(True, description="是否可见")
    is_enabled: bool = Field(True, description="是否可用")
    description: Optional[str] = Field(None, description="元素描述")


class UIPage(BaseModel):
    """UI页面模型"""
    name: str = Field(..., description="页面名称")
    url_pattern: str = Field(..., description="URL模式")
    elements: List[UIElement] = Field(default_factory=list, description="页面元素列表")
    description: Optional[str] = Field(None, description="页面描述")
    module: Optional[str] = Field(None, description="所属模块")


class UITestStep(BaseModel):
    """UI测试步骤模型"""
    step_number: int = Field(..., description="步骤序号")
    action: UIAction = Field(..., description="UI动作")
    expected_result: str = Field(..., description="预期结果")
    screenshot_before: Optional[str] = Field(None, description="操作前截图")
    screenshot_after: Optional[str] = Field(None, description="操作后截图")
    notes: Optional[str] = Field(None, description="备注")


class UITestCase(BaseModel):
    """UI测试用例模型"""
    test_id: str = Field(..., description="用例ID")
    title: str = Field(..., description="用例标题")
    description: Optional[str] = Field(None, description="用例描述")
    page: str = Field(..., description="测试页面")
    preconditions: List[str] = Field(default_factory=list, description="前置条件")
    steps: List[UITestStep] = Field(default_factory=list, description="测试步骤")
    expected_results: List[str] = Field(default_factory=list, description="预期结果列表")
    test_data: Dict[str, Any] = Field(default_factory=dict, description="测试数据")
    priority: str = Field("P1", description="优先级")
    tags: List[str] = Field(default_factory=list, description="标签")
    browser: BrowserType = Field(BrowserType.CHROME, description="测试浏览器")
    viewport_size: Dict[str, int] = Field(
        default_factory=lambda: {"width": 1920, "height": 1080},
        description="视口大小"
    )
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)

    model_config = ConfigDict(use_enum_values=True)


class UITestSuite(BaseModel):
    """UI测试套件模型"""
    suite_id: str = Field(..., description="套件ID")
    name: str = Field(..., description="套件名称")
    description: Optional[str] = Field(None, description="套件描述")
    project_id: str = Field(..., description="项目ID")
    test_cases: List[UITestCase] = Field(default_factory=list, description="测试用例列表")
    browsers: List[BrowserType] = Field(
        default_factory=lambda: [BrowserType.CHROME],
        description="测试浏览器列表"
    )
    headless: bool = Field(True, description="是否无头模式运行")
    base_url: str = Field(..., description="测试基础URL")
    created_at: datetime = Field(default_factory=datetime.now)

    model_config = ConfigDict(use_enum_values=True)


class UIComponentMapping(BaseModel):
    """UI组件映射模型（用于组件识别）"""
    component_type: UIComponentType = Field(..., description="组件类型")
    html_tags: List[str] = Field(
        default_factory=list,
        description="对应的HTML标签"
    )
    common_classes: List[str] = Field(
        default_factory=list,
        description="常见的CSS类名"
    )
    attributes_to_check: List[str] = Field(
        default_factory=list,
        description="需要检查的属性"
    )
    default_locators: List[ElementLocatorType] = Field(
        default_factory=lambda: [ElementLocatorType.ID, ElementLocatorType.CSS, ElementLocatorType.XPATH],
        description="默认定位器优先级"
    )


# UI组件标准映射
STANDARD_COMPONENT_MAPPINGS: List[UIComponentMapping] = [
    UIComponentMapping(
        component_type=UIComponentType.BUTTON,
        html_tags=["button", "input"],
        common_classes=["btn", "button", "submit"],
        attributes_to_check=["type", "role", "aria-label"],
        default_locators=[ElementLocatorType.ID, ElementLocatorType.CSS, ElementLocatorType.XPATH]
    ),
    UIComponentMapping(
        component_type=UIComponentType.INPUT,
        html_tags=["input", "textarea"],
        common_classes=["form-control", "input", "text-field"],
        attributes_to_check=["type", "placeholder", "name"],
        default_locators=[ElementLocatorType.NAME, ElementLocatorType.ID, ElementLocatorType.CSS]
    ),
    UIComponentMapping(
        component_type=UIComponentType.SELECT,
        html_tags=["select"],
        common_classes=["form-select", "select", "dropdown"],
        attributes_to_check=["name", "multiple"],
        default_locators=[ElementLocatorType.ID, ElementLocatorType.NAME, ElementLocatorType.CSS]
    ),
    UIComponentMapping(
        component_type=UIComponentType.LINK,
        html_tags=["a"],
        common_classes=["link", "nav-link", "anchor"],
        attributes_to_check=["href", "target"],
        default_locators=[ElementLocatorType.LINK_TEXT, ElementLocatorType.PARTIAL_TEXT, ElementLocatorType.CSS]
    ),
    UIComponentMapping(
        component_type=UIComponentType.TABLE,
        html_tags=["table"],
        common_classes=["table", "grid", "data-table"],
        attributes_to_check=["role"],
        default_locators=[ElementLocatorType.CSS, ElementLocatorType.XPATH]
    ),
    UIComponentMapping(
        component_type=UIComponentType.MODAL,
        html_tags=["div"],
        common_classes=["modal", "dialog", "overlay"],
        attributes_to_check=["role", "aria-modal"],
        default_locators=[ElementLocatorType.CSS, ElementLocatorType.XPATH]
    ),
]


class PlaywrightCodeConfig(BaseModel):
    """Playwright代码生成配置"""
    use_page_object: bool = Field(True, description="是否使用Page Object模式")
    use_fixtures: bool = Field(True, description="是否使用pytest fixtures")
    screenshot_on_failure: bool = Field(True, description="失败时截图")
    video_on_failure: bool = Field(False, description="失败时录制视频")
    slow_mo: int = Field(0, description="慢动作延时（毫秒）")
    timeout: int = Field(30000, description="默认超时（毫秒）")
    retries: int = Field(0, description="重试次数")
    parallel_workers: int = Field(1, description="并行worker数")
    headless: bool = Field(True, description="无头模式")
    browser_channel: Optional[str] = Field(None, description="浏览器通道")
    devtools: bool = Field(False, description="打开开发者工具")

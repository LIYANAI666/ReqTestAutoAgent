"""
API请求和响应模型
使用Pydantic定义API的数据结构
"""
from typing import Any, Dict, List, Optional
from datetime import datetime
from pydantic import BaseModel, Field


# ============ 基础模型 ============

class BaseResponse(BaseModel):
    """基础响应"""
    success: bool = True
    message: str = "操作成功"
    data: Optional[Any] = None


class ErrorResponse(BaseModel):
    """错误响应"""
    success: bool = False
    error: str
    detail: Optional[str] = None


class PageInfo(BaseModel):
    """分页信息"""
    page: int = 1
    page_size: int = 20
    total: int = 0
    total_pages: int = 0


class PaginationResponse(BaseModel):
    """分页响应"""
    items: List[Any]
    page_info: PageInfo


# ============ 需求相关模型 ============

class FunctionPointInput(BaseModel):
    """功能点输入"""
    name: str = Field(..., description="功能点名称")
    description: str = Field(..., description="功能点描述")
    input_fields: List[str] = Field(default=[], description="输入字段")
    output_fields: List[str] = Field(default=[], description="输出字段")
    business_rules: List[str] = Field(default=[], description="业务规则")


class BusinessRuleInput(BaseModel):
    """业务规则输入"""
    description: str = Field(..., description="规则描述")
    condition: Optional[str] = Field(None, description="触发条件")
    action: Optional[str] = Field(None, description="执行动作")


class InputFieldInput(BaseModel):
    """输入字段输入"""
    name: str = Field(..., description="字段名称")
    field_type: str = Field(..., description="字段类型")
    constraints: Optional[str] = Field(None, description="约束条件")
    required: bool = Field(True, description="是否必填")


class RequirementCreateRequest(BaseModel):
    """创建需求请求"""
    title: str = Field(..., description="需求标题")
    content: str = Field(..., description="需求内容")
    project_id: Optional[str] = Field(None, description="项目ID")
    module: Optional[str] = Field(None, description="模块名称")
    version: Optional[str] = Field(None, description="版本号")
    function_points: List[FunctionPointInput] = Field(default=[], description="功能点")
    business_rules: List[BusinessRuleInput] = Field(default=[], description="业务规则")
    exception_scenarios: List[str] = Field(default=[], description="异常场景")
    input_fields: List[InputFieldInput] = Field(default=[], description="输入字段")
    output_fields: List[str] = Field(default=[], description="输出字段")
    source: Optional[str] = Field(None, description="来源")
    source_path: Optional[str] = Field(None, description="源文件路径")
    priority: str = Field("P2", description="优先级")


class RequirementParseRequest(BaseModel):
    """解析需求请求"""
    text: Optional[str] = Field(None, description="需求文本")
    file_path: Optional[str] = Field(None, description="需求文件路径")


class RequirementUpdateRequest(BaseModel):
    """更新需求请求"""
    title: Optional[str] = None
    content: Optional[str] = None
    module: Optional[str] = None
    version: Optional[str] = None
    function_points: Optional[List[FunctionPointInput]] = None
    business_rules: Optional[List[BusinessRuleInput]] = None
    exception_scenarios: Optional[List[str]] = None
    input_fields: Optional[List[InputFieldInput]] = None
    output_fields: Optional[List[str]] = None
    status: Optional[str] = None
    priority: Optional[str] = None


class RequirementResponse(BaseModel):
    """需求响应"""
    id: str
    requirement_id: str
    title: str
    content: Optional[str]
    summary: Optional[str]
    project_id: Optional[str]
    module: Optional[str]
    version: Optional[str]
    function_points: List[Dict[str, Any]]
    business_rules: List[Dict[str, Any]]
    exception_scenarios: List[str]
    input_fields: List[Dict[str, Any]]
    output_fields: List[str]
    source: Optional[str]
    status: str
    priority: str
    created_at: Optional[str]
    updated_at: Optional[str]


class RequirementListResponse(BaseModel):
    """需求列表响应"""
    items: List[RequirementResponse]
    total: int
    page: int
    page_size: int


# ============ 测试用例相关模型 ============

class TestStepInput(BaseModel):
    """测试步骤输入"""
    step_number: int = Field(..., description="步骤序号")
    action: str = Field(..., description="操作描述")
    expected_result: Optional[str] = Field(None, description="预期结果")


class TestDataInput(BaseModel):
    """测试数据输入"""
    data: Dict[str, Any] = Field(default={}, description="测试数据")


class TestCaseCreateRequest(BaseModel):
    """创建测试用例请求"""
    title: str = Field(..., description="用例标题")
    description: Optional[str] = Field(None, description="用例描述")
    module: str = Field(..., description="模块名称")
    requirement_id: Optional[str] = Field(None, description="关联需求ID")
    project_id: Optional[str] = Field(None, description="项目ID")
    test_method: str = Field(..., description="测试方法")
    priority: str = Field("P2", description="优先级")
    preconditions: List[str] = Field(default=[], description="前置条件")
    steps: List[TestStepInput] = Field(..., description="测试步骤")
    expected_result: str = Field(..., description="预期结果")
    test_data: Optional[TestDataInput] = Field(None, description="测试数据")
    exception_scenario: Optional[str] = Field(None, description="异常场景")
    tags: List[str] = Field(default=[], description="标签")


class TestCaseGenerateRequest(BaseModel):
    """生成测试用例请求"""
    requirement_id: Optional[str] = Field(None, description="需求ID")
    text: Optional[str] = Field(None, description="需求文本")
    file_path: Optional[str] = Field(None, description="需求文件路径")
    test_methods: List[str] = Field(
        default=["equivalence_class", "boundary_value", "scenario_test"],
        description="测试方法"
    )
    priority_filter: List[str] = Field(default=[], description="优先级过滤")


class TestCaseUpdateRequest(BaseModel):
    """更新测试用例请求"""
    title: Optional[str] = None
    description: Optional[str] = None
    module: Optional[str] = None
    priority: Optional[str] = None
    status: Optional[str] = None
    preconditions: Optional[List[str]] = None
    steps: Optional[List[TestStepInput]] = None
    expected_result: Optional[str] = None
    test_data: Optional[TestDataInput] = None
    tags: Optional[List[str]] = None


class TestCaseResponse(BaseModel):
    """测试用例响应"""
    id: str
    test_id: str
    title: str
    description: Optional[str]
    module: str
    requirement_id: Optional[str]
    project_id: Optional[str]
    test_method: str
    priority: str
    status: str
    preconditions: List[str]
    steps: List[Dict[str, Any]]
    expected_result: str
    test_data: Optional[Dict[str, Any]]
    exception_scenario: Optional[str]
    is_auto: bool
    automation_code: Optional[str]
    tags: List[str]
    needs_update: bool
    created_at: Optional[str]
    updated_at: Optional[str]


class TestCaseListResponse(BaseModel):
    """测试用例列表响应"""
    items: List[TestCaseResponse]
    total: int
    page: int
    page_size: int


class TestCaseGenerateResponse(BaseModel):
    """测试用例生成响应"""
    test_cases: List[TestCaseResponse]
    total_count: int
    metrics: Dict[str, Any]


# ============ BUG相关模型 ============

class BugCreateRequest(BaseModel):
    """创建BUG请求"""
    title: str = Field(..., description="BUG标题")
    description: str = Field(..., description="BUG描述")
    module: Optional[str] = Field(None, description="模块名称")
    requirement_id: Optional[str] = Field(None, description="关联需求ID")
    project_id: Optional[str] = Field(None, description="项目ID")
    bug_type: str = Field(..., description="BUG类型")
    severity: str = Field(..., description="严重程度")
    reproduction_steps: List[str] = Field(default=[], description="复现步骤")
    tags: List[str] = Field(default=[], description="标签")


class BugCorrelateRequest(BaseModel):
    """BUG关联请求"""
    requirement_id: str = Field(..., description="需求ID")
    historical_bug_ids: List[str] = Field(default=[], description="历史BUG ID列表")


class BugCorrelateResponse(BaseModel):
    """BUG关联响应"""
    similar_bugs: List[Dict[str, Any]]
    bug_analysis: Dict[str, Any]
    exception_test_cases: List[TestCaseResponse]
    risk_assessment: Dict[str, Any]


class BugResponse(BaseModel):
    """BUG响应"""
    id: str
    bug_id: str
    title: str
    description: Optional[str]
    module: Optional[str]
    requirement_id: Optional[str]
    project_id: Optional[str]
    bug_type: str
    severity: str
    status: str
    reproduction_steps: List[str]
    root_cause: Optional[str]
    related_test_cases: List[str]
    reporter: Optional[str]
    assignee: Optional[str]
    tags: List[str]
    created_at: Optional[str]
    updated_at: Optional[str]


class BugListResponse(BaseModel):
    """BUG列表响应"""
    items: List[BugResponse]
    total: int
    page: int
    page_size: int


# ============ 搜索相关模型 ============

class SearchRequest(BaseModel):
    """搜索请求"""
    query: str = Field(..., description="搜索文本")
    top_k: int = Field(5, description="返回数量")
    collection: str = Field(..., description="搜索集合")
    filters: Optional[Dict[str, Any]] = Field(None, description="过滤条件")


class SearchResult(BaseModel):
    """搜索结果"""
    id: str
    score: float
    payload: Dict[str, Any]


class SearchResponse(BaseModel):
    """搜索响应"""
    results: List[SearchResult]
    total: int


# ============ 认证相关模型 ============

class LoginRequest(BaseModel):
    """登录请求（用户名+密码）"""
    username: str = Field(..., min_length=1, description="用户名")
    password: str = Field(..., min_length=1, description="密码")
    captcha: Optional[str] = Field(None, description="图形验证码")

class LoginByPhoneRequest(BaseModel):
    """登录请求（手机号+验证码）"""
    phone: str = Field(..., description="手机号")
    code: str = Field(..., description="验证码")

class LoginByEmailRequest(BaseModel):
    """登录请求（邮箱+密码）"""
    email: str = Field(..., description="邮箱")
    password: str = Field(..., description="密码")
    code: Optional[str] = Field(None, description="验证码")

class SendSmsCodeRequest(BaseModel):
    """发送短信验证码请求"""
    phone: str = Field(..., description="手机号")
    captcha: Optional[str] = Field(None, description="图形验证码")

class SendEmailCodeRequest(BaseModel):
    """发送邮箱验证码请求"""
    email: str = Field(..., description="邮箱")

class RegisterRequest(BaseModel):
    """注册请求（手机号+短信验证码）"""
    phone: str = Field(..., description="手机号")
    sms_code: str = Field(..., description="短信验证码")
    username: Optional[str] = Field(None, description="用户名（3-20位，字母开头，字母/数字/下划线）")
    email: Optional[str] = Field(None, description="邮箱")
    password: str = Field(..., description="密码（8-20位，包含大小写字母和数字）", min_length=8, max_length=20)
    nickname: Optional[str] = Field(None, description="昵称")
    real_name: Optional[str] = Field(None, description="真实姓名")
    department: Optional[str] = Field(None, description="部门")

class RegisterByEmailRequest(BaseModel):
    """注册请求（邮箱+密码，无需短信验证码）"""
    email: str = Field(..., description="邮箱")
    password: str = Field(..., description="密码（8-20位，包含大小写字母和数字）", min_length=8, max_length=20)
    username: Optional[str] = Field(None, description="用户名（3-20位，字母开头，字母/数字/下划线）")
    nickname: Optional[str] = Field(None, description="昵称")
    real_name: Optional[str] = Field(None, description="真实姓名")
    department: Optional[str] = Field(None, description="部门")

class RegisterResponse(BaseModel):
    """注册响应"""
    success: bool
    message: str
    data: Optional[Dict[str, Any]] = None

class LoginResponse(BaseModel):
    """登录响应"""
    success: bool
    message: str
    data: Optional[Dict[str, Any]] = None

class UserInfoResponse(BaseModel):
    """用户信息响应"""
    success: bool
    message: str
    data: Optional[Dict[str, Any]] = None


# ============ 项目相关模型 ============

class ProjectStatistics(BaseModel):
    """项目统计"""
    requirements_count: int
    test_cases_count: int
    bugs_count: int
    coverage: float
    by_module: Dict[str, int]
    by_priority: Dict[str, int]


class HealthCheckResponse(BaseModel):
    """健康检查响应 - 第3轮优化增强"""
    status: str = Field(description="综合状态: healthy/degraded/unhealthy")
    version: str = Field(description="系统版本")
    database: str = Field(description="数据库状态: healthy/unhealthy")
    cache: str = Field(default="healthy", description="缓存状态: healthy/disabled/unhealthy")
    vector_store: str = Field(description="向量存储状态: healthy/unhealthy")
    llm: str = Field(default="healthy", description="LLM状态: healthy/not_configured/unhealthy")
    timestamp: datetime = Field(description="检查时间戳")


# ============ 变更检测相关模型 ============

class ChangeDetectionRequest(BaseModel):
    """变更检测请求"""
    requirement_id: str = Field(..., description="需求ID")
    new_content: Optional[str] = Field(None, description="新的需求内容")
    new_version: Optional[str] = Field(None, description="新版本号")


class ChangeDetectionResponse(BaseModel):
    """变更检测响应"""
    requirement_id: str
    changes: List[Dict[str, Any]]
    affected_test_cases: List[str]
    impact_analysis: Dict[str, Any]
    metrics: Dict[str, Any]


class ChangeReportResponse(BaseModel):
    """变更报告响应"""
    requirement_id: str
    requirement_title: str
    project_id: Optional[str]
    module: Optional[str]
    report_generated_at: str
    overall_impact: str
    change_summary: Dict[str, Any]
    changes: List[Dict[str, Any]]
    impact_details: List[Dict[str, Any]]
    affected_test_cases: List[Dict[str, Any]]
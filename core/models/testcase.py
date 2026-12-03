"""
测试用例数据模型
定义测试用例的数据结构
"""
from typing import Optional, List, Dict, Any
from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field
from .base import (
    BaseDocument, IDMixin, TimestampMixin,
    TestCaseStatus, Priority, TestMethod, TestCaseType,
    TestStep
)


class TestCaseBase(BaseDocument):
    """测试用例基础模型"""
    test_id: str = Field(..., description="用例ID，如TC-001")
    title: str = Field(..., description="用例标题")
    description: Optional[str] = Field(None, description="用例描述")
    requirement_id: Optional[str] = Field(None, description="关联需求ID")
    project_id: Optional[str] = Field(None, description="所属项目ID")
    module: Optional[str] = Field(None, description="所属模块")
    priority: Priority = Field(default=Priority.P1, description="优先级")
    status: TestCaseStatus = Field(default=TestCaseStatus.GENERATED, description="用例状态")
    # 向量信息（与 Requirement.vector 同名，供检索使用）
    vector: Optional[List[float]] = Field(None, description="用例向量表示")

    model_config = ConfigDict(use_enum_values=True)


class TestCaseCreate(TestCaseBase):
    """创建测试用例模型"""
    pass


class TestCase(TestCaseBase, IDMixin, TimestampMixin):
    """测试用例完整模型（数据库模型）"""
    __test__ = False  # 避免 pytest 因 Test 前缀误收集
    
    # 测试方法
    test_method: TestMethod = Field(
        default=TestMethod.EQUIVALENCE_CLASS,
        description="测试设计方法"
    )
    test_type: TestCaseType = Field(
        default=TestCaseType.API,
        description="测试用例类型"
    )
    
    # 测试步骤
    preconditions: List[str] = Field(
        default_factory=list,
        description="前置条件列表"
    )
    steps: List[TestStep] = Field(
        default_factory=list,
        description="测试步骤列表"
    )
    postconditions: List[str] = Field(
        default_factory=list,
        description="后置条件列表"
    )
    
    # 测试数据
    test_data: Dict[str, Any] = Field(
        default_factory=dict,
        description="测试数据"
    )
    expected_result: Optional[str] = Field(None, description="预期结果")
    actual_result: Optional[str] = Field(None, description="实际结果")
    # 异常场景来源（异常测试用例生成时写入，便于质量校验统计）
    exception_scenario: Optional[str] = Field(None, description="关联异常场景")
    
    # 执行信息
    is_automated: bool = Field(default=False, description="是否自动化")
    execution_time: Optional[float] = Field(None, description="执行耗时（秒）")
    last_executed_at: Optional[datetime] = Field(None, description="最后执行时间")
    execution_status: Optional[str] = Field(None, description="执行状态：通过/失败/阻塞")
    
    # 关联信息
    related_bug_ids: List[str] = Field(
        default_factory=list,
        description="关联BUG ID列表"
    )
    related_test_ids: List[str] = Field(
        default_factory=list,
        description="关联用例ID列表"
    )
    
    # 元数据
    author: Optional[str] = Field(None, description="用例作者")
    reviewer: Optional[str] = Field(None, description="审核人")
    tags: List[str] = Field(default_factory=list, description="标签列表")
    
    # pytest代码
    automation_code: Optional[str] = Field(None, description="生成的自动化代码")
    
    # 变更标记
    needs_update: bool = Field(default=False, description="是否需要更新")
    update_reason: Optional[str] = Field(None, description="更新原因")
    
    model_config = ConfigDict(use_enum_values=True)


class TestCaseUpdate(BaseModel):
    """测试用例更新模型"""
    title: Optional[str] = None
    description: Optional[str] = None
    priority: Optional[Priority] = None
    status: Optional[TestCaseStatus] = None
    steps: Optional[List[TestStep]] = None
    test_data: Optional[Dict[str, Any]] = None
    expected_result: Optional[str] = None
    tags: Optional[List[str]] = None
    
    model_config = ConfigDict(use_enum_values=True)


class TestCaseInDB(TestCase):
    """数据库中的测试用例模型"""
    pass


class TestCaseSummary(BaseModel):
    """测试用例摘要模型（用于列表展示）"""
    id: int
    test_id: str
    title: str
    module: Optional[str]
    priority: Priority
    status: TestCaseStatus
    test_method: TestMethod
    test_type: TestCaseType
    is_automated: bool
    created_at: datetime
    
    model_config = ConfigDict(
        from_attributes=True,
        use_enum_values=True
    )


class TestCaseGenerationRequest(BaseModel):
    """测试用例生成请求模型"""
    requirement_id: str = Field(..., description="需求ID")
    test_methods: List[TestMethod] = Field(
        default=[TestMethod.EQUIVALENCE_CLASS, TestMethod.BOUNDARY_VALUE],
        description="测试方法列表"
    )
    test_type: TestCaseType = Field(
        default=TestCaseType.API,
        description="测试用例类型"
    )
    priority: Optional[Priority] = Field(None, description="优先级")
    include_bug_scenarios: bool = Field(
        default=True,
        description="是否包含BUG场景"
    )
    
    model_config = ConfigDict(use_enum_values=True)


class TestCaseGenerationResult(BaseModel):
    """测试用例生成结果模型"""
    requirement_id: str
    test_cases: List[TestCase]
    total_count: int = Field(..., description="生成用例总数")
    by_method: Dict[str, int] = Field(
        default_factory=dict,
        description="按方法统计数量"
    )
    generation_time: datetime = Field(default_factory=datetime.now)
    
    model_config = ConfigDict(use_enum_values=True)


class TestCaseExecutionResult(BaseModel):
    """测试用例执行结果模型"""
    test_id: str
    execution_status: str = Field(..., description="执行状态：通过/失败/阻塞")
    execution_time: float = Field(..., description="执行耗时（秒）")
    actual_result: Optional[str] = Field(None, description="实际结果")
    error_message: Optional[str] = Field(None, description="错误信息")
    executed_at: datetime = Field(default_factory=datetime.now)
    
    model_config = ConfigDict(use_enum_values=True)
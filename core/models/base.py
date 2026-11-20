"""
基础枚举类型和公共模型
定义项目中使用的所有枚举类型和基础数据结构
"""
from enum import Enum
from typing import Optional, List
from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


# ==================== 枚举类型 ====================

class Priority(str, Enum):
    """优先级枚举"""
    P0 = "P0"  # 最高优先级，核心功能
    P1 = "P1"  # 高优先级，重要功能
    P2 = "P2"  # 中优先级，一般功能
    P3 = "P3"  # 低优先级，边缘功能


class Status(str, Enum):
    """状态枚举"""
    DRAFT = "draft"          # 草稿
    PENDING = "pending"      # 待处理
    IN_PROGRESS = "in_progress"  # 进行中
    COMPLETED = "completed"  # 已完成
    FAILED = "failed"        # 失败
    CANCELLED = "cancelled"  # 已取消


class RequirementStatus(str, Enum):
    """需求状态枚举"""
    NEW = "new"              # 新需求
    ANALYZING = "analyzing"  # 分析中
    ANALYZED = "analyzed"    # 已分析
    GENERATING = "generating"  # 生成用例中
    COMPLETED = "completed"  # 已完成
    CHANGED = "changed"      # 已变更
    ARCHIVED = "archived"    # 已归档


class TestCaseStatus(str, Enum):
    """测试用例状态枚举"""
    __test__ = False  # 避免 pytest 因 Test 前缀误收集
    GENERATED = "generated"  # AI生成
    REVIEWING = "reviewing"  # 审核中
    APPROVED = "approved"    # 已审核
    REJECTED = "rejected"    # 已拒绝
    UPDATED = "updated"      # 已更新
    DEPRECATED = "deprecated"  # 已废弃


class BugStatus(str, Enum):
    """BUG状态枚举"""
    NEW = "new"              # 新建
    CONFIRMED = "confirmed"  # 已确认
    ASSIGNED = "assigned"    # 已分配
    FIXED = "fixed"          # 已修复
    VERIFIED = "verified"    # 已验证
    CLOSED = "closed"        # 已关闭
    REOPENED = "reopened"    # 已重开


class BugSeverity(str, Enum):
    """BUG严重程度枚举"""
    BLOCKER = "blocker"      # 阻塞级别，系统无法运行
    CRITICAL = "critical"    # 严重级别，核心功能受损
    MAJOR = "major"          # 主要级别，重要功能受损
    MINOR = "minor"          # 次要级别，一般功能受损
    TRIVIAL = "trivial"      # 轻微级别，界面问题


class TestMethod(str, Enum):
    """测试设计方法枚举"""
    __test__ = False  # 避免 pytest 因 Test 前缀误收集
    EQUIVALENCE_CLASS = "等价类划分"
    BOUNDARY_VALUE = "边界值分析"
    SCENARIO = "场景法"
    ERROR_GUESSING = "错误推测法"
    DECISION_TABLE = "判定表法"
    STATE_TRANSITION = "状态迁移法"
    BLACK_BOX = "黑盒测试"
    WHITE_BOX = "白盒测试"


class TestCaseType(str, Enum):
    """测试用例类型枚举"""
    FUNCTIONAL = "功能测试"
    UI = "UI测试"
    API = "接口测试"
    UNIT = "单元测试"
    INTEGRATION = "集成测试"
    SYSTEM = "系统测试"
    E2E = "端到端测试"
    REGRESSION = "回归测试"
    PERFORMANCE = "性能测试"
    SECURITY = "安全测试"
    COMPATIBILITY = "兼容性测试"
    STRESS = "压力测试"
    SMOKE = "冒烟测试"
    USABILITY = "可用性测试"
    EXPLORATORY = "探索性测试"
    BOUNDARY = "边界值测试"
    EXCEPTION = "异常测试"


class FileType(str, Enum):
    """文件类型枚举"""
    PDF = "pdf"
    DOCX = "docx"
    MD = "md"
    TXT = "txt"
    JSON = "json"
    YAML = "yaml"


# ==================== 基础模型 ====================

class TimestampMixin(BaseModel):
    """时间戳混入类"""
    created_at: datetime = Field(default_factory=datetime.now, description="创建时间")
    updated_at: datetime = Field(default_factory=datetime.now, description="更新时间")


class IDMixin(BaseModel):
    """ID混入类"""
    id: Optional[int] = Field(None, description="数据库ID")


class BaseDocument(BaseModel):
    """基础文档模型"""
    """所有数据模型的基类"""
    
    model_config = ConfigDict(
        from_attributes=True,
        use_enum_values=True,
        validate_assignment=True
    )


# ==================== 嵌套模型 ====================

class InputField(BaseModel):
    """输入字段模型"""
    name: str = Field(..., description="字段名称")
    field_type: str = Field(..., description="字段类型，如string、int、float等")
    constraints: Optional[str] = Field(None, description="约束条件，如长度范围、取值范围等")
    required: bool = Field(True, description="是否必填")
    default_value: Optional[str] = Field(None, description="默认值")
    description: Optional[str] = Field(None, description="字段描述")
    
    model_config = ConfigDict(use_enum_values=True)


class OutputField(BaseModel):
    """输出字段模型"""
    name: str = Field(..., description="字段名称")
    field_type: str = Field(..., description="字段类型")
    description: Optional[str] = Field(None, description="字段描述")
    
    model_config = ConfigDict(use_enum_values=True)


class TestStep(BaseModel):
    """测试步骤模型"""
    __test__ = False  # 避免 pytest 因 Test 前缀误收集
    step_number: int = Field(..., description="步骤序号")
    action: str = Field(..., description="操作描述")
    expected_result: Optional[str] = Field(None, description="预期结果")
    actual_result: Optional[str] = Field(None, description="实际结果")
    
    model_config = ConfigDict(use_enum_values=True)


class FunctionPoint(BaseModel):
    """功能点模型"""
    name: str = Field(..., description="功能点名称")
    description: str = Field(..., description="功能点描述")
    input_fields: List[InputField] = Field(default_factory=list, description="输入字段列表")
    output_fields: List[OutputField] = Field(default_factory=list, description="输出字段列表")
    business_rules: List[str] = Field(default_factory=list, description="业务规则列表")
    
    model_config = ConfigDict(use_enum_values=True)


class RequirementChange(BaseModel):
    """需求变更记录模型"""
    change_type: str = Field(..., description="变更类型：新增、修改、删除")
    field_name: str = Field(..., description="变更字段")
    old_value: Optional[str] = Field(None, description="旧值")
    new_value: Optional[str] = Field(None, description="新值")
    changed_at: datetime = Field(default_factory=datetime.now, description="变更时间")
    reason: Optional[str] = Field(None, description="变更原因")
    
    model_config = ConfigDict(use_enum_values=True)
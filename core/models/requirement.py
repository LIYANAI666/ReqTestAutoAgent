"""
需求数据模型
定义需求文档的数据结构
"""
from typing import Optional, List
from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field
from .base import (
    BaseDocument, IDMixin, TimestampMixin,
    RequirementStatus, Priority, FileType,
    FunctionPoint, RequirementChange, InputField, OutputField
)


class RequirementBase(BaseDocument):
    """需求基础模型"""
    req_id: str = Field(..., description="需求ID，如REQ-001")
    title: str = Field(..., description="需求标题")
    description: Optional[str] = Field(None, description="需求描述")
    content: Optional[str] = Field(None, description="需求详细内容")
    project_id: Optional[str] = Field(None, description="所属项目ID")
    module: Optional[str] = Field(None, description="所属模块")
    version: str = Field(default="1.0", description="需求版本")
    priority: Priority = Field(default=Priority.P1, description="优先级")
    status: RequirementStatus = Field(default=RequirementStatus.NEW, description="需求状态")
    
    model_config = ConfigDict(use_enum_values=True)


class RequirementCreate(RequirementBase):
    """创建需求模型"""
    file_path: Optional[str] = Field(None, description="原始文件路径")
    file_type: Optional[FileType] = Field(None, description="文件类型")


class Requirement(RequirementBase, IDMixin, TimestampMixin):
    """需求完整模型（数据库模型）"""
    
    # 文件信息
    file_path: Optional[str] = Field(None, description="原始文件路径")
    file_type: Optional[FileType] = Field(None, description="文件类型")
    file_hash: Optional[str] = Field(None, description="文件哈希值，用于检测变更")
    
    # 解析结果
    function_points: List[FunctionPoint] = Field(
        default_factory=list,
        description="功能点列表"
    )
    business_rules: List[str] = Field(
        default_factory=list,
        description="业务规则列表"
    )
    exception_scenarios: List[str] = Field(
        default_factory=list,
        description="异常场景列表"
    )
    input_fields: List[InputField] = Field(
        default_factory=list,
        description="解析出的输入字段"
    )
    output_fields: List[OutputField] = Field(
        default_factory=list,
        description="解析出的输出字段"
    )
    
    # 向量信息
    vector: Optional[List[float]] = Field(None, description="需求向量表示")

    # 解析元信息（解析器写入，此前缺失导致被静默丢弃）
    summary: Optional[str] = Field(None, description="需求摘要")
    source: Optional[str] = Field(None, description="需求来源：direct_input / file / ...")
    source_path: Optional[str] = Field(None, description="原始来源路径")
    
    # 变更记录
    changes: List[RequirementChange] = Field(
        default_factory=list,
        description="变更记录"
    )
    
    # 关联信息
    parent_req_id: Optional[str] = Field(None, description="父需求ID")
    related_req_ids: List[str] = Field(
        default_factory=list,
        description="关联需求ID列表"
    )
    
    # 元数据
    author: Optional[str] = Field(None, description="需求作者")
    reviewer: Optional[str] = Field(None, description="审核人")
    tags: List[str] = Field(default_factory=list, description="标签列表")
    
    model_config = ConfigDict(use_enum_values=True)


class RequirementUpdate(BaseModel):
    """需求更新模型"""
    title: Optional[str] = None
    description: Optional[str] = None
    content: Optional[str] = None
    priority: Optional[Priority] = None
    status: Optional[RequirementStatus] = None
    module: Optional[str] = None
    tags: Optional[List[str]] = None
    
    model_config = ConfigDict(use_enum_values=True)


class RequirementInDB(Requirement):
    """数据库中的需求模型（包含数据库特定字段）"""
    pass


class RequirementSummary(BaseModel):
    """需求摘要模型（用于列表展示）"""
    id: int
    req_id: str
    title: str
    module: Optional[str]
    priority: Priority
    status: RequirementStatus
    version: str
    created_at: datetime
    
    model_config = ConfigDict(
        from_attributes=True,
        use_enum_values=True
    )


class RequirementAnalysisResult(BaseModel):
    """需求分析结果模型"""
    req_id: str
    function_points: List[FunctionPoint]
    business_rules: List[str]
    exception_scenarios: List[str]
    input_fields: List[str] = Field(default_factory=list, description="所有输入字段")
    output_fields: List[str] = Field(default_factory=list, description="所有输出字段")
    analysis_time: datetime = Field(default_factory=datetime.now)
    
    model_config = ConfigDict(use_enum_values=True)
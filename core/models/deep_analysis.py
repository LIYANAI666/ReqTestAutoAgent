"""
深度需求分析数据模型
定义需求深度分析、思维导图、迭代管理的核心数据结构
"""
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum
from pydantic import BaseModel, Field, ConfigDict


class NeedType(str, Enum):
    """需求类型枚举"""
    EXPLICIT = "explicit"      # 显性需求
    IMPLICIT = "implicit"      # 隐性需求
    BOUNDARY = "boundary"      # 边界条件
    EXCEPTION = "exception"    # 异常场景
    NON_FUNCTIONAL = "non_functional"  # 非功能性需求


class TestMethod(str, Enum):
    """测试方法枚举"""
    EQUIVALENCE_CLASS = "equivalence_class"      # 等价类划分
    BOUNDARY_VALUE = "boundary_value"            # 边界值分析
    CAUSE_EFFECT = "cause_effect"                # 因果图法
    DECISION_TABLE = "decision_table"            # 判定表法
    SCENARIO = "scenario"                        # 场景法
    ORTHOGONAL = "orthogonal"                    # 正交实验法
    STATE_TRANSITION = "state_transition"        # 状态迁移法


class IterationStatus(str, Enum):
    """迭代状态枚举"""
    PENDING = "pending"             # 待开始
    ANALYSIS = "analysis"           # 需求分析中
    MINDMAP_GENERATED = "mindmap_generated"  # 思维导图已生成
    MINDMAP_CONFIRMED = "mindmap_confirmed"  # 思维导图已确认
    TESTCASES_GENERATED = "testcases_generated"  # 测试用例已生成
    FEEDBACK_COLLECTED = "feedback_collected"  # 反馈已收集
    COMPLETED = "completed"         # 已完成


class QualityScore(BaseModel):
    """质量评分模型"""
    completeness: float = Field(default=0.0, ge=0.0, le=1.0, description="完整性评分")
    accuracy: float = Field(default=0.0, ge=0.0, le=1.0, description="准确性评分")
    coverage: float = Field(default=0.0, ge=0.0, le=1.0, description="覆盖率评分")
    overall: float = Field(default=0.0, ge=0.0, le=1.0, description="综合评分")
    details: dict = Field(default_factory=dict, description="评分详情")


class AnalyzedNeed(BaseModel):
    """分析后的需求条目"""
    need_id: str = Field(..., description="需求条目ID")
    description: str = Field(..., description="需求描述")
    need_type: NeedType = Field(..., description="需求类型")
    priority: str = Field(default="P1", description="优先级")
    related_modules: List[str] = Field(default_factory=list, description="关联模块")
    risks: List[str] = Field(default_factory=list, description="潜在风险")
    acceptance_criteria: List[str] = Field(default_factory=list, description="验收标准")
    dependencies: List[str] = Field(default_factory=list, description="依赖项")
    test_points: List[str] = Field(default_factory=list, description="初步测试点")


class DeepAnalysisResult(BaseModel):
    """深度需求分析结果"""
    analysis_id: str = Field(..., description="分析ID")
    source_document: str = Field(default="", description="源文档名称")
    document_summary: str = Field(default="", description="文档摘要")
    
    # 分类需求
    explicit_needs: List[AnalyzedNeed] = Field(default_factory=list, description="显性需求")
    implicit_needs: List[AnalyzedNeed] = Field(default_factory=list, description="隐性需求")
    boundary_conditions: List[AnalyzedNeed] = Field(default_factory=list, description="边界条件")
    exception_scenarios: List[AnalyzedNeed] = Field(default_factory=list, description="异常场景")
    non_functional_needs: List[AnalyzedNeed] = Field(default_factory=list, description="非功能性需求")
    
    # 全局分析
    system_boundaries: List[str] = Field(default_factory=list, description="系统边界")
    key_entities: List[str] = Field(default_factory=list, description="核心实体")
    data_flows: List[str] = Field(default_factory=list, description="数据流向")
    integration_points: List[str] = Field(default_factory=list, description="集成点")
    constraints: List[str] = Field(default_factory=list, description="约束条件")
    assumptions: List[str] = Field(default_factory=list, description="假设条件")
    
    quality_score: QualityScore = Field(default_factory=QualityScore, description="分析质量评分")
    created_at: datetime = Field(default_factory=datetime.now, description="创建时间")


class MindMapNode(BaseModel):
    """思维导图节点"""
    node_id: str = Field(..., description="节点ID")
    parent_id: Optional[str] = Field(default=None, description="父节点ID")
    label: str = Field(..., description="节点标签")
    level: int = Field(default=0, description="层级深度")
    order: int = Field(default=0, description="同级排序")
    
    # 节点属性
    node_type: str = Field(default="test_point", description="节点类型: root/module/test_point/sub_point")
    priority: str = Field(default="P2", description="优先级")
    test_method: Optional[str] = Field(default=None, description="推荐测试方法")
    description: Optional[str] = Field(default=None, description="节点描述")
    risk_level: str = Field(default="low", description="风险等级: low/medium/high/critical")
    
    # 关联信息
    related_need_id: Optional[str] = Field(default=None, description="关联需求条目ID")
    tags: List[str] = Field(default_factory=list, description="标签")
    
    # 状态
    is_modified: bool = Field(default=False, description="是否被用户修改")
    is_deleted: bool = Field(default=False, description="是否被删除")
    children: List['MindMapNode'] = Field(default_factory=list, description="子节点")


class MindMap(BaseModel):
    """思维导图模型"""
    map_id: str = Field(..., description="思维导图ID")
    analysis_id: str = Field(..., description="关联分析ID")
    title: str = Field(default="测试点思维导图", description="导图标题")
    version: int = Field(default=1, description="版本号")
    iteration: int = Field(default=1, description="当前迭代次数")
    
    root_node: MindMapNode = Field(..., description="根节点")
    total_nodes: int = Field(default=0, description="总节点数")
    
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)
    
    model_config = ConfigDict(arbitrary_types_allowed=True)


class TestCaseGenerationInput(BaseModel):
    """测试用例生成输入"""
    mind_map: MindMap = Field(..., description="已确认的思维导图")
    test_methods: List[TestMethod] = Field(
        default_factory=lambda: [
            TestMethod.EQUIVALENCE_CLASS,
            TestMethod.BOUNDARY_VALUE,
            TestMethod.CAUSE_EFFECT,
        ],
        description="应用的测试方法"
    )
    iteration: int = Field(default=1, description="当前迭代次数")


class IterationRecord(BaseModel):
    """迭代记录"""
    record_id: str = Field(..., description="记录ID")
    analysis_id: str = Field(..., description="关联分析ID")
    iteration: int = Field(..., description="迭代次数")
    status: IterationStatus = Field(default=IterationStatus.PENDING, description="当前状态")
    
    # 各阶段产出
    analysis_result: Optional[DeepAnalysisResult] = Field(default=None, description="需求分析结果")
    mind_map_snapshot: Optional[dict] = Field(default=None, description="思维导图快照")
    test_cases: Optional[List[dict]] = Field(default=None, description="生成的测试用例")
    
    # 反馈与优化
    user_feedback: Optional[str] = Field(default=None, description="用户反馈")
    improvements: List[str] = Field(default_factory=list, description="本轮改进项")
    quality_score: QualityScore = Field(default_factory=QualityScore, description="本轮质量评分")
    
    created_at: datetime = Field(default_factory=datetime.now)
    completed_at: Optional[datetime] = Field(default=None, description="完成时间")
    
    model_config = ConfigDict(arbitrary_types_allowed=True)


class IterationFeedback(BaseModel):
    """迭代反馈"""
    iteration_id: str = Field(..., description="迭代ID")
    feedback: str = Field(..., description="反馈内容")
    rating: int = Field(default=3, ge=1, le=5, description="满意度评分 1-5")
    specific_issues: List[str] = Field(default_factory=list, description="具体问题")
    desired_improvements: List[str] = Field(default_factory=list, description="期望改进")


class WorkflowResponse(BaseModel):
    """工作流响应模型"""
    success: bool = Field(..., description="是否成功")
    message: str = Field(default="", description="消息")
    analysis_id: Optional[str] = Field(default=None, description="分析ID")
    iteration: Optional[int] = Field(default=None, description="当前迭代次数")
    status: Optional[str] = Field(default=None, description="当前状态")
    data: Optional[dict] = Field(default=None, description="返回数据")
    next_steps: List[str] = Field(default_factory=list, description="下一步操作建议")
"""
工作流状态管理
定义工作流执行过程中的状态和数据结构
"""
from typing import Any, Dict, List, Optional
from datetime import datetime
from enum import Enum
from pydantic import BaseModel, ConfigDict, Field

from core.models.requirement import Requirement
from core.models.testcase import TestCase
from core.models.bug import Bug


class WorkflowStatus(str, Enum):
    """工作流状态枚举"""
    PENDING = "pending"        # 等待开始
    RUNNING = "running"        # 运行中
    COMPLETED = "completed"    # 已完成
    FAILED = "failed"         # 失败
    CANCELLED = "cancelled"    # 已取消
    PAUSED = "paused"         # 已暂停


class WorkflowStage(str, Enum):
    """工作流阶段枚举"""
    PARSING = "parsing"                    # 需求解析阶段
    GENERATING = "generating"              # 用例生成阶段
    BUG_CORRELATING = "bug_correlating"    # BUG关联阶段
    CHANGE_DETECTING = "change_detecting"  # 变更检测阶段
    FINALIZING = "finalizing"              # 最终处理阶段


class StageStatus(BaseModel):
    """阶段状态"""
    stage: WorkflowStage
    status: WorkflowStatus = WorkflowStatus.PENDING
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    error: Optional[str] = None
    metrics: Dict[str, Any] = Field(default_factory=dict)
    
    def start(self):
        """开始阶段"""
        self.status = WorkflowStatus.RUNNING
        self.start_time = datetime.now()
    
    def complete(self, metrics: Optional[Dict[str, Any]] = None):
        """完成阶段"""
        self.status = WorkflowStatus.COMPLETED
        self.end_time = datetime.now()
        if metrics:
            self.metrics = metrics
    
    def fail(self, error: str):
        """阶段失败"""
        self.status = WorkflowStatus.FAILED
        self.end_time = datetime.now()
        self.error = error
    
    def get_duration(self) -> Optional[float]:
        """获取阶段耗时（秒）"""
        if self.start_time and self.end_time:
            return (self.end_time - self.start_time).total_seconds()
        return None


class WorkflowState(BaseModel):
    """
    工作流状态
    
    管理整个测试生成工作流程的状态和数据
    """
    workflow_id: str = Field(..., description="工作流ID")
    requirement_id: Optional[str] = Field(None, description="需求ID")
    project_id: Optional[str] = Field(None, description="项目ID")
    status: WorkflowStatus = WorkflowStatus.PENDING
    current_stage: Optional[WorkflowStage] = None
    
    # 各阶段状态
    parsing_stage: StageStatus = Field(
        default_factory=lambda: StageStatus(stage=WorkflowStage.PARSING)
    )
    generating_stage: StageStatus = Field(
        default_factory=lambda: StageStatus(stage=WorkflowStage.GENERATING)
    )
    bug_correlating_stage: StageStatus = Field(
        default_factory=lambda: StageStatus(stage=WorkflowStage.BUG_CORRELATING)
    )
    change_detecting_stage: StageStatus = Field(
        default_factory=lambda: StageStatus(stage=WorkflowStage.CHANGE_DETECTING)
    )
    finalizing_stage: StageStatus = Field(
        default_factory=lambda: StageStatus(stage=WorkflowStage.FINALIZING)
    )
    
    # 数据存储
    requirement: Optional[Requirement] = Field(None, description="解析后的需求")
    test_cases: List[TestCase] = Field(default_factory=list, description="生成的测试用例")
    exception_cases: List[TestCase] = Field(default_factory=list, description="异常测试用例")
    similar_bugs: List[Dict[str, Any]] = Field(default_factory=list, description="相似BUG")
    change_result: Optional[Dict[str, Any]] = Field(None, description="变更检测结果")
    
    # 错误信息
    error_message: Optional[str] = None
    error_stage: Optional[WorkflowStage] = None
    
    # 时间戳
    created_at: datetime = Field(default_factory=datetime.now)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    
    def get_stage_status(self, stage: WorkflowStage) -> StageStatus:
        """获取指定阶段的状态"""
        stage_map = {
            WorkflowStage.PARSING: self.parsing_stage,
            WorkflowStage.GENERATING: self.generating_stage,
            WorkflowStage.BUG_CORRELATING: self.bug_correlating_stage,
            WorkflowStage.CHANGE_DETECTING: self.change_detecting_stage,
            WorkflowStage.FINALIZING: self.finalizing_stage
        }
        return stage_map.get(stage)
    
    def start(self):
        """开始工作流"""
        self.status = WorkflowStatus.RUNNING
        self.started_at = datetime.now()
    
    def complete(self):
        """完成工作流"""
        self.status = WorkflowStatus.COMPLETED
        self.completed_at = datetime.now()
    
    def fail(self, error: str, stage: Optional[WorkflowStage] = None):
        """工作流失败"""
        self.status = WorkflowStatus.FAILED
        self.completed_at = datetime.now()
        self.error_message = error
        if stage:
            self.error_stage = stage
            self.get_stage_status(stage).fail(error)
    
    def get_total_duration(self) -> Optional[float]:
        """获取总耗时（秒）"""
        if self.started_at and self.completed_at:
            return (self.completed_at - self.started_at).total_seconds()
        return None
    
    def get_summary(self) -> Dict[str, Any]:
        """获取工作流摘要"""
        return {
            "workflow_id": self.workflow_id,
            "status": self.status.value,
            "current_stage": self.current_stage.value if self.current_stage else None,
            "requirement_id": self.requirement_id,
            "total_test_cases": len(self.test_cases) + len(self.exception_cases),
            "parsing_duration": self.parsing_stage.get_duration(),
            "generating_duration": self.generating_stage.get_duration(),
            "bug_correlating_duration": self.bug_correlating_stage.get_duration(),
            "total_duration": self.get_total_duration(),
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None
        }


class WorkflowConfig(BaseModel):
    """工作流配置"""
    enable_parsing: bool = True                      # 启用需求解析
    enable_generation: bool = True                  # 启用用例生成
    enable_bug_correlation: bool = True              # 启用BUG关联
    enable_change_detection: bool = False           # 启用变更检测（仅当有历史版本时）
    
    # 用例生成配置
    test_methods: List[str] = Field(
        default=["equivalence_class", "boundary_value", "scenario"],
        description="启用的测试方法"
    )
    priority_filter: List[str] = Field(default=[], description="优先级过滤")
    
    # BUG关联配置
    max_similar_bugs: int = 10                       # 最大关联BUG数量
    min_similarity_score: float = 0.5              # 最小相似度分数
    
    # 执行配置
    max_retries: int = 3                            # 最大重试次数
    timeout: int = 600                              # 超时时间（秒）
    
    model_config = ConfigDict(use_enum_values=True)


class WorkflowResult(BaseModel):
    """工作流执行结果"""
    workflow_id: str
    status: WorkflowStatus
    requirement_id: Optional[str]
    
    # 统计数据
    total_test_cases: int
    test_cases_by_method: Dict[str, int]
    exception_cases_count: int
    similar_bugs_count: int
    
    # 风险评估
    risk_level: Optional[str] = None
    risk_factors: List[str] = Field(default_factory=list)
    
    # 变更检测（如果有）
    change_detected: bool = False
    affected_test_cases_count: int = 0
    
    # 执行信息
    total_duration: Optional[float]
    stage_durations: Dict[str, float] = Field(default_factory=dict)
    errors: List[str] = Field(default_factory=list)
    
    # 数据文件
    test_cases: List[TestCase] = Field(default_factory=list)
    similar_bugs: List[Dict[str, Any]] = Field(default_factory=list)
    
    def to_summary(self) -> Dict[str, Any]:
        """转换为摘要"""
        return {
            "workflow_id": self.workflow_id,
            "status": self.status.value,
            "requirement_id": self.requirement_id,
            "total_test_cases": self.total_test_cases,
            "exception_cases_count": self.exception_cases_count,
            "risk_level": self.risk_level,
            "change_detected": self.change_detected,
            "affected_test_cases_count": self.affected_test_cases_count,
            "total_duration": self.total_duration,
            "errors": self.errors
        }
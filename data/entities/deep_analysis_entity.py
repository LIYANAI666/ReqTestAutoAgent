"""
深度需求分析数据库实体

存储需求分析、思维导图和迭代记录的持久化数据。
"""
from typing import Any, Dict
from datetime import datetime
from sqlalchemy import Column, String, Text, DateTime, JSON, Integer, Float

from data.database import Base


class DeepAnalysisEntity(Base):
    """深度需求分析记录"""
    __tablename__ = "deep_analysis_records"

    id = Column(String(36), primary_key=True, index=True)
    analysis_id = Column(String(50), unique=True, index=True, nullable=False)
    user_id = Column(String(50), nullable=False, index=True)

    # 源文档信息
    source_document = Column(String(500))
    source_text = Column(Text)  # 原始需求文本
    document_summary = Column(Text)  # 文档摘要

    # 分析结果（JSON存储）
    analysis_result = Column(JSON)  # DeepAnalysisResult的序列化数据

    # 质量评分
    quality_score = Column(Float, default=0.0)
    quality_details = Column(JSON)

    # 状态
    status = Column(String(30), default="pending")
    current_iteration = Column(Integer, default=0)
    max_iterations = Column(Integer, default=3)

    # 时间戳
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<DeepAnalysis {self.analysis_id}: iter={self.current_iteration}>"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "analysis_id": self.analysis_id,
            "user_id": self.user_id,
            "source_document": self.source_document,
            "document_summary": self.document_summary,
            "analysis_result": self.analysis_result,
            "quality_score": self.quality_score,
            "quality_details": self.quality_details,
            "status": self.status,
            "current_iteration": self.current_iteration,
            "max_iterations": self.max_iterations,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class MindMapEntity(Base):
    """思维导图存储"""
    __tablename__ = "mind_maps"

    id = Column(String(36), primary_key=True, index=True)
    map_id = Column(String(50), unique=True, index=True, nullable=False)
    analysis_id = Column(String(50), index=True, nullable=False)
    user_id = Column(String(50), nullable=False, index=True)

    # 导图信息
    title = Column(String(500))
    version = Column(Integer, default=1)
    iteration = Column(Integer, default=1)

    # 导图数据（JSON存储完整的树形结构）
    map_data = Column(JSON)  # MindMap的序列化数据
    total_nodes = Column(Integer, default=0)

    # 状态
    is_confirmed = Column(Integer, default=0)  # 0=未确认, 1=已确认

    # 时间戳
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<MindMap {self.map_id}: v{self.version}, nodes={self.total_nodes}>"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "map_id": self.map_id,
            "analysis_id": self.analysis_id,
            "user_id": self.user_id,
            "title": self.title,
            "version": self.version,
            "iteration": self.iteration,
            "map_data": self.map_data,
            "total_nodes": self.total_nodes,
            "is_confirmed": bool(self.is_confirmed),
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class IterationRecordEntity(Base):
    """迭代记录存储"""
    __tablename__ = "iteration_records"

    id = Column(String(36), primary_key=True, index=True)
    record_id = Column(String(50), unique=True, index=True, nullable=False)
    analysis_id = Column(String(50), index=True, nullable=False)
    user_id = Column(String(50), nullable=False, index=True)

    # 迭代信息
    iteration = Column(Integer, nullable=False)
    status = Column(String(30), default="pending")

    # 各阶段产出（JSON存储）
    analysis_snapshot = Column(JSON)  # 分析结果快照
    mind_map_snapshot = Column(JSON)  # 思维导图快照
    test_cases = Column(JSON)  # 测试用例列表

    # 反馈与优化
    user_feedback = Column(Text)  # 用户反馈
    feedback_rating = Column(Integer, default=0)  # 反馈评分
    improvements = Column(JSON)  # 改进项列表
    quality_score = Column(Float, default=0.0)
    quality_details = Column(JSON)

    # 时间戳
    created_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime)

    def __repr__(self):
        return f"<IterationRecord {self.record_id}: iter={self.iteration}, status={self.status}>"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "record_id": self.record_id,
            "analysis_id": self.analysis_id,
            "user_id": self.user_id,
            "iteration": self.iteration,
            "status": self.status,
            "analysis_snapshot": self.analysis_snapshot,
            "mind_map_snapshot": self.mind_map_snapshot,
            "test_cases": self.test_cases,
            "user_feedback": self.user_feedback,
            "feedback_rating": self.feedback_rating,
            "improvements": self.improvements,
            "quality_score": self.quality_score,
            "quality_details": self.quality_details,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
        }
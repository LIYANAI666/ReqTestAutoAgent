"""
变更检测Agent模块
提供需求变更检测功能
"""

from .change_detection_agent import (
    ChangeDetectionAgent,
    ChangeType,
    ChangeImpact,
    ChangeDetectionResult
)

__all__ = [
    "ChangeDetectionAgent",
    "ChangeType",
    "ChangeImpact",
    "ChangeDetectionResult"
]
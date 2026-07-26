"""
Agent模块
包含需求解析、用例生成、BUG关联等Agent
"""

__version__ = "1.0.0"

from .base import (
    BaseAgent,
    AsyncBaseAgent,
    AgentStatus,
    AgentResult,
    AgentContext
)

__all__ = [
    "BaseAgent",
    "AsyncBaseAgent",
    "AgentStatus",
    "AgentResult",
    "AgentContext"
]
"""
SSE（Server-Sent Events）流式响应支持
为Agent工作流提供实时进度推送能力
"""
import json
import asyncio
from typing import Any, AsyncGenerator, Dict, Optional
from enum import Enum

from utils.logger import get_logger

logger = get_logger(__name__)


class SSEEventType(str, Enum):
    """SSE事件类型"""
    STAGE_START = "stage_start"       # 阶段开始
    STAGE_PROGRESS = "stage_progress"  # 阶段进度
    STAGE_COMPLETE = "stage_complete"  # 阶段完成
    STAGE_ERROR = "stage_error"       # 阶段错误
    WORKFLOW_START = "workflow_start"  # 工作流开始
    WORKFLOW_COMPLETE = "workflow_complete"  # 工作流完成
    WORKFLOW_ERROR = "workflow_error"  # 工作流错误
    LOG = "log"                       # 日志消息
    RESULT = "result"                 # 结果数据


class SSEEvent:
    """SSE事件"""
    
    def __init__(
        self,
        event_type: SSEEventType,
        data: Dict[str, Any],
        event_id: Optional[str] = None
    ):
        self.event_type = event_type
        self.data = data
        self.event_id = event_id
    
    def to_sse_string(self) -> str:
        """转换为SSE格式字符串"""
        lines = []
        if self.event_id:
            lines.append(f"id: {self.event_id}")
        lines.append(f"event: {self.event_type.value}")
        lines.append(f"data: {json.dumps(self.data, ensure_ascii=False)}")
        lines.append("")  # 空行表示事件结束
        return "\n".join(lines)


class SSEStreamManager:
    """
    SSE流管理器
    
    管理Agent工作流的SSE事件推送，支持：
    - 阶段级别事件推送
    - 进度百分比推送
    - 日志实时推送
    - 最终结果推送
    """
    
    def __init__(self):
        self._listeners: Dict[str, asyncio.Queue] = {}
    
    def register(self, stream_id: str) -> asyncio.Queue:
        """注册新的SSE监听器"""
        queue: asyncio.Queue = asyncio.Queue()
        self._listeners[stream_id] = queue
        return queue
    
    def unregister(self, stream_id: str):
        """注销SSE监听器"""
        self._listeners.pop(stream_id, None)
    
    async def send_event(self, stream_id: str, event: SSEEvent):
        """发送事件到指定流"""
        queue = self._listeners.get(stream_id)
        if queue:
            await queue.put(event)
    
    async def broadcast(self, event: SSEEvent):
        """广播事件到所有监听器"""
        for queue in self._listeners.values():
            await queue.put(event)
    
    async def send_stage_start(self, stream_id: str, stage: str, total: int = 0):
        """发送阶段开始事件"""
        await self.send_event(stream_id, SSEEvent(
            event_type=SSEEventType.STAGE_START,
            data={"stage": stage, "total": total, "progress": 0}
        ))
    
    async def send_stage_progress(
        self, stream_id: str, stage: str, current: int, total: int,
        message: str = ""
    ):
        """发送阶段进度事件"""
        progress = int(current / max(total, 1) * 100)
        await self.send_event(stream_id, SSEEvent(
            event_type=SSEEventType.STAGE_PROGRESS,
            data={
                "stage": stage,
                "current": current,
                "total": total,
                "progress": progress,
                "message": message
            }
        ))
    
    async def send_stage_complete(
        self, stream_id: str, stage: str, result: Optional[Dict[str, Any]] = None
    ):
        """发送阶段完成事件"""
        await self.send_event(stream_id, SSEEvent(
            event_type=SSEEventType.STAGE_COMPLETE,
            data={
                "stage": stage,
                "progress": 100,
                "result": result or {}
            }
        ))
    
    async def send_stage_error(self, stream_id: str, stage: str, error: str):
        """发送阶段错误事件"""
        await self.send_event(stream_id, SSEEvent(
            event_type=SSEEventType.STAGE_ERROR,
            data={"stage": stage, "error": error}
        ))
    
    async def send_workflow_start(self, stream_id: str, workflow_id: str, stages: list):
        """发送工作流开始事件"""
        await self.send_event(stream_id, SSEEvent(
            event_type=SSEEventType.WORKFLOW_START,
            data={"workflow_id": workflow_id, "stages": stages}
        ))
    
    async def send_workflow_complete(self, stream_id: str, workflow_id: str, result: dict):
        """发送工作流完成事件"""
        await self.send_event(stream_id, SSEEvent(
            event_type=SSEEventType.WORKFLOW_COMPLETE,
            data={"workflow_id": workflow_id, "result": result}
        ))
    
    async def send_workflow_error(self, stream_id: str, workflow_id: str, error: str):
        """发送工作流错误事件"""
        await self.send_event(stream_id, SSEEvent(
            event_type=SSEEventType.WORKFLOW_ERROR,
            data={"workflow_id": workflow_id, "error": error}
        ))
    
    async def send_log(self, stream_id: str, level: str, message: str):
        """发送日志事件"""
        await self.send_event(stream_id, SSEEvent(
            event_type=SSEEventType.LOG,
            data={"level": level, "message": message}
        ))


# 全局SSE管理器实例
_sse_manager: Optional[SSEStreamManager] = None


def get_sse_manager() -> SSEStreamManager:
    """获取全局SSE管理器"""
    global _sse_manager
    if _sse_manager is None:
        _sse_manager = SSEStreamManager()
    return _sse_manager


async def sse_event_generator(
    stream_id: str,
    manager: SSEStreamManager,
    heartbeat_interval: float = 15.0
) -> AsyncGenerator[str, None]:
    """
    SSE事件生成器（用于FastAPI StreamingResponse）
    
    Args:
        stream_id: 流ID
        manager: SSE管理器
        heartbeat_interval: 心跳间隔（秒）
    
    Yields:
        SSE格式字符串
    """
    queue = manager.register(stream_id)
    
    try:
        while True:
            try:
                event = await asyncio.wait_for(queue.get(), timeout=heartbeat_interval)
                yield event.to_sse_string() + "\n\n"
            except asyncio.TimeoutError:
                # 心跳
                yield f": heartbeat\n\n"
    except asyncio.CancelledError:
        pass
    finally:
        manager.unregister(stream_id)
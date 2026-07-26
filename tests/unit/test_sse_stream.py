"""
SSE流式输出单元测试 - 第3轮优化
"""
import pytest
import asyncio
import json

from api.sse_stream import (
    SSEEvent,
    SSEEventType,
    SSEStreamManager,
    get_sse_manager,
    sse_event_generator,
)


class TestSSEEvent:
    """SSE事件测试"""

    def test_event_creation(self):
        """测试事件创建"""
        event = SSEEvent(
            event_type=SSEEventType.STAGE_START,
            data={"stage": "test", "total": 5}
        )
        assert event.event_type == SSEEventType.STAGE_START
        assert event.data["stage"] == "test"
        assert event.data["total"] == 5

    def test_event_with_id(self):
        """测试带ID的事件"""
        event = SSEEvent(
            event_type=SSEEventType.LOG,
            data={"message": "test"},
            event_id="evt-001"
        )
        assert event.event_id == "evt-001"

    def test_to_sse_string(self):
        """测试SSE格式转换"""
        event = SSEEvent(
            event_type=SSEEventType.STAGE_COMPLETE,
            data={"stage": "done", "progress": 100}
        )
        sse_str = event.to_sse_string()

        assert "event: stage_complete" in sse_str
        assert "data:" in sse_str
        assert "stage" in sse_str
        assert sse_str.endswith("\n\n") or sse_str.endswith("\n")

    def test_to_sse_string_with_id(self):
        """测试带ID的SSE格式"""
        event = SSEEvent(
            event_type=SSEEventType.LOG,
            data={"msg": "test"},
            event_id="evt-001"
        )
        sse_str = event.to_sse_string()

        assert "id: evt-001" in sse_str

    def test_sse_string_json_parsable(self):
        """测试SSE数据可JSON解析"""
        event = SSEEvent(
            event_type=SSEEventType.RESULT,
            data={"key": "value", "count": 42}
        )
        sse_str = event.to_sse_string()

        # 提取data行
        for line in sse_str.split("\n"):
            if line.startswith("data: "):
                data_json = line[6:]
                parsed = json.loads(data_json)
                assert parsed["key"] == "value"
                assert parsed["count"] == 42

    def test_sse_string_chinese(self):
        """测试中文内容SSE格式"""
        event = SSEEvent(
            event_type=SSEEventType.STAGE_PROGRESS,
            data={"stage": "生成中", "progress": 50, "message": "正在生成测试用例..."}
        )
        sse_str = event.to_sse_string()

        assert "生成中" in sse_str
        assert "测试用例" in sse_str


class TestSSEStreamManager:
    """SSE流管理器测试"""

    def test_register_listener(self):
        """测试注册监听器"""
        manager = SSEStreamManager()
        queue = manager.register("stream-1")

        assert queue is not None
        assert "stream-1" in manager._listeners

    def test_unregister_listener(self):
        """测试注销监听器"""
        manager = SSEStreamManager()
        manager.register("stream-1")
        manager.unregister("stream-1")

        assert "stream-1" not in manager._listeners

    @pytest.mark.asyncio
    async def test_send_event(self):
        """测试发送事件"""
        manager = SSEStreamManager()
        queue = manager.register("stream-1")

        event = SSEEvent(
            event_type=SSEEventType.LOG,
            data={"message": "test log"}
        )
        await manager.send_event("stream-1", event)

        # 从队列读取
        received = await asyncio.wait_for(queue.get(), timeout=1.0)
        assert received.event_type == SSEEventType.LOG
        assert received.data["message"] == "test log"

    @pytest.mark.asyncio
    async def test_send_stage_start(self):
        """测试发送阶段开始事件"""
        manager = SSEStreamManager()
        queue = manager.register("stream-1")

        await manager.send_stage_start("stream-1", "parsing", 10)

        event = await asyncio.wait_for(queue.get(), timeout=1.0)
        assert event.event_type == SSEEventType.STAGE_START
        assert event.data["stage"] == "parsing"
        assert event.data["total"] == 10
        assert event.data["progress"] == 0

    @pytest.mark.asyncio
    async def test_send_stage_progress(self):
        """测试发送阶段进度事件"""
        manager = SSEStreamManager()
        queue = manager.register("stream-1")

        await manager.send_stage_progress("stream-1", "generating", 5, 10, "生成中...")

        event = await asyncio.wait_for(queue.get(), timeout=1.0)
        assert event.event_type == SSEEventType.STAGE_PROGRESS
        assert event.data["progress"] == 50  # 5/10 = 50%
        assert event.data["message"] == "生成中..."

    @pytest.mark.asyncio
    async def test_send_stage_complete(self):
        """测试发送阶段完成事件"""
        manager = SSEStreamManager()
        queue = manager.register("stream-1")

        await manager.send_stage_complete("stream-1", "parsing", {"id": "req-001"})

        event = await asyncio.wait_for(queue.get(), timeout=1.0)
        assert event.event_type == SSEEventType.STAGE_COMPLETE
        assert event.data["progress"] == 100
        assert event.data["result"]["id"] == "req-001"

    @pytest.mark.asyncio
    async def test_send_stage_error(self):
        """测试发送阶段错误事件"""
        manager = SSEStreamManager()
        queue = manager.register("stream-1")

        await manager.send_stage_error("stream-1", "generating", "生成失败")

        event = await asyncio.wait_for(queue.get(), timeout=1.0)
        assert event.event_type == SSEEventType.STAGE_ERROR
        assert event.data["error"] == "生成失败"

    @pytest.mark.asyncio
    async def test_send_workflow_lifecycle(self):
        """测试工作流生命周期"""
        manager = SSEStreamManager()
        queue = manager.register("stream-1")

        # 开始
        await manager.send_workflow_start("stream-1", "wf-001", ["a", "b", "c"])
        event = await asyncio.wait_for(queue.get(), timeout=1.0)
        assert event.event_type == SSEEventType.WORKFLOW_START

        # 完成
        await manager.send_workflow_complete("stream-1", "wf-001", {"status": "ok"})
        event = await asyncio.wait_for(queue.get(), timeout=1.0)
        assert event.event_type == SSEEventType.WORKFLOW_COMPLETE

    @pytest.mark.asyncio
    async def test_send_log(self):
        """测试发送日志事件"""
        manager = SSEStreamManager()
        queue = manager.register("stream-1")

        await manager.send_log("stream-1", "info", "操作成功")

        event = await asyncio.wait_for(queue.get(), timeout=1.0)
        assert event.event_type == SSEEventType.LOG
        assert event.data["level"] == "info"
        assert event.data["message"] == "操作成功"

    @pytest.mark.asyncio
    async def test_broadcast(self):
        """测试广播事件"""
        manager = SSEStreamManager()
        q1 = manager.register("s1")
        q2 = manager.register("s2")

        event = SSEEvent(event_type=SSEEventType.LOG, data={"msg": "broadcast"})
        await manager.broadcast(event)

        e1 = await asyncio.wait_for(q1.get(), timeout=1.0)
        e2 = await asyncio.wait_for(q2.get(), timeout=1.0)

        assert e1.data["msg"] == "broadcast"
        assert e2.data["msg"] == "broadcast"


class TestGetSSEManager:
    """SSE管理器单例测试"""

    def test_singleton(self):
        """测试单例模式"""
        m1 = get_sse_manager()
        m2 = get_sse_manager()
        assert m1 is m2


class TestSSEEventGenerator:
    """SSE事件生成器测试"""

    @pytest.mark.asyncio
    async def test_event_generator(self):
        """测试事件生成器"""
        manager = SSEStreamManager()
        stream_id = "test-stream"

        # 先发送一个事件
        async def send_event():
            await asyncio.sleep(0.1)
            await manager.send_log(stream_id, "info", "test message")

        asyncio.create_task(send_event())

        # 读取事件
        events = []
        async for sse_str in sse_event_generator(stream_id, manager, heartbeat_interval=0.5):
            if sse_str.strip():
                events.append(sse_str)
            if len(events) >= 1:
                break

        assert len(events) >= 1
        assert "test message" in events[0]
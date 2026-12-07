"""站内通知中心回归测试

覆盖：列表/未读/已读/删除/清空、用户隔离、工作流状态到通知的映射与去重。
"""
import pytest
from sqlalchemy import text

from services.notification_service import NotificationService, get_notification_service

API = "/api/v1/notifications"
OTHER_USER = "test-user-002"


@pytest.fixture(autouse=True)
def clean_notifications():
    """通知表不参与 conftest 的公共清理，这里单独清一遍，避免用例互相污染。"""
    from data.database import get_session

    session = get_session()
    try:
        session.execute(text("DELETE FROM notifications"))
        session.commit()
    finally:
        session.close()
    yield


def _seed(user_id: str, count: int = 3, level: str = "info"):
    service = get_notification_service()
    for index in range(count):
        service.notify(
            user_id,
            category="task",
            kind="task.completed",
            level=level,
            title=f"通知 {index}",
            content="内容",
            params={"saved": index},
        )


def test_list_returns_only_current_user(client):
    """只能看到自己的通知。"""
    _seed("test-user-001", 2)
    _seed(OTHER_USER, 5)

    body = client.get(API).json()
    assert body["success"] is True
    assert body["data"]["total"] == 2
    assert body["data"]["unread"] == 2
    assert all(item["title"].startswith("通知") for item in body["data"]["items"])


def test_unread_count_and_mark_read(client):
    """单条已读后未读数递减。"""
    _seed("test-user-001", 3)
    items = client.get(API).json()["data"]["items"]

    assert client.get(f"{API}/unread-count").json()["data"]["unread"] == 3

    target = items[0]["id"]
    assert client.post(f"{API}/{target}/read").json()["data"]["unread"] == 2
    assert client.get(f"{API}/unread-count").json()["data"]["unread"] == 2


def test_mark_read_batch_and_all(client):
    """批量已读与全部已读都能把未读清零。"""
    _seed("test-user-001", 4)
    ids = [item["id"] for item in client.get(API).json()["data"]["items"]][:2]

    assert client.post(f"{API}/read", json={"ids": ids}).json()["data"]["unread"] == 2
    assert client.post(f"{API}/read-all").json()["data"]["updated"] == 2
    assert client.get(f"{API}/unread-count").json()["data"]["unread"] == 0


def test_only_unread_filter(client):
    """only_unread=true 只返回未读。"""
    _seed("test-user-001", 3)
    first = client.get(API).json()["data"]["items"][0]["id"]
    client.post(f"{API}/{first}/read")

    body = client.get(API, params={"only_unread": True}).json()
    assert body["data"]["total"] == 2
    assert all(not item["is_read"] for item in body["data"]["items"])


def test_delete_and_clear_read(client):
    """删除单条、清空已读。"""
    _seed("test-user-001", 3)
    items = client.get(API).json()["data"]["items"]
    client.post(f"{API}/{items[0]['id']}/read")

    assert client.delete(f"{API}/{items[0]['id']}").status_code == 200
    assert client.get(API).json()["data"]["total"] == 2

    removed = client.delete(API).json()["data"]["removed"]
    assert removed == 0  # 剩余两条都是未读，不应被清空
    assert client.get(API).json()["data"]["total"] == 2


def test_cannot_touch_other_users_notification(client):
    """他人的通知按不存在处理（404），不是 403 —— 不泄露存在性。"""
    service = get_notification_service()
    foreign = service.notify(OTHER_USER, title="别人的通知", kind="system.info")

    assert client.post(f"{API}/{foreign['id']}/read").status_code == 404
    assert client.delete(f"{API}/{foreign['id']}").status_code == 404
    assert client.get(API).json()["data"]["total"] == 0


def test_task_completed_mapping():
    """完成态 → task.completed，带上入库条数与跳过条数。"""
    service = NotificationService()
    result = service.notify_task_result("test-user-001", {
        "task_id": "GR-1",
        "status": "completed",
        "metrics": [{"node": "persist_results", "saved": 12, "skipped_invalid": 3}],
        "validation": {"invalid": 3, "logic": {"conflict_count": 0}},
    })

    assert result is not None
    assert result["kind"] == "task.completed"
    assert result["level"] == "warning"  # 有跳过条数，按警告级别提示
    assert result["params"]["saved"] == 12
    assert result["params"]["skipped"] == 3
    assert result["action_kind"] == "view_cases"


def test_task_completed_clean_is_success():
    """全部通过校验时按成功级别。"""
    service = NotificationService()
    result = service.notify_task_result("test-user-001", {
        "task_id": "GR-2",
        "status": "completed",
        "metrics": [{"node": "persist_results", "saved": 5, "skipped_invalid": 0}],
        "validation": {"invalid": 0, "logic": {"conflict_count": 0}},
    })
    assert result["level"] == "success"


def test_task_failed_mapping():
    """失败态 → task.failed，透传错误码与可操作动作。"""
    service = NotificationService()
    result = service.notify_task_result("test-user-001", {
        "task_id": "GR-3",
        "status": "failed",
        "error_code": "insufficient_balance",
        "error_title": "余额不足",
        "error_hint": "请充值后重试",
        "error_action": "recharge",
    })

    assert result["kind"] == "task.failed"
    assert result["level"] == "error"
    assert result["params"]["code"] == "insufficient_balance"
    assert result["content"] == "请充值后重试"
    assert result["action_kind"] == "recharge"


def test_task_review_mapping():
    """中断等待人工审核 → task.review。"""
    service = NotificationService()
    result = service.notify_task_result("test-user-001", {
        "task_id": "GR-4",
        "status": "running",
        "interrupt": {"type": "mindmap_review"},
    })
    assert result["kind"] == "task.review"
    assert result["action_kind"] == "review_mindmap"


def test_same_task_kind_notified_once():
    """同一任务同一类型只写一次，避免轮询状态时刷屏。"""
    service = NotificationService()
    payload = {
        "task_id": "GR-5",
        "status": "completed",
        "metrics": [{"node": "persist_results", "saved": 1}],
    }
    assert service.notify_task_result("test-user-001", payload) is not None
    assert service.notify_task_result("test-user-001", payload) is None
    assert len(service.list_notifications("test-user-001")["items"]) == 1


def test_notify_swallows_errors(monkeypatch):
    """写通知失败不得抛异常（主流程不能因为通知挂掉）。"""
    service = NotificationService()

    def boom(*args, **kwargs):
        raise RuntimeError("db down")

    monkeypatch.setattr(
        "data.repositories.notification_repository.NotificationRepository.create", boom
    )
    assert service.notify("test-user-001", title="x") is None

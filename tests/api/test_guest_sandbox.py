"""访客沙箱重置回归测试。

访客是共享账号，每次「跳过登录」都应清空上一轮的业务数据，
否则新访客会看到上一个访客留下的项目/用例 —— 那不是「初始状态」。
"""
from config.settings import settings

GUEST_API = "/api/v1/auth/guest"


def _seed_guest_data():
    """造一套访客业务数据：项目 / 版本 / 资产 / 分析 / 用例 / 通知。"""
    from data import session_scope
    from core.models.base import Priority, TestCaseStatus
    from data.entities.automation_entity import AutomationCaseEntity
    from data.entities.notification_entity import NotificationEntity
    from data.entities.project_entity import ProjectEntity
    from data.entities.testcase_entity import TestCaseEntity
    from data.entities.version_entity import ProjectVersionEntity, VersionAssetEntity
    from data.entities.workflow_entity import WorkflowAnalysisEntity

    with session_scope() as session:
        session.add(
            ProjectEntity(project_id="PRJ-GUEST", name="上一轮留下的项目", user_id="U-GUEST0001")
        )
        session.add(
            ProjectVersionEntity(
                version_id="PV-GUEST", project_id="PRJ-GUEST", name="V1.0", user_id="U-GUEST0001"
            )
        )
        session.add(
            VersionAssetEntity(
                asset_id="VA-GUEST",
                project_id="PRJ-GUEST",
                version_id="PV-GUEST",
                kind="requirement",
                file_name="old.md",
                user_id="U-GUEST0001",
            )
        )
        session.add(
            WorkflowAnalysisEntity(id="AN-GUEST", analysis_id="AN-GUEST", user_id="U-GUEST0001")
        )
        session.add(
            AutomationCaseEntity(
                auto_id="AT-GUEST",
                user_id="U-GUEST0001",
                source_test_id="TC-GUEST",
                title="上一轮留下的自动化用例",
                steps=[],
            )
        )
        session.add(
            TestCaseEntity(
                test_id="TC-GUEST",
                title="上一轮留下的用例",
                test_type="functional",
                test_method="manual",
                priority=Priority.P1,
                status=TestCaseStatus.GENERATED,
                user_id="U-GUEST0001",
            )
        )
        session.add(
            NotificationEntity(
                id="N-GUEST",
                user_id="U-GUEST0001",
                category="system",
                kind="system.info",
                level="info",
                title="上一轮留下的通知",
            )
        )


def _count(table: str) -> int:
    from data import session_scope
    from sqlalchemy import text

    with session_scope() as session:
        return session.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar()


def _count_guest(table: str) -> int:
    """只统计访客账号的数据 —— 其他测试可能留下 test-user-001 的项目。"""
    from data import session_scope
    from sqlalchemy import text

    with session_scope() as session:
        return session.execute(
            text(f"SELECT COUNT(*) FROM {table} WHERE user_id = 'U-GUEST0001'")
        ).scalar()


def _clean_business_tables():
    """清理本测试专属的父表（conftest 的自动清理不含 projects / analyses / notifications）"""
    from data import session_scope
    from sqlalchemy import text

    with session_scope() as session:
        for table in ("projects", "workflow_analyses", "notifications"):
            session.execute(text(f"DELETE FROM {table}"))


def test_guest_login_clears_previous_business_data(client):
    """跳过登录会把上一轮留下的项目、版本、资产、分析、用例、通知全部清空。"""
    _seed_guest_data()
    assert _count_guest("projects") == 1
    assert _count_guest("test_cases") == 1

    body = client.post(GUEST_API).json()

    assert body["success"] is True
    assert _count_guest("projects") == 0
    assert _count_guest("project_versions") == 0
    assert _count_guest("version_assets") == 0
    assert _count_guest("workflow_analyses") == 0
    assert _count_guest("test_cases") == 0
    assert _count_guest("automation_cases") == 0
    assert _count_guest("notifications") == 0

    # 响应里带上清了多少，便于排查「数据怎么没了」
    reset = body["data"].get("sandbox_reset") or {}
    assert reset.get("projects") == 1
    assert reset.get("test_cases") == 1

    _clean_business_tables()


def test_guest_account_and_login_audit_survive_reset(client):
    """重置只清业务数据：账号还在，登录审计（login_logs）不该被删。"""
    _seed_guest_data()
    before_logs = _count("login_logs")

    body = client.post(GUEST_API).json()

    assert body["data"]["user"]["user_id"] == "U-GUEST0001"
    assert body["data"]["user"]["role"] == "guest"
    assert _count("users") >= 1
    # 本次登录会新增一条审计日志，绝不会变少
    assert _count("login_logs") >= before_logs

    _clean_business_tables()


def test_guest_reset_can_be_disabled(client, monkeypatch):
    """关掉开关后数据保留（需要累积演示数据的场景）。"""
    monkeypatch.setattr(settings, "GUEST_RESET_ON_LOGIN", False)
    _seed_guest_data()

    body = client.post(GUEST_API).json()

    assert body["success"] is True
    assert "sandbox_reset" not in (body["data"] or {})
    assert _count_guest("projects") == 1
    assert _count_guest("test_cases") == 1

    _clean_business_tables()


def test_clean_guest_has_nothing_to_reset(client):
    """空账号登录不应报错，也不返回空壳字段。"""
    _clean_business_tables()

    body = client.post(GUEST_API).json()

    assert body["success"] is True
    assert "sandbox_reset" not in (body["data"] or {})

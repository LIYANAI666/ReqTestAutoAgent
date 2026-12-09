"""访客沙箱清理：每次「跳过登录」清空访客账号的业务数据

为什么需要：访客是共享账号（``U-GUEST0001``），任何访客创建的项目、分析、脑图、
用例都会累积在同一个账号下，下一个访客进来看到的是上一个留下的东西 —— 那不是
「初始状态」。这里在签发 token 时清空，保证每次进入都是空白。

边界：
- 只清业务数据，**不删账号**（token 依赖账号存在），**不删登录审计**（``login_logs``）。
- 已知代价：访客重新登录后，自己刚创建的演示数据会消失；同一页面刷新不触发。
- 清理失败不阻断登录（调用方决定）：让访客进得来比数据干净更重要。
"""
from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import Any, Dict, List, Tuple

from data import session_scope
from data.entities.automation_entity import AutomationCaseEntity
from data.entities.mindmap_version_entity import MindMapVersionEntity
from data.entities.notification_entity import NotificationEntity
from data.entities.project_entity import ProjectEntity
from data.entities.testcase_entity import (
    TestCaseAuditEntity,
    TestCaseEntity,
    TestCaseVersionEntity,
    TestExecutionEntity,
    TestRunEntity,
    TestSuiteEntity,
)
from data.entities.version_entity import ProjectVersionEntity, VersionAssetEntity
from data.entities.workflow_entity import (
    WorkflowAnalysisEntity,
    WorkflowMindMapEntity,
    WorkflowTestCaseEntity,
)
from utils.logger import get_logger

logger = get_logger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
_DEFAULT_UPLOAD_ROOT = PROJECT_ROOT / "data" / "uploads" / "versions"

# 删除顺序必须「子 → 父」，避免留下孤儿记录
_DELETE_ORDER: List[Tuple[str, Any]] = [
    ("test_executions", TestExecutionEntity),
    ("test_runs", TestRunEntity),
    ("test_case_audits", TestCaseAuditEntity),
    ("test_case_versions", TestCaseVersionEntity),
    # 自动化用例派生自功能用例，必须早于 test_cases 清掉，
    # 否则新访客会看到上一个访客转化出的自动化用例
    ("automation_cases", AutomationCaseEntity),
    ("test_cases", TestCaseEntity),
    ("test_suites", TestSuiteEntity),
    ("workflow_test_cases", WorkflowTestCaseEntity),
    ("mindmap_versions", MindMapVersionEntity),
    ("workflow_mind_maps", WorkflowMindMapEntity),
    ("workflow_analyses", WorkflowAnalysisEntity),
    ("version_assets", VersionAssetEntity),
    ("project_versions", ProjectVersionEntity),
    ("projects", ProjectEntity),
    ("notifications", NotificationEntity),
]

# 没有 ORM 实体的关联表，用 SQL 一并清掉（正常为空，防止历史遗留）
_RAW_DELETES = [
    ("suite_case_relations", "DELETE FROM suite_case_relations WHERE user_id = :uid"),
]


def _upload_root() -> Path:
    """与 version_service 保持一致：允许环境变量改目录（测试用）"""
    custom = os.environ.get("VERSION_UPLOAD_ROOT")
    return Path(custom) if custom else _DEFAULT_UPLOAD_ROOT


def reset_guest_sandbox(user_id: str) -> Dict[str, int]:
    """清空指定账号的全部业务数据，返回 {表名: 删除条数}。

    空账号返回 ``{}``，不产生任何写操作。
    """
    if not user_id:
        return {}

    counts: Dict[str, int] = {}
    project_ids: List[str] = []

    with session_scope() as session:
        project_ids = [
            row[0]
            for row in session.query(ProjectEntity.project_id)
            .filter(ProjectEntity.user_id == user_id)
            .all()
        ]
        for table, model in _DELETE_ORDER:
            deleted = (
                session.query(model)
                .filter(model.user_id == user_id)
                .delete(synchronize_session=False)
            )
            if deleted:
                counts[table] = deleted
        for table, sql in _RAW_DELETES:
            # text() 需要显式导入；放在循环里避免顶部再挂一个依赖
            from sqlalchemy import text

            deleted = session.execute(text(sql), {"uid": user_id}).rowcount
            if deleted:
                counts[table] = deleted
        session.flush()

    # 媒体文件不在库内，单独清；失败只影响磁盘残留，不影响数据一致性
    for project_id in project_ids:
        target = _upload_root() / project_id
        try:
            if target.is_dir():
                shutil.rmtree(target)
        except OSError as exc:  # pragma: no cover - 权限类异常难以稳定构造
            logger.warning(f"清理访客上传目录失败 {target}: {exc}")

    if counts:
        logger.info(f"访客沙箱已重置 {user_id}：{counts}")
    return counts

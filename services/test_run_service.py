"""测试执行批次服务：JUnit XML 结果导入与批次统计重算"""
import re
import xml.etree.ElementTree as ET
from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from core.models.base import Status
from data.entities.testcase_entity import TestCaseEntity, TestExecutionEntity, TestRunEntity
from data.repositories.testcase_repository import TestExecutionRepository, TestRunRepository
from utils.logger import get_logger

logger = get_logger(__name__)

# JUnit 文件大小上限（5MB），避免超大文件占用内存
MAX_JUNIT_BYTES = 5 * 1024 * 1024
# 直接拒绝带 DTD 的文档，规避外部实体与实体膨胀攻击
FORBIDDEN_XML_MARKERS = (b"<!DOCTYPE", b"<!ENTITY")
# 执行明细中未匹配用例回传条数上限
MAX_UNMATCHED_RETURNED = 50
# 文本字段截断长度
MAX_TEXT_LENGTH = 2000

_EXECUTION_ID_PATTERN = re.compile(r"^TE-(\d+)$")


class TestRunImportError(ValueError):
    """JUnit 导入过程中的可预期错误（由路由转换为 400）"""


def recalculate_run_stats(session: Session, run: TestRunEntity) -> TestRunEntity:
    """按执行明细重新聚合批次统计，并将批次置为进行中"""
    execution_repo = TestExecutionRepository(session)
    executions = execution_repo.find_by_run(run.run_id)

    counts = {"passed": 0, "failed": 0, "blocked": 0}
    for item in executions:
        status = (item.status or "").lower()
        if status in counts:
            counts[status] += 1

    run.total_cases = len(executions)
    run.passed_count = counts["passed"]
    run.failed_count = counts["failed"]
    run.blocked_count = counts["blocked"]
    run.status = Status.IN_PROGRESS
    if run.start_time is None:
        run.start_time = datetime.now()

    TestRunRepository(session).update(run)
    return run


def parse_junit_xml(xml_bytes: bytes) -> List[Dict[str, Any]]:
    """解析 JUnit XML，返回测试项列表（不含数据库映射）"""
    if not xml_bytes:
        raise TestRunImportError("上传文件为空")
    if len(xml_bytes) > MAX_JUNIT_BYTES:
        raise TestRunImportError("JUnit 文件超过大小上限（5MB）")

    upper = xml_bytes.upper()
    for marker in FORBIDDEN_XML_MARKERS:
        if marker in upper:
            raise TestRunImportError("JUnit 文件包含 DTD 声明，已拒绝解析")

    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError as exc:
        raise TestRunImportError(f"JUnit XML 解析失败: {exc}") from exc

    if root.tag not in ("testsuites", "testsuite"):
        raise TestRunImportError("根节点必须是 testsuites 或 testsuite")

    items: List[Dict[str, Any]] = []
    for node in root.iter("testcase"):
        name = (node.get("name") or "").strip()
        classname = (node.get("classname") or "").strip()
        items.append(
            {
                "name": name,
                "classname": classname,
                "status": _resolve_status(node),
                "execution_time": _parse_time(node.get("time")),
                "actual_result": _resolve_actual_result(node),
                "error_message": _resolve_error_message(node),
            }
        )

    if not items:
        raise TestRunImportError("JUnit 文件中没有可导入的测试结果")
    return items


def import_junit_xml(
    session: Session,
    user_id: str,
    run: TestRunEntity,
    xml_bytes: bytes,
    executor: Optional[str] = None,
) -> Dict[str, Any]:
    """把 JUnit 结果回填到指定批次：严格按 test_id 精确匹配，重复用例覆盖旧记录"""
    items = parse_junit_xml(xml_bytes)

    candidates = {
        value
        for item in items
        for value in (item["classname"], item["name"])
        if value
    }
    known_ids = _find_user_case_ids(session, user_id, candidates)

    matched: Dict[str, Dict[str, Any]] = {}
    unmatched: List[Dict[str, Any]] = []
    for item in items:
        test_id = next(
            (value for value in (item["classname"], item["name"]) if value in known_ids),
            None,
        )
        if test_id is None:
            unmatched.append(
                {
                    "name": item["name"],
                    "classname": item["classname"],
                    "status": item["status"],
                }
            )
            continue
        # 同一文件内重复用例以最后一条为准，保证批次内不重复计数
        matched[test_id] = item

    execution_repo = TestExecutionRepository(session)
    existing = {item.test_id: item for item in execution_repo.find_by_run(run.run_id)}
    next_seq = _next_execution_sequence(session)
    executed_at = datetime.now()
    created = 0
    updated = 0

    for test_id, item in matched.items():
        execution = existing.get(test_id)
        is_new = execution is None
        if is_new:
            execution = TestExecutionEntity(
                execution_id=f"TE-{str(next_seq).zfill(6)}",
                test_id=test_id,
                run_id=run.run_id,
                user_id=user_id,
            )
            next_seq += 1

        execution.status = item["status"]
        execution.actual_result = item["actual_result"]
        execution.error_message = item["error_message"]
        execution.execution_time = item["execution_time"]
        execution.executor = executor or run.executor
        execution.executed_at = executed_at

        if is_new:
            execution_repo.create(execution)
            created += 1
        else:
            execution_repo.update(execution)
            updated += 1

    recalculate_run_stats(session, run)

    summary = {
        "run_id": run.run_id,
        "total": len(items),
        "matched": len(matched),
        "unmatched": len(unmatched),
        "created": created,
        "updated": updated,
        "passed": run.passed_count,
        "failed": run.failed_count,
        "blocked": run.blocked_count,
        "unmatched_cases": unmatched[:MAX_UNMATCHED_RETURNED],
        "run": run.to_dict(),
    }
    logger.info(
        "JUnit 导入完成 run_id=%s user_id=%s total=%s matched=%s unmatched=%s created=%s updated=%s",
        run.run_id,
        user_id,
        summary["total"],
        summary["matched"],
        summary["unmatched"],
        created,
        updated,
    )
    return summary


def _resolve_status(node: ET.Element) -> str:
    """JUnit 结果映射：error/failure -> failed，skipped -> blocked，其余 -> passed"""
    if node.find("error") is not None or node.find("failure") is not None:
        return "failed"
    if node.find("skipped") is not None:
        return "blocked"
    return "passed"


def _resolve_actual_result(node: ET.Element) -> Optional[str]:
    for tag in ("failure", "error"):
        child = node.find(tag)
        if child is not None and child.text:
            return _truncate(child.text.strip())
    return None


def _resolve_error_message(node: ET.Element) -> Optional[str]:
    for tag in ("failure", "error"):
        child = node.find(tag)
        if child is not None:
            message = (child.get("message") or "").strip()
            if message:
                return _truncate(message)
            if child.get("type"):
                return _truncate((child.get("type") or "").strip())
    return None


def _parse_time(value: Optional[str]) -> Optional[float]:
    if not value:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _truncate(value: str) -> str:
    return value[:MAX_TEXT_LENGTH]


def _find_user_case_ids(session: Session, user_id: str, test_ids: set) -> set:
    """查询属于当前用户且编号命中的用例 test_id 集合"""
    if not test_ids:
        return set()
    rows = (
        session.query(TestCaseEntity.test_id)
        .filter(TestCaseEntity.user_id == user_id, TestCaseEntity.test_id.in_(test_ids))
        .all()
    )
    return {row[0] for row in rows}


def _next_execution_sequence(session: Session) -> int:
    """基于已有 TE-xxxxxx 编号推算下一个可用序号"""
    max_seq = 0
    for (execution_id,) in session.query(TestExecutionEntity.execution_id).all():
        match = _EXECUTION_ID_PATTERN.match(execution_id or "")
        if match:
            max_seq = max(max_seq, int(match.group(1)))
    return max_seq + 1

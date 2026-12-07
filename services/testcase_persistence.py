"""AI 生成用例统一落库（P0-3）

生成结果直接写入 test_cases，使「生成 → 页面管理 → 编辑/删除」使用同一张表。
"""
import re
from typing import Any, Dict, Iterable, List, Optional

from sqlalchemy.orm import Session

from core.models.base import Priority, TestCaseStatus
from data.entities.testcase_entity import TestCaseEntity

DEFAULT_TEST_TYPE = "功能测试"
DEFAULT_TEST_METHOD = "场景法"
DEFAULT_TEST_RESULT = "未执行"


def _normalize_priority(value: Any) -> Priority:
    text = str(value or "P2").strip().upper()
    if text not in ("P0", "P1", "P2", "P3"):
        text = "P2"
    return Priority(text)


def _to_preconditions(value: Any) -> List[str]:
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    if isinstance(value, str) and value.strip():
        return [value.strip()]
    return []


def _max_case_number(case_numbers: Iterable[str]) -> int:
    max_num = 0
    for case_no in case_numbers:
        match = re.search(r"(\d+)", case_no or "")
        if match:
            max_num = max(max_num, int(match.group(1)))
    return max_num


def persist_generated_cases(
    session: Session,
    cases: List[Dict[str, Any]],
    *,
    analysis_id: str,
    user_id: str,
    project_id: Optional[str] = None,
    requirement_id: Optional[str] = None,
    version_id: Optional[str] = None,
    replace: bool = True,
    task_id: str = "",
) -> int:
    """把生成用例写入 test_cases，返回写入条数。

    replace=True 时先清空该分析已生成的用例（仅限本人），保证重复生成幂等。
    """
    if replace:
        session.query(TestCaseEntity).filter(
            TestCaseEntity.analysis_id == analysis_id,
            TestCaseEntity.user_id == user_id,
        ).delete(synchronize_session=False)

    existing_numbers = [
        case_no
        for (case_no,) in session.query(TestCaseEntity.case_no).filter(
            TestCaseEntity.analysis_id == analysis_id,
            TestCaseEntity.user_id == user_id,
        ).all()
    ]
    next_num = _max_case_number(existing_numbers) + 1

    saved = 0
    used_numbers: set = set()
    for case in cases:
        case_no = str(case.get("case_no") or "").strip()
        # 同一批次内编号重复时，按顺序改号，避免同一分析下编号冲突
        if not case_no or case_no in used_numbers:
            case_no = f"TC-{next_num:04d}"
            while case_no in used_numbers:
                next_num += 1
                case_no = f"TC-{next_num:04d}"
        next_num += 1
        used_numbers.add(case_no)

        test_id = f"{analysis_id[-8:] or 'WF'}-{case_no}"
        if session.query(TestCaseEntity.id).filter(TestCaseEntity.test_id == test_id).first():
            test_id = f"{test_id}-{saved + 1}"

        entity = TestCaseEntity(
            test_id=test_id,
            case_no=case_no,
            analysis_id=analysis_id,
            user_id=user_id,
            project_id=project_id,
            version_id=version_id,
            requirement_id=requirement_id,
            main_function=case.get("main_function") or "",
            sub_function=case.get("sub_function") or "",
            module=case.get("main_function") or None,
            test_type=case.get("test_type") or DEFAULT_TEST_TYPE,
            test_method=case.get("test_method") or DEFAULT_TEST_METHOD,
            priority=_normalize_priority(case.get("priority")),
            status=TestCaseStatus.GENERATED,
            title=case.get("title") or "未命名用例",
            preconditions=_to_preconditions(case.get("preconditions")),
            steps=case.get("steps") if isinstance(case.get("steps"), list) else [],
            expected_result=case.get("expected_result") or "",
            test_result=case.get("test_result") or DEFAULT_TEST_RESULT,
            test_point_id=case.get("test_point_id"),
            mindmap_version_id=case.get("mindmap_version_id"),
            source_refs=case.get("source_refs"),
            generation_task_id=case.get("generation_task_id") or task_id or None,
            author=user_id,
            tags=["AI生成"],
            needs_update=False,
            version=1,
        )
        session.add(entity)
        saved += 1

    session.flush()
    return saved

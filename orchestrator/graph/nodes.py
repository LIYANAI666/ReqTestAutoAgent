"""LangGraph 工作流节点实现

节点只做三件事：读取状态、调用业务能力、返回状态增量。
所有业务能力复用 services.workflow_service.WorkflowService，避免重复实现。
"""
import json
import os
import time
import uuid
from typing import Any, Dict, List

from langgraph.types import interrupt

from integrations.llm import get_llm_client

from orchestrator.graph.state import (
    STAGE_ANALYZING,
    STAGE_COMPLETED,
    STAGE_MINDMAP_REVIEW,
    STAGE_PARSING,
    STAGE_PLANNING,
    STATUS_AWAITING_PLAN,
    STATUS_AWAITING_REVIEW,
    STATUS_COMPLETED,
    STATUS_RUNNING,
    normalize_mindmap,
)
from services.test_planning_service import build_test_plan, validate_cases
from services.workflow_service import WorkflowService
from utils.logger import get_logger

logger = get_logger(__name__)


def _metric(node: str, started_at: float, extra: Dict[str, Any] = None) -> Dict[str, Any]:
    """节点级耗时记录（P3-7）"""
    item = {"node": node, "duration_ms": round((time.time() - started_at) * 1000, 2)}
    if extra:
        item.update(extra)
    return item


def _service() -> WorkflowService:
    return WorkflowService()


def parse_sources(state: Dict[str, Any]) -> Dict[str, Any]:
    """解析来源：需求文本或文件"""
    started = time.time()
    service = _service()
    user_id = state["user_id"]

    try:
        if state.get("file_path"):
            path = state["file_path"]
            if not os.path.exists(path):
                raise ValueError(f"文件不存在: {path}")
            filename = os.path.basename(path)
            with open(path, "rb") as fp:
                content = fp.read()
            result = service.ingest_file(filename, content, user_id)
        else:
            text = (state.get("requirement_text") or "").strip()
            if not text:
                raise ValueError("requirement_text 与 file_path 不能同时为空")
            result = service.ingest_text(text, user_id)
    except Exception as exc:  # noqa: BLE001 - 需要把失败原因写入状态
        logger.error(f"[graph] parse_sources 失败: {exc}")
        return {
            "stage": STAGE_PARSING,
            "status": "failed",
            "errors": [{"node": "parse_sources", "reason": str(exc)}],
            "metrics": [_metric("parse_sources", started, {"ok": False})],
        }

    return {
        "analysis_id": result.get("analysis_id", ""),
        "source_type": result.get("source_type", ""),
        "source_name": result.get("source_name", ""),
        "summary": result.get("summary", ""),
        "test_points": result.get("test_points", []),
        "stage": STAGE_PARSING,
        "status": STATUS_RUNNING,
        "metrics": [_metric("parse_sources", started, {"test_points": len(result.get("test_points", []))})],
    }


def analyze_requirements(state: Dict[str, Any]) -> Dict[str, Any]:
    """梳理需求事实

    P3 阶段不额外调用 LLM：把解析出的测试点转成带来源与待确认标记的事实条目，
    避免同一份文档被重复分析两次。
    """
    started = time.time()
    facts: List[Dict[str, Any]] = []
    for index, point in enumerate(state.get("test_points") or []):
        if isinstance(point, dict):
            label = point.get("label") or point.get("name") or f"测试点{index + 1}"
            priority = point.get("priority", "P1")
            description = point.get("description", "")
        else:
            label, priority, description = str(point), "P1", ""

        facts.append({
            "fact_id": f"FACT-{index + 1:03d}",
            "label": label,
            "priority": priority,
            "description": description,
            # AI 推测内容必须标记待确认，不得当作既定需求
            "needs_confirmation": True,
            "source_refs": [{"type": "analysis", "ref": state.get("analysis_id", "")}],
        })

    return {
        "requirement_facts": facts,
        "stage": STAGE_ANALYZING,
        "status": STATUS_RUNNING,
        "metrics": [_metric("analyze_requirements", started, {"facts": len(facts)})],
    }


def generate_test_points(state: Dict[str, Any]) -> Dict[str, Any]:
    """生成测试点脑图（主功能 → 子功能 → 测试点）"""
    started = time.time()
    try:
        mindmap = _service().build_mindmap(state["analysis_id"], state["user_id"])
    except Exception as exc:  # noqa: BLE001
        logger.error(f"[graph] generate_test_points 失败: {exc}")
        return {
            "stage": STAGE_MINDMAP_REVIEW,
            "status": "failed",
            "errors": [{"node": "generate_test_points", "reason": str(exc)}],
            "metrics": [_metric("generate_test_points", started, {"ok": False})],
        }

    return {
        "mindmap": mindmap,
        "map_id": mindmap.get("map_id", ""),
        "stage": STAGE_MINDMAP_REVIEW,
        "status": STATUS_AWAITING_REVIEW,
        "metrics": [_metric("generate_test_points", started, {"nodes": mindmap.get("total_nodes", 0)})],
    }


def human_review_interrupt(state: Dict[str, Any]) -> Dict[str, Any]:
    """人工审核中断点

    interrupt() 会挂起图执行，checkpoint 保存在 SQLite；
    前端确认后通过 Command(resume=...) 恢复，不重跑上游节点。
    """
    mindmap = state.get("mindmap") or {}
    payload = {
        "task_id": state.get("task_id", ""),
        "analysis_id": state.get("analysis_id", ""),
        "map_id": mindmap.get("map_id", state.get("map_id", "")),
        "total_nodes": mindmap.get("total_nodes", 0),
        "root_node": mindmap.get("root_node", {}),
        "message": "请确认测试点脑图，确认后继续测试规划",
    }
    decision = interrupt(payload)

    if not isinstance(decision, dict):
        decision = {"decision": "confirm"}

    return {
        "review_decision": decision.get("decision", "confirm"),
        "review_comment": decision.get("comment", ""),
        "review_payload": payload,
        "mindmap": decision.get("map_data") or mindmap,
        "status": STATUS_RUNNING,
    }


def persist_confirmed_version(state: Dict[str, Any]) -> str:
    """把确认后的脑图写入 mindmap_versions，并回写当前版本指针"""
    from data import session_scope
    from data.entities.workflow_entity import WorkflowMindMapEntity
    from data.entities.mindmap_version_entity import MindMapVersionEntity

    mindmap = state.get("mindmap") or {}
    map_id = mindmap.get("map_id") or state.get("map_id") or ""
    analysis_id = state.get("analysis_id", "")
    user_id = state.get("user_id", "")
    version_id = f"MV-{uuid.uuid4().hex[:12].upper()}"

    with session_scope() as session:
        latest = (
            session.query(MindMapVersionEntity)
            .filter_by(map_id=map_id, user_id=user_id)
            .order_by(MindMapVersionEntity.version_no.desc())
            .first()
        )
        version_no = (latest.version_no + 1) if latest else 1

        session.add(MindMapVersionEntity(
            id=uuid.uuid4().hex,
            version_id=version_id,
            map_id=map_id,
            analysis_id=analysis_id,
            user_id=user_id,
            version_no=version_no,
            structure=mindmap.get("root_node", {}),
            map_data=mindmap,
            change_summary=state.get("review_comment") or "人工确认",
            is_confirmed=True,
            created_by=user_id,
        ))

        row = session.query(WorkflowMindMapEntity).filter_by(map_id=map_id).first()
        if row:
            row.current_version_id = version_id
            row.version_no = version_no
            row.map_data = mindmap
            row.total_nodes = mindmap.get("total_nodes", 0)

        # P4-7：脑图更新后，旧用例标记待复核，不自动覆盖
        if latest:
            from data.entities.workflow_entity import WorkflowTestCaseEntity
            session.query(WorkflowTestCaseEntity).filter_by(
                analysis_id=analysis_id, user_id=user_id
            ).update({"needs_review": True})

    return version_id


def normalize_mindmap_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """校验脑图结构并落地确认版本"""
    started = time.time()
    mindmap = state.get("mindmap") or {}
    result = normalize_mindmap(mindmap.get("root_node"))

    if state.get("review_decision") == "edit" and not result["ok"]:
        return {
            "stage": STAGE_MINDMAP_REVIEW,
            "status": "needs_user_input",
            "errors": [{"node": "normalize_mindmap", "reason": "用户编辑后的脑图不合法", "details": result["errors"]}],
            "metrics": [_metric("normalize_mindmap", started, {"ok": False})],
        }

    normalized = dict(mindmap)
    if result["root_node"]:
        normalized["root_node"] = result["root_node"]

    if not result["ok"]:
        # 只记录警告，不阻塞主流程（LLM 产物已可用）
        logger.warning(f"[graph] 脑图规范化发现问题: {result['errors'][:3]}")

    try:
        version_id = persist_confirmed_version({**state, "mindmap": normalized})
    except Exception as exc:  # noqa: BLE001
        logger.error(f"[graph] 保存脑图版本失败: {exc}")
        return {
            "stage": STAGE_PLANNING,
            "status": "failed",
            "errors": [{"node": "normalize_mindmap", "reason": str(exc)}],
            "metrics": [_metric("normalize_mindmap", started, {"ok": False})],
        }

    return {
        "mindmap": normalized,
        "mindmap_version_id": version_id,
        "stage": STAGE_PLANNING,
        "status": STATUS_RUNNING,
        "metrics": [_metric("normalize_mindmap", started, {
            "ok": result["ok"],
            "warnings": len(result["errors"]),
            "version_id": version_id,
        })],
    }


def plan_test_coverage(state: Dict[str, Any]) -> Dict[str, Any]:
    """测试规划：按测试点选择设计方法并估算用例数量（P4-1）"""
    started = time.time()
    mindmap = state.get("mindmap") or {}
    plan = build_test_plan(mindmap.get("root_node"), state.get("mindmap_version_id", ""))

    return {
        "plan": plan,
        "stage": STAGE_PLANNING,
        "status": "planning_done" if plan["total_test_points"] else "needs_user_input",
        "metrics": [_metric("plan_test_coverage", started, {
            "test_points": plan["total_test_points"],
            "estimated_cases": plan["total_estimated_cases"],
        })],
    }


# ==================== P4：分批生成 / 校验 / 补生成 / 落库 ====================

CASE_PROMPT = """你是资深测试工程师。请为下面这批测试点设计测试用例。

主功能：{main}
子功能：{sub}

测试点与建议方法：
{points}

要求：
1. 每个测试点至少 1 条用例，严格覆盖所有测试点；
2. 测试设计方法参考建议，但以能验证测试点为准；
3. 步骤必须可执行，预期结果必须可验证，禁止写"正常""符合预期"这类空话；
4. 不要生成重复用例，不要为凑数量编造场景；
5. 只输出 JSON 数组，不要 markdown，不要多余文字。

JSON 结构：
[
  {{
    "title": "用例标题",
    "test_point_id": "测试点ID（必须使用上面给出的 ID）",
    "priority": "P0/P1/P2/P3",
    "preconditions": "前置条件",
    "steps": ["步骤1", "步骤2"],
    "expected_result": "可验证的预期结果"
  }}
]"""


def _parse_json_payload(raw: str) -> List[Dict[str, Any]]:
    """从 LLM 输出中提取 JSON 数组"""
    if not raw:
        return []
    text = raw.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:]
    start = text.find("[")
    end = text.rfind("]")
    if start == -1 or end == -1 or end <= start:
        return []
    try:
        data = json.loads(text[start:end + 1])
    except json.JSONDecodeError:
        return []
    return data if isinstance(data, list) else []


def generate_cases_via_llm(main: str, sub: str, points: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """单批生成（测试中可通过 monkeypatch 替换）"""
    llm = get_llm_client()
    point_lines = []
    for point in points:
        methods = "、".join(scene["method_label"] for scene in point.get("scenarios", []))
        point_lines.append(
            f"- ID: {point['test_point_id']} | 测试点: {point['text']} | 优先级: {point['priority']} | 建议方法: {methods}"
        )

    prompt = CASE_PROMPT.format(main=main, sub=sub, points="\n".join(point_lines))
    raw = llm.generate(prompt)
    return _parse_json_payload(raw)


def _group_by_sub_function(plan: Dict[str, Any]) -> Dict[Any, List[Dict[str, Any]]]:
    groups: Dict[Any, List[Dict[str, Any]]] = {}
    for point in plan.get("test_points", []):
        path = point.get("path") or []
        main = path[0] if path else "未分类"
        sub = path[-2] if len(path) >= 2 else main
        groups.setdefault((main, sub), []).append(point)
    return groups


def _normalize_generated_case(
    case: Dict[str, Any],
    main: str,
    sub: str,
    state: Dict[str, Any],
    task_id: str,
) -> Dict[str, Any]:
    steps = case.get("steps")
    if isinstance(steps, str):
        steps = [line.strip() for line in steps.splitlines() if line.strip()]
    if not isinstance(steps, list):
        steps = []

    return {
        "title": str(case.get("title") or "").strip(),
        "test_point_id": str(case.get("test_point_id") or "").strip(),
        "priority": str(case.get("priority") or "P1").strip().upper(),
        "preconditions": str(case.get("preconditions") or "").strip(),
        "steps": [str(step).strip() for step in steps],
        "expected_result": str(case.get("expected_result") or "").strip(),
        "main_function": main,
        "sub_function": sub,
        "analysis_id": state.get("analysis_id", ""),
        "mindmap_version_id": state.get("mindmap_version_id", ""),
        "generation_task_id": task_id,
        "source_refs": [{"type": "mindmap_node", "ref": str(case.get("test_point_id") or "")}],
    }


def generate_cases_by_subfunction(state: Dict[str, Any]) -> Dict[str, Any]:
    """按子功能分批生成用例（P4-2）"""
    started = time.time()
    plan = state.get("plan") or {}
    if not plan.get("test_points"):
        return {
            "stage": STAGE_PLANNING,
            "status": "needs_user_input",
            "errors": [{"node": "generate_cases_by_subfunction", "reason": "测试计划为空"}],
            "metrics": [_metric("generate_cases_by_subfunction", started, {"ok": False})],
        }

    task_id = state.get("generation_task_id") or f"GEN-{uuid.uuid4().hex[:10].upper()}"
    cases: List[Dict[str, Any]] = []
    errors: List[Dict[str, Any]] = []
    batches = _group_by_sub_function(plan)

    for (main, sub), points in batches.items():
        try:
            generated = generate_cases_via_llm(main, sub, points)
        except Exception as exc:  # noqa: BLE001
            logger.error(f"[graph] 分批生成失败 [{main}/{sub}]: {exc}")
            errors.append({"node": "generate_cases_by_subfunction", "batch": f"{main}/{sub}", "reason": str(exc)})
            continue

        for case in generated:
            if isinstance(case, dict):
                cases.append(_normalize_generated_case(case, main, sub, state, task_id))

    if not cases:
        reason = "未配置 LLM API 密钥或全部分批生成失败" if errors else "模型未返回可用用例"
        return {
            "cases": [],
            "generation_task_id": task_id,
            "stage": STAGE_PLANNING,
            "status": "failed",
            "errors": errors or [{"node": "generate_cases_by_subfunction", "reason": reason}],
            "metrics": [_metric("generate_cases_by_subfunction", started, {"ok": False, "batches": len(batches)})],
        }

    return {
        "cases": cases,
        "generation_task_id": task_id,
        "stage": STAGE_PLANNING,
        "status": STATUS_RUNNING,
        "errors": errors,
        "metrics": [_metric("generate_cases_by_subfunction", started, {
            "ok": True,
            "batches": len(batches),
            "cases": len(cases),
            "failed_batches": len(errors),
        })],
    }


def validate_generated_cases(state: Dict[str, Any]) -> Dict[str, Any]:
    """质量校验（P4-3）"""
    started = time.time()
    report = validate_cases(state.get("cases") or [], state.get("plan") or {})

    return {
        "validation": report,
        "missing_points": report["missing_test_points"],
        "stage": STAGE_PLANNING,
        "status": STATUS_RUNNING,
        "metrics": [_metric("validate_cases", started, {
            "total": report["total"],
            "invalid": report["invalid"],
            "coverage": report["coverage_ratio"],
        })],
    }


def repair_missing_cases(state: Dict[str, Any]) -> Dict[str, Any]:
    """定向补生成：只补未覆盖测试点，最多 1 轮（P4-4）"""
    started = time.time()
    plan = state.get("plan") or {}
    missing_ids = set(state.get("missing_points") or [])
    points = [p for p in plan.get("test_points", []) if p["test_point_id"] in missing_ids]

    if not points:
        return {
            "repair_round": int(state.get("repair_round") or 0) + 1,
            "metrics": [_metric("repair_missing_cases", started, {"repaired": 0})],
        }

    task_id = state.get("generation_task_id", "")
    new_cases: List[Dict[str, Any]] = []
    errors: List[Dict[str, Any]] = []
    batches = _group_by_sub_function({**plan, "test_points": points})

    for (main, sub), batch_points in batches.items():
        try:
            generated = generate_cases_via_llm(main, sub, batch_points)
        except Exception as exc:  # noqa: BLE001
            errors.append({"node": "repair_missing_cases", "batch": f"{main}/{sub}", "reason": str(exc)})
            continue
        for case in generated:
            if isinstance(case, dict):
                new_cases.append(_normalize_generated_case(case, main, sub, state, task_id))

    return {
        "cases": (state.get("cases") or []) + new_cases,
        "repair_round": int(state.get("repair_round") or 0) + 1,
        "errors": (state.get("errors") or []) + errors,
        "metrics": [_metric("repair_missing_cases", started, {"repaired": len(new_cases)})],
    }


def persist_results(state: Dict[str, Any]) -> Dict[str, Any]:
    """用例落库（P4-5）"""
    started = time.time()
    cases = state.get("cases") or []
    analysis_id = state.get("analysis_id", "")
    user_id = state.get("user_id", "")

    if not cases:
        return {
            "stage": STAGE_COMPLETED,
            "status": "failed",
            "errors": [{"node": "persist_results", "reason": "没有可落库的用例"}],
            "metrics": [_metric("persist_results", started, {"saved": 0})],
        }

    try:
        saved = _save_cases(cases, analysis_id, user_id)
    except Exception as exc:  # noqa: BLE001
        logger.error(f"[graph] 用例落库失败: {exc}")
        return {
            "stage": STAGE_COMPLETED,
            "status": "failed",
            "errors": [{"node": "persist_results", "reason": str(exc)}],
            "metrics": [_metric("persist_results", started, {"saved": 0})],
        }

    return {
        "stage": STAGE_COMPLETED,
        "status": STATUS_COMPLETED,
        "metrics": [_metric("persist_results", started, {"saved": saved})],
    }


def _save_cases(cases: List[Dict[str, Any]], analysis_id: str, user_id: str) -> int:
    from data import session_scope
    from data.entities.workflow_entity import WorkflowTestCaseEntity

    with session_scope() as session:
        existing = (
            session.query(WorkflowTestCaseEntity)
            .filter_by(analysis_id=analysis_id)
            .count()
        )
        for index, case in enumerate(cases, start=existing + 1):
            session.add(WorkflowTestCaseEntity(
                case_no=f"TC-{index:04d}",
                analysis_id=analysis_id,
                user_id=user_id,
                main_function=case.get("main_function"),
                sub_function=case.get("sub_function"),
                priority=case.get("priority"),
                title=case.get("title"),
                preconditions=case.get("preconditions"),
                steps=case.get("steps"),
                expected_result=case.get("expected_result"),
                test_result="未执行",
                test_point_id=case.get("test_point_id"),
                mindmap_version_id=case.get("mindmap_version_id"),
                source_refs=case.get("source_refs"),
                generation_task_id=case.get("generation_task_id"),
                needs_review=False,
                is_deleted=False,
            ))
    return len(cases)

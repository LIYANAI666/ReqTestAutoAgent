"""LangGraph 工作流节点实现

节点只做三件事：读取状态、调用业务能力、返回状态增量。
所有业务能力复用 services.workflow_service.WorkflowService，避免重复实现。
"""
import os
import time
import uuid
from typing import Any, Dict, List, Optional

from langgraph.types import interrupt

from integrations.llm import get_llm_client

from services.test_planning_service import node_text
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
from services.test_planning_service import build_test_plan, build_test_plan_from_hierarchy, validate_cases
from utils.requirement_facts import build_fact_sheet, render_fact_block
from utils.llm_errors import build_business_error, build_error_item
from services.workflow_service import WorkflowService
from utils.logger import get_logger
from utils.structured_output import generate_with_repair
from orchestrator.graph.schemas import CaseList

logger = get_logger(__name__)


def _metric(node: str, started_at: float, extra: Dict[str, Any] = None) -> Dict[str, Any]:
    """节点级耗时记录（P3-7）"""
    item = {"node": node, "duration_ms": round((time.time() - started_at) * 1000, 2)}
    if extra:
        item.update(extra)
    return item


def _service() -> WorkflowService:
    return WorkflowService()


def _bind_user_llm_context(state: Dict[str, Any]) -> None:
    """把任务所属用户绑定到 LLM 上下文，确保生成使用用户自配模型。"""
    from integrations.llm.langchain_client import set_llm_user_context

    user_id = state.get("user_id")
    if user_id:
        set_llm_user_context(user_id)


def _fact_sheet(state: Dict[str, Any]) -> Dict[str, Any]:
    """取当前任务的需求事实卡（带缓存，按批生成时不重复解析原文）"""
    cached = state.get("fact_sheet")
    if isinstance(cached, dict) and cached:
        return cached
    text = state.get("requirement_text") or ""
    return build_fact_sheet(text) if text else {}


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
            result = service.ingest_file(
                filename,
                content,
                user_id,
                project_id=state.get("project_id") or None,
                requirement_id=state.get("requirement_id") or None,
            )
        else:
            text = (state.get("requirement_text") or "").strip()
            if not text:
                raise ValueError("requirement_text 与 file_path 不能同时为空")
            result = service.ingest_text(
                text,
                user_id,
                project_id=state.get("project_id") or None,
                requirement_id=state.get("requirement_id") or None,
            )
    except Exception as exc:  # noqa: BLE001 - 需要把失败原因写入状态
        logger.error(f"[graph] parse_sources 失败: {exc}")
        return {
            "stage": STAGE_PARSING,
            "status": "failed",
            "errors": [build_error_item("parse_sources", exc)],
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

    1. 把解析出的测试点转成带来源与待确认标记的事实条目（确定性）；
    2. 若 WorkflowService 支持，再调用用户模型抽取业务规则/页面/交互（失败自动降级）。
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

    requirement_analysis: Dict[str, Any] = {}
    service = _service()
    extractor = getattr(service, "analyze_requirement_facts", None)
    if callable(extractor):
        try:
            requirement_analysis = extractor(
                state.get("analysis_id", ""), state.get("user_id", "")
            ) or {}
        except Exception as exc:  # noqa: BLE001 - 事实抽取失败不阻断主流程
            logger.warning(f"[graph] 需求事实抽取失败，使用确定性事实: {exc}")

    return {
        "requirement_facts": facts,
        "requirement_analysis": requirement_analysis,
        "stage": STAGE_ANALYZING,
        "status": STATUS_RUNNING,
        "metrics": [_metric("analyze_requirements", started, {
            "facts": len(facts),
            "business_rules": len(requirement_analysis.get("business_rules") or []),
        })],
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
            "errors": [build_error_item("generate_test_points", exc)],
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
            from data.entities.testcase_entity import TestCaseEntity
            session.query(TestCaseEntity).filter_by(
                analysis_id=analysis_id, user_id=user_id
            ).update({"needs_update": True, "update_reason": "脑图已更新，需复核"})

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
            "errors": [{
                **build_business_error("normalize_mindmap", "invalid_mindmap", "用户编辑后的脑图不合法"),
                "details": result["errors"],
            }],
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
            "errors": [build_error_item("normalize_mindmap", exc)],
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


def _children_of(node: Dict[str, Any]) -> List[Dict[str, Any]]:
    return [child for child in (node.get("children") or []) if isinstance(child, dict)]


def _node_text(node: Dict[str, Any]) -> str:
    # 脑图节点字段是 label，直接用 node.get("text") 会恒为空
    return node_text(node)


def _node_id(node: Dict[str, Any]) -> str:
    return str(node.get("node_id") or "").strip()


def _node_priority(node: Dict[str, Any]) -> str:
    priority = str(node.get("priority") or "P1").upper()
    return priority if priority in ("P0", "P1", "P2", "P3") else "P1"


def _is_test_point(node: Dict[str, Any]) -> bool:
    return node.get("node_type") == "test_point" or not _children_of(node)


def _collect_points(node: Dict[str, Any]) -> List[Dict[str, Any]]:
    if _is_test_point(node):
        return [{
            "test_point_id": _node_id(node),
            "text": _node_text(node),
            "priority": _node_priority(node),
        }] if _node_id(node) else []
    points: List[Dict[str, Any]] = []
    for child in _children_of(node):
        points.extend(_collect_points(child))
    return points


def build_function_hierarchy(root: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """从确认版脑图推导功能层级：主功能 → 子功能 → 测试点（带稳定 ID）。

    兼容三种结构：
    1. root → 主功能 → 子功能 → 测试点；
    2. root → 主功能 → 测试点（无显式子功能时，子功能取主功能）；
    3. root → 测试点（根节点作为唯一主功能）。
    """
    if not isinstance(root, dict) or not root:
        return []

    children = _children_of(root)
    if not children:
        return []

    root_text = _node_text(root) or "未分类"

    if all(_is_test_point(child) for child in children):
        return [{
            "main_function": root_text,
            "node_id": _node_id(root),
            "sub_functions": [{
                "sub_function": root_text,
                "node_id": _node_id(root),
                "test_points": _collect_points(root),
            }],
        }]

    hierarchy: List[Dict[str, Any]] = []
    for main_node in children:
        main_name = _node_text(main_node) or root_text
        sub_functions: List[Dict[str, Any]] = []
        main_children = _children_of(main_node)
        direct_points = [child for child in main_children if _is_test_point(child)]
        sub_nodes = [child for child in main_children if not _is_test_point(child)]

        if direct_points or not sub_nodes:
            points: List[Dict[str, Any]] = []
            for point_node in direct_points:
                points.extend(_collect_points(point_node))
            sub_functions.append({
                "sub_function": main_name,
                "node_id": _node_id(main_node),
                "test_points": points,
            })

        for sub_node in sub_nodes:
            sub_functions.append({
                "sub_function": _node_text(sub_node) or main_name,
                "node_id": _node_id(sub_node),
                "test_points": _collect_points(sub_node),
            })

        hierarchy.append({
            "main_function": main_name,
            "node_id": _node_id(main_node),
            "sub_functions": sub_functions,
        })
    return hierarchy


def _persist_function_hierarchy(analysis_id: str, user_id: str, hierarchy: List[Dict[str, Any]]) -> None:
    if not analysis_id or not user_id:
        return
    from data import session_scope
    from data.entities.workflow_entity import WorkflowAnalysisEntity

    with session_scope() as session:
        session.query(WorkflowAnalysisEntity).filter_by(
            analysis_id=analysis_id, user_id=user_id
        ).update({"function_hierarchy": hierarchy})


def analyze_function_hierarchy(state: Dict[str, Any]) -> Dict[str, Any]:
    """功能层级分析：把确认版脑图转成规划可消费的结构并落库"""
    started = time.time()
    mindmap = state.get("mindmap") or {}
    hierarchy = build_function_hierarchy(mindmap.get("root_node"))

    try:
        _persist_function_hierarchy(
            state.get("analysis_id", ""), state.get("user_id", ""), hierarchy
        )
    except Exception as exc:  # noqa: BLE001 - 落库失败不阻断规划
        logger.warning(f"[graph] 功能层级落库失败: {exc}")

    main_count = len(hierarchy)
    sub_count = sum(len(item.get("sub_functions") or []) for item in hierarchy)
    point_count = sum(
        len(sub.get("test_points") or [])
        for item in hierarchy
        for sub in item.get("sub_functions") or []
    )

    return {
        "function_hierarchy": hierarchy,
        "stage": STAGE_PLANNING,
        "status": STATUS_RUNNING,
        "metrics": [_metric("analyze_function_hierarchy", started, {
            "main_functions": main_count,
            "sub_functions": sub_count,
            "test_points": point_count,
        })],
    }


def plan_test_coverage(state: Dict[str, Any]) -> Dict[str, Any]:
    """测试规划：按确认后的功能层级选择设计方法并估算用例数量（P4-1）"""
    started = time.time()
    hierarchy = state.get("function_hierarchy") or []
    if hierarchy:
        plan = build_test_plan_from_hierarchy(hierarchy, state.get("mindmap_version_id", ""))
    else:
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

{facts}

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


def generate_cases_via_llm(
    main: str,
    sub: str,
    points: List[Dict[str, Any]],
    fact_block: str = "",
) -> List[Dict[str, Any]]:
    """单批生成（测试中可通过 monkeypatch 替换）

    fact_block 为需求事实卡片段：把原文的参数与文案带进生成上下文，
    避免模型只看到抽象测试点后用通用产品先验补齐（真实冒烟中表现为
    「3950ms 七段动画」被写成「5 秒」、「20 秒罚时」等原文不存在的参数）。
    """
    llm = get_llm_client(task="generation")
    point_lines = []
    for point in points:
        methods = "、".join(scene["method_label"] for scene in point.get("scenarios", []))
        point_lines.append(
            f"- ID: {point['test_point_id']} | 测试点: {point['text']} | 优先级: {point['priority']} | 建议方法: {methods}"
        )

    prompt = CASE_PROMPT.format(main=main, sub=sub, points="\n".join(point_lines), facts=fact_block or "")
    result, metrics = generate_with_repair(llm.generate, prompt, CaseList)
    if result is None:
        logger.warning(
            f"用例结构化解析失败（attempts={metrics['attempts']}）: {metrics['error']}"
        )
        return []
    if metrics["repaired"]:
        logger.info("用例生成触发一次结构化修复重试并成功")
    return [case.model_dump(exclude_defaults=True) for case in result.root]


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
    _bind_user_llm_context(state)
    plan = state.get("plan") or {}
    if not plan.get("test_points"):
        return {
            "stage": STAGE_PLANNING,
            "status": "needs_user_input",
            "errors": [build_business_error("generate_cases_by_subfunction", "empty_plan", "测试计划为空")],
            "metrics": [_metric("generate_cases_by_subfunction", started, {"ok": False})],
        }

    task_id = state.get("generation_task_id") or f"GEN-{uuid.uuid4().hex[:10].upper()}"
    cases: List[Dict[str, Any]] = []
    errors: List[Dict[str, Any]] = []
    batches = _group_by_sub_function(plan)
    fact_block = render_fact_block(_fact_sheet(state))

    for (main, sub), points in batches.items():
        try:
            generated = generate_cases_via_llm(main, sub, points, fact_block)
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
    """质量校验（P4-3）

    除结构完整性外，再用需求事实卡核对「参数是否沿用原文」「是否引入原文没有的实体」，
    把真实冒烟里 131 条全判有效、实际三成偏离的假绿灯堵上。
    """
    started = time.time()
    facts = _fact_sheet(state)
    report = validate_cases(
        state.get("cases") or [],
        state.get("plan") or {},
        facts=facts,
        requirement_text=state.get("requirement_text") or "",
    )

    return {
        "validation": report,
        "fact_sheet": facts,
        "missing_points": report["missing_test_points"],
        "stage": STAGE_PLANNING,
        "status": STATUS_RUNNING,
        "metrics": [_metric("validate_cases", started, {
            "total": report["total"],
            "invalid": report["invalid"],
            "coverage": report["coverage_ratio"],
            "anchor_ratio": report.get("fidelity", {}).get("anchor_ratio"),
            "logic_conflicts": (report.get("logic") or {}).get("conflict_count", 0),
            "gate": report.get("quality_gate", {}).get("passed"),
        })],
    }


def repair_missing_cases(state: Dict[str, Any]) -> Dict[str, Any]:
    """定向补生成：只补未覆盖测试点，最多 1 轮（P4-4）"""
    started = time.time()
    _bind_user_llm_context(state)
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
            generated = generate_cases_via_llm(
                main, sub, batch_points, render_fact_block(_fact_sheet(state))
            )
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
    """用例落库（P4-5）：过滤未通过校验的用例，重复执行为幂等替换"""
    started = time.time()
    cases = state.get("cases") or []
    analysis_id = state.get("analysis_id", "")
    user_id = state.get("user_id", "")

    # 未通过质量校验的用例不落库（按标题定位校验报告中的问题用例）
    validation = state.get("validation") or {}
    invalid_titles = {
        str(issue.get("title") or "").strip()
        for issue in validation.get("issues") or []
        if issue.get("title")
    }
    valid_cases = [
        case for case in cases
        if str(case.get("title") or "").strip() not in invalid_titles
    ]
    skipped_invalid = len(cases) - len(valid_cases)

    if not valid_cases:
        reason = "用例均未通过质量校验" if cases else "没有可落库的用例"
        code = "all_cases_invalid" if cases else "no_cases"
        return {
            "stage": STAGE_COMPLETED,
            "status": "failed",
            "errors": [build_business_error("persist_results", code, reason)],
            "metrics": [_metric("persist_results", started, {"saved": 0, "skipped_invalid": skipped_invalid})],
        }

    try:
        saved = _save_cases(
            valid_cases,
            analysis_id,
            user_id,
            project_id=state.get("project_id") or None,
            requirement_id=state.get("requirement_id") or None,
            task_id=state.get("generation_task_id", ""),
            replace=True,
        )
    except Exception as exc:  # noqa: BLE001
        logger.error(f"[graph] 用例落库失败: {exc}")
        return {
            "stage": STAGE_COMPLETED,
            "status": "failed",
            "errors": [build_error_item("persist_results", exc)],
            "metrics": [_metric("persist_results", started, {"saved": 0})],
        }

    return {
        "stage": STAGE_COMPLETED,
        "status": STATUS_COMPLETED,
        "metrics": [_metric("persist_results", started, {
            "saved": saved,
            "skipped_invalid": skipped_invalid,
        })],
    }


def _save_cases(
    cases: List[Dict[str, Any]],
    analysis_id: str,
    user_id: str,
    project_id: Optional[str] = None,
    requirement_id: Optional[str] = None,
    task_id: str = "",
    replace: bool = False,
) -> int:
    from data import session_scope
    from services.testcase_persistence import persist_generated_cases

    with session_scope() as session:
        return persist_generated_cases(
            session,
            cases,
            analysis_id=analysis_id,
            user_id=user_id,
            project_id=project_id,
            requirement_id=requirement_id,
            replace=replace,
            task_id=task_id,
        )

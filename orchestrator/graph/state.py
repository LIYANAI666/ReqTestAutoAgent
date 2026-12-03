"""LangGraph 工作流状态定义

状态必须全部可序列化（checkpointer 要求）：
只允许 str / int / float / bool / None / list / dict。
"""
from typing import Any, Dict, List, Optional, TypedDict


class WorkflowGraphState(TypedDict, total=False):
    """人工审核工作流的共享状态

    stage 取值：
      pending → parsing → analyzing → mindmap_review → planning → completed
    异常态：failed / cancelled / needs_user_input
    """

    # 任务标识
    task_id: str
    user_id: str
    analysis_id: str
    map_id: str
    mindmap_version_id: str

    # 输入
    requirement_text: str
    file_path: str
    project_id: str
    requirement_id: str
    source_type: str
    source_name: str

    # 中间产物
    summary: str
    test_points: List[Dict[str, Any]]
    requirement_facts: List[Dict[str, Any]]
    fact_sheet: Dict[str, Any]
    requirement_analysis: Dict[str, Any]
    mindmap: Dict[str, Any]
    function_hierarchy: List[Dict[str, Any]]

    # 测试计划与用例（P4）
    plan: Dict[str, Any]
    cases: List[Dict[str, Any]]
    validation: Dict[str, Any]
    missing_points: List[str]
    repair_round: int
    generation_task_id: str

    # 人工审核
    review_decision: str          # confirm / edit
    review_comment: str
    review_payload: Dict[str, Any]

    # 流程控制
    stage: str
    status: str
    errors: List[Dict[str, Any]]
    metrics: List[Dict[str, Any]]


# 允许的节点类型
NODE_TYPES = ("root", "main_function", "sub_function", "test_point", "test_scenario")

# 层级 → 默认节点类型（LLM 未给出 node_type 时按层级补齐）
LEVEL_NODE_TYPE = {
    0: "root",
    1: "main_function",
    2: "sub_function",
}

MAX_TREE_DEPTH = 8

STAGE_PENDING = "pending"
STAGE_PARSING = "parsing"
STAGE_ANALYZING = "analyzing"
STAGE_MINDMAP_REVIEW = "mindmap_review"
STAGE_PLANNING = "planning"
STAGE_COMPLETED = "completed"

STATUS_RUNNING = "running"
STATUS_AWAITING_REVIEW = "awaiting_mindmap_review"
STATUS_AWAITING_PLAN = "awaiting_plan"
STATUS_COMPLETED = "completed"
STATUS_FAILED = "failed"


def default_state(task_id: str, user_id: str) -> WorkflowGraphState:
    """构造初始状态"""
    return WorkflowGraphState(
        task_id=task_id,
        user_id=user_id,
        analysis_id="",
        map_id="",
        mindmap_version_id="",
        requirement_text="",
        file_path="",
        project_id="",
        requirement_id="",
        source_type="",
        source_name="",
        summary="",
        test_points=[],
        requirement_facts=[],
        mindmap={},
        requirement_analysis={},
        function_hierarchy=[],
        plan={},
        cases=[],
        validation={},
        missing_points=[],
        repair_round=0,
        generation_task_id="",
        review_decision="",
        review_comment="",
        review_payload={},
        stage=STAGE_PENDING,
        status=STATUS_RUNNING,
        errors=[],
        metrics=[],
    )


def normalize_mindmap(root: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """校验并规范化脑图树

    返回 {"ok": bool, "errors": [...], "root_node": normalized}
    校验项：节点存在、ID 唯一、parent_id 一致、节点类型合法、层级不超限。
    """
    errors: List[Dict[str, str]] = []
    seen_ids: set = set()

    if not isinstance(root, dict) or not root:
        return {
            "ok": False,
            "errors": [{"path": "root_node", "reason": "根节点缺失"}],
            "root_node": {},
        }

    def walk(node: Any, path: str, level: int, parent_id: Optional[str]) -> Optional[Dict[str, Any]]:
        if not isinstance(node, dict):
            errors.append({"path": path, "reason": "节点不是对象"})
            return None
        if level > MAX_TREE_DEPTH:
            errors.append({"path": path, "reason": f"层级超过 {MAX_TREE_DEPTH}"})
            return None

        node_id = str(node.get("node_id") or "").strip()
        if not node_id:
            errors.append({"path": path, "reason": "缺少 node_id"})
            return None
        if node_id in seen_ids:
            errors.append({"path": path, "reason": f"node_id 重复: {node_id}"})
            return None
        seen_ids.add(node_id)

        node_type = node.get("node_type") or LEVEL_NODE_TYPE.get(level, "test_point")
        if node_type not in NODE_TYPES:
            errors.append({"path": path, "reason": f"非法 node_type: {node_type}"})
            node_type = LEVEL_NODE_TYPE.get(level, "test_point")

        actual_parent = node.get("parent_id")
        if parent_id is not None and actual_parent not in (None, "", parent_id):
            errors.append({
                "path": path,
                "reason": f"parent_id 不一致: 期望 {parent_id}, 实际 {actual_parent}",
            })

        children = node.get("children") or []
        if not isinstance(children, list):
            errors.append({"path": path, "reason": "children 不是数组"})
            children = []

        normalized_children = []
        for index, child in enumerate(children):
            normalized_child = walk(child, f"{path}.children[{index}]", level + 1, node_id)
            if normalized_child is not None:
                normalized_children.append(normalized_child)

        result = dict(node)
        result["node_id"] = node_id
        result["node_type"] = node_type
        result["parent_id"] = parent_id
        result["level"] = level
        result["children"] = normalized_children
        return result

    normalized_root = walk(root, "root_node", 0, None)
    return {"ok": not errors, "errors": errors, "root_node": normalized_root or {}}

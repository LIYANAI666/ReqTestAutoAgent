"""测试计划生成与用例质量校验（P4-1 / P4-3）

设计原则：
1. 规划是确定性规则，不依赖 LLM，数量可审计；
2. 校验只看结构化字段，不猜测语义，问题必须能定位到具体用例。
"""
import re
from typing import Any, Dict, List, Optional

from utils.requirement_facts import audit_cases, quality_gate
from utils.logic_conflicts import detect_logic_conflicts, extract_rule_clauses
from utils.logic_critic import run_logic_critic

# 测试设计方法：key → (中文名, 基准用例数, 选择理由)
METHODS: Dict[str, Dict[str, Any]] = {
    "equivalence": {"label": "等价类划分", "base_count": 2, "reason": "覆盖有效与无效输入等价类"},
    "boundary": {"label": "边界值分析", "base_count": 3, "reason": "覆盖上下边界与临界值"},
    "decision_table": {"label": "决策表", "base_count": 3, "reason": "条件组合多，需覆盖规则分支"},
    "state_transition": {"label": "状态迁移", "base_count": 2, "reason": "存在状态流转与终态限制"},
    "scenario": {"label": "场景法", "base_count": 2, "reason": "存在端到端业务流程"},
    "error_guess": {"label": "错误推测", "base_count": 1, "reason": "易错点需补充异常场景"},
}

# 关键词 → 方法（按顺序命中，去重）
METHOD_RULES = [
    (r"登录|权限|未登录|鉴权|越权|角色", ["scenario", "error_guess"]),
    (r"数量|金额|次数|长度|库存|上限|下限|库存为\s*0|条数", ["boundary", "equivalence"]),
    (r"过期|状态|流转|取消|支付|退款|发货|完成", ["state_transition"]),
    (r"优惠|折扣|门槛|满减|规则|条件|组合", ["decision_table"]),
    (r"必填|校验|格式|非法|异常|错误|失败", ["equivalence", "error_guess"]),
    (r"流程|下单|结算|流程", ["scenario"]),
]

MAX_CASES_PER_SCENARIO = 6


def node_text(node: Dict[str, Any]) -> str:
    """读取脑图节点文本。

    脑图节点的正文字段是 label（见 WorkflowService._normalize_node 与前端编辑器），
    而规划/层级代码历史上读的是 text。两者不一致时 text 恒为空，
    表现为所有测试点文本为空、用例标题退化为「【阻塞】<node_id>：测试点描述为空」。
    """
    for key in ("text", "label", "description"):
        value = str(node.get(key) or "").strip()
        if value:
            return value
    return ""


def _priority_of(node: Dict[str, Any]) -> str:
    priority = str(node.get("priority") or "P1").upper()
    return priority if priority in ("P0", "P1", "P2", "P3") else "P1"


def collect_test_points(root: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """收集脑图叶子测试点，保留主/子功能路径"""
    points: List[Dict[str, Any]] = []
    if not isinstance(root, dict) or not root:
        return points

    def walk(node: Dict[str, Any], path: List[str], level: int) -> None:
        text = node_text(node)
        children = node.get("children") or []
        node_type = node.get("node_type", "")

        if node_type == "test_point" or (not children and level >= 1):
            points.append({
                "test_point_id": str(node.get("node_id") or ""),
                "text": text,
                "priority": _priority_of(node),
                "path": path + [text],
                "level": level,
            })
            return

        for child in children:
            if not isinstance(child, dict):
                continue
            main = node_text(child)
            walk(child, path + [text] if text else path, level + 1)

    walk(root, [], 0)
    return [point for point in points if point["test_point_id"]]


def select_methods(text: str, priority: str) -> List[str]:
    """按测试点文本选择设计方法"""
    methods: List[str] = []
    for pattern, keys in METHOD_RULES:
        if re.search(pattern, text):
            for key in keys:
                if key not in methods:
                    methods.append(key)
    if not methods:
        methods = ["equivalence", "scenario"]
    # P0 额外补错误推测，避免高风险点漏异常场景
    if priority == "P0" and "error_guess" not in methods:
        methods.append("error_guess")
    return methods


def build_test_plan(root: Optional[Dict[str, Any]], mindmap_version_id: str = "") -> Dict[str, Any]:
    """生成结构化测试计划：测试点 → 场景 → 估算数量"""
    return _build_plan(collect_test_points(root), mindmap_version_id)


def build_test_plan_from_hierarchy(
    hierarchy: Optional[List[Dict[str, Any]]],
    mindmap_version_id: str = "",
) -> Dict[str, Any]:
    """基于确认后的功能层级规划：主功能 → 子功能 → 测试点"""
    points: List[Dict[str, Any]] = []
    for main in hierarchy or []:
        if not isinstance(main, dict):
            continue
        main_name = str(main.get("main_function") or "").strip()
        for sub in main.get("sub_functions") or []:
            if not isinstance(sub, dict):
                continue
            sub_name = str(sub.get("sub_function") or main_name).strip()
            for point in sub.get("test_points") or []:
                if not isinstance(point, dict) or not point.get("test_point_id"):
                    continue
                text = node_text(point)
                points.append({
                    "test_point_id": str(point["test_point_id"]),
                    "text": text,
                    "priority": _priority_of(point),
                    "path": [main_name or "未分类", sub_name or main_name or "未分类", text],
                })
    return _build_plan(points, mindmap_version_id)


def _build_plan(points: List[Dict[str, Any]], mindmap_version_id: str = "") -> Dict[str, Any]:
    planned_points: List[Dict[str, Any]] = []
    method_counter: Dict[str, int] = {}
    total = 0

    for index, point in enumerate(points):
        scenario_list: List[Dict[str, Any]] = []
        for method_index, method in enumerate(select_methods(point["text"], point["priority"])):
            meta = METHODS[method]
            count = min(meta["base_count"], MAX_CASES_PER_SCENARIO)
            if point["priority"] in ("P0", "P1"):
                count = min(count + 1, MAX_CASES_PER_SCENARIO)
            scenario_list.append({
                "scenario_id": f"SC-{index + 1:03d}-{method_index + 1}",
                "test_point_id": point["test_point_id"],
                "method": method,
                "method_label": meta["label"],
                "basis": f"测试点「{point['text']}」：{meta['reason']}",
                "priority": point["priority"],
                "estimated_case_count": count,
                "reason": meta["reason"],
            })
            method_counter[method] = method_counter.get(method, 0) + 1
            total += count

        planned_points.append({
            "test_point_id": point["test_point_id"],
            "text": point["text"],
            "priority": point["priority"],
            "path": point["path"],
            "scenarios": scenario_list,
            "estimated_case_count": sum(item["estimated_case_count"] for item in scenario_list),
        })

    return {
        "mindmap_version_id": mindmap_version_id,
        "total_test_points": len(planned_points),
        "total_estimated_cases": total,
        "methods_summary": method_counter,
        "test_points": planned_points,
    }


def _normalize_title(title: str) -> str:
    return re.sub(r"[\s，。、,:：;；()（）\[\]【】]+", "", str(title or "")).lower()


def _steps_of(case: Dict[str, Any]) -> List[str]:
    steps = case.get("steps")
    if isinstance(steps, list):
        return [str(step).strip() for step in steps if str(step).strip()]
    if isinstance(steps, str) and steps.strip():
        return [line.strip() for line in steps.splitlines() if line.strip()]
    return []


def validate_cases(
    cases: List[Dict[str, Any]],
    plan: Dict[str, Any],
    facts: Optional[Dict[str, Any]] = None,
    requirement_text: str = "",
) -> Dict[str, Any]:
    """结构校验 + 需求一致性校验，返回可定位的问题清单

    facts 为空时只做结构校验（保持旧行为）；传入事实卡后追加 fidelity 指标与
    quality_gate，用于发现「参数被替换成近似值」「引入原文没有的实体」这类
    结构完整但业务不可用的用例。
    """
    issues: List[Dict[str, Any]] = []
    seen_titles: Dict[str, int] = {}
    covered: set = set()
    valid = 0

    plan_points = {item["test_point_id"] for item in plan.get("test_points", [])}

    for index, case in enumerate(cases):
        case_tag = case.get("case_no") or f"#{index + 1}"
        problems: List[str] = []

        title = str(case.get("title") or "").strip()
        steps = _steps_of(case)
        expected = str(case.get("expected_result") or "").strip()
        priority = str(case.get("priority") or "").strip()
        point_id = str(case.get("test_point_id") or "").strip()

        # 1. 字段完整性
        if not title:
            problems.append("缺少用例标题")
        if not steps:
            problems.append("缺少测试步骤")
        if not expected:
            problems.append("缺少预期结果")
        if not priority:
            problems.append("缺少优先级")

        # 2. 步骤可执行性
        for step_no, step in enumerate(steps, start=1):
            if len(step) < 4:
                problems.append(f"第{step_no}步过于简略")
            if re.search(r"TODO|待补充|同上|TBD", step, re.IGNORECASE):
                problems.append(f"第{step_no}步含占位内容")

        # 3. 预期结果可验证
        if expected and len(expected) < 4:
            problems.append("预期结果过于简略")
        if expected and re.search(r"^(正常|正确|符合预期)$", expected):
            problems.append("预期结果不可验证")

        # 4. 语义重复（标题归一化后重复）
        normalized = _normalize_title(title)
        if normalized:
            if normalized in seen_titles:
                problems.append(f"与第 {seen_titles[normalized]} 条用例标题重复")
            else:
                seen_titles[normalized] = index + 1

        # 6. 来源依据：必须指向计划中的测试点
        if not point_id:
            problems.append("缺少 test_point_id 来源")
        elif plan_points and point_id not in plan_points:
            problems.append(f"test_point_id 不在计划中: {point_id}")
        else:
            covered.add(point_id)

        if problems:
            issues.append({"case": case_tag, "title": title, "problems": problems})
        else:
            valid += 1

    missing = sorted(plan_points - covered)
    coverage_ratio = (len(covered) / len(plan_points)) if plan_points else 0.0
    duplicate_count = sum(1 for issue in issues if any("重复" in p for p in issue["problems"]))

    report = {
        "total": len(cases),
        "valid": valid,
        "invalid": len(cases) - valid,
        "duplicate_count": duplicate_count,
        "duplicate_ratio": round(duplicate_count / len(cases), 4) if cases else 0.0,
        "covered_test_points": len(covered),
        "total_test_points": len(plan_points),
        "coverage_ratio": round(coverage_ratio, 4),
        "basis_ratio": round(len(covered) / len(cases), 4) if cases else 0.0,
        "missing_test_points": missing,
        "issues": issues,
    }

    if facts:
        fidelity = audit_cases(cases, facts, requirement_text)
        report["fidelity"] = fidelity

    # 逻辑反转：参数全对但语义读反（PRD「运行中均可修正」→ 用例「修正被禁止」）。
    # 不依赖事实卡，只要给了原文就能查。
    if requirement_text:
        logic = detect_logic_conflicts(cases, extract_rule_clauses(requirement_text), requirement_text)
        # LLM 复核轮：兜住规则四通道抓不到的同义/近义改写反转。默认关闭，
        # 失败静默降级，产物并入 logic.critic 用独立 kind 标记，不污染规则通道基线。
        logic["critic"] = run_logic_critic(cases, requirement_text)
        report["logic"] = logic

    if facts:
        gate_input = {
            **report,
            **(report.get("fidelity") or {}),
            "logic_conflict_ratio": (report.get("logic") or {}).get("conflict_ratio", 0.0),
        }
        report["quality_gate"] = quality_gate(gate_input)
        # 一致性缺陷只作为提示项，不改变 valid 计数（避免误杀合法测试数据）；
        # title 留空，避免被 persist_results 的「按标题过滤」误当成用例标题
        if fidelity.get("fabricated_entity_cases"):
            issues.append({
                "case": "fidelity",
                "kind": "疑似虚构实体",
                "title": "",
                "problems": [
                    f"{item['case']}: 出现原文未定义的实体 {item['entities']}"
                    for item in fidelity["fabricated_entity_cases"][:5]
                ],
            })
        if fidelity.get("ungrounded_cases"):
            issues.append({
                "case": "fidelity",
                "kind": "参数与原文不符",
                "title": "",
                "problems": [
                    f"{item['case']}: 原文未出现的参数 {item['metrics'][:3]}"
                    for item in fidelity["ungrounded_cases"][:5]
                ],
            })

    if report.get("logic", {}).get("conflicts"):
        issues.append({
            "case": "logic",
            "kind": "逻辑反转",
            "title": "",
            "problems": [
                f"{item['case']}: 断言「{item['assertion']}」与需求「{item['clause']}」极性相反"
                for item in report["logic"]["conflicts"][:8]
            ],
        })

    return report

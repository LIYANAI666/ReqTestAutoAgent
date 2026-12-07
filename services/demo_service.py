"""演示模式数据服务

演示模式的定位：**不调用任何 LLM、不写数据库、不消耗额度**，用一份预置数据集
把「需求解析 → 测试点脑图 → 测试用例」三段产物完整展示出来，让用户在没有
配置 API Key 的情况下也能判断产品是否符合预期。

设计约束：
1. 数据集只有一份（`DEMO_DATASET`），统计数字全部从数据本身推导，
   避免「写着 16 个测试点、实际只有 12 个」这类自相矛盾。
2. 脑图节点使用稳定 node_id，与真实工作流产出的 `BusinessNode` 结构一致，
   前端可以直接复用 `MindMapEditor` 渲染。
3. 用例字段与用例库对齐（case_no / priority / module / steps / expected_result），
   让演示产物看起来就是真实产物，而不是另一套假数据。
"""
from __future__ import annotations

from typing import Any, Dict, List

DATASET_ID = "demo-cart-v1"

REQUIREMENT_TITLE = "购物车模块需求说明（V2.3）"
REQUIREMENT_SOURCE = "PRD 片段 · 演示数据"

REQUIREMENT_TEXT = """一、需求背景
购物车是用户从「浏览商品」到「提交订单」的关键环节。本版本聚焦数量修改、库存与限购校验、
优惠券使用规则，减少下单链路上的歧义与客诉。

二、功能规则
1. 加入购物车：同一 SKU 重复加入时合并为一行，数量累加，不得新增重复行。
2. 数量修改：数量取值范围为 1 ~ 库存上限；数量为 0 时必须移除该商品，并提示「已从购物车移除」。
3. 库存上限：当数量超过库存时，必须自动截断为库存上限，并提示「库存不足，已调整为最大可购数量」。
4. 限购：营销活动商品单用户限购 3 件，超出时提示「该商品限购 3 件」。
5. 优惠券：同一订单仅可使用一张优惠券，多张优惠券不可叠加使用。
6. 结算：购物车为空时结算按钮应置灰不可点击，点击时提示「购物车为空」。
7. 失效商品：商品下架后应标记为「失效」，不参与金额计算，并支持一键清理。

三、非功能要求
1. 数量修改接口响应时间 P95 ≤ 300ms。
2. 同一购物车并发修改时，以最后一次提交为准，不允许出现数量错乱或负数。
"""

# 脑图：与真实工作流的 BusinessNode 结构保持一致（root / main_function / sub_function / test_point）
MINDMAP: Dict[str, Any] = {
    "node_id": "root",
    "text": "购物车模块",
    "node_type": "root",
    "children": [
        {
            "node_id": "mf-1",
            "text": "加入购物车",
            "node_type": "main_function",
            "children": [
                {
                    "node_id": "sf-1-1",
                    "text": "首次加入",
                    "node_type": "sub_function",
                    "children": [
                        {"node_id": "tp-1-1-1", "text": "已登录用户加入在售商品", "node_type": "test_point", "children": []},
                        {"node_id": "tp-1-1-2", "text": "未登录用户加入后跳转登录并保留购物车", "node_type": "test_point", "children": []},
                    ],
                },
                {
                    "node_id": "sf-1-2",
                    "text": "重复加入",
                    "node_type": "sub_function",
                    "children": [
                        {"node_id": "tp-1-2-1", "text": "同 SKU 重复加入合并为一行且数量累加", "node_type": "test_point", "children": []},
                        {"node_id": "tp-1-2-2", "text": "不同 SKU 加入后分行展示", "node_type": "test_point", "children": []},
                    ],
                },
            ],
        },
        {
            "node_id": "mf-2",
            "text": "数量管理",
            "node_type": "main_function",
            "children": [
                {
                    "node_id": "sf-2-1",
                    "text": "数量增减",
                    "node_type": "sub_function",
                    "children": [
                        {"node_id": "tp-2-1-1", "text": "加号递增至库存上限后禁用", "node_type": "test_point", "children": []},
                        {"node_id": "tp-2-1-2", "text": "减号递减至 0 时移除商品并提示", "node_type": "test_point", "children": []},
                        {"node_id": "tp-2-1-3", "text": "手动输入非法字符或负数被拦截", "node_type": "test_point", "children": []},
                    ],
                },
                {
                    "node_id": "sf-2-2",
                    "text": "库存与限购",
                    "node_type": "sub_function",
                    "children": [
                        {"node_id": "tp-2-2-1", "text": "输入数量等于库存上限时允许保存", "node_type": "test_point", "children": []},
                        {"node_id": "tp-2-2-2", "text": "输入数量超过库存时截断并提示", "node_type": "test_point", "children": []},
                        {"node_id": "tp-2-2-3", "text": "活动商品第 4 件被限购拦截", "node_type": "test_point", "children": []},
                    ],
                },
                {
                    "node_id": "sf-2-3",
                    "text": "并发修改",
                    "node_type": "sub_function",
                    "children": [
                        {"node_id": "tp-2-3-1", "text": "两端同时修改数量以最后一次提交为准", "node_type": "test_point", "children": []},
                    ],
                },
            ],
        },
        {
            "node_id": "mf-3",
            "text": "优惠券",
            "node_type": "main_function",
            "children": [
                {
                    "node_id": "sf-3-1",
                    "text": "单张使用",
                    "node_type": "sub_function",
                    "children": [
                        {"node_id": "tp-3-1-1", "text": "单张优惠券抵扣金额计算正确", "node_type": "test_point", "children": []},
                        {"node_id": "tp-3-1-2", "text": "不满足门槛的优惠券不可选", "node_type": "test_point", "children": []},
                    ],
                },
                {
                    "node_id": "sf-3-2",
                    "text": "互斥校验",
                    "node_type": "sub_function",
                    "children": [
                        {"node_id": "tp-3-2-1", "text": "两张优惠券不可同时勾选", "node_type": "test_point", "children": []},
                    ],
                },
            ],
        },
        {
            "node_id": "mf-4",
            "text": "结算",
            "node_type": "main_function",
            "children": [
                {
                    "node_id": "sf-4-1",
                    "text": "空车校验",
                    "node_type": "sub_function",
                    "children": [
                        {"node_id": "tp-4-1-1", "text": "购物车为空时结算按钮置灰", "node_type": "test_point", "children": []},
                    ],
                },
                {
                    "node_id": "sf-4-2",
                    "text": "金额计算",
                    "node_type": "sub_function",
                    "children": [
                        {"node_id": "tp-4-2-1", "text": "合计金额按数量与单价正确汇总", "node_type": "test_point", "children": []},
                        {"node_id": "tp-4-2-2", "text": "失效商品不计入合计金额", "node_type": "test_point", "children": []},
                    ],
                },
            ],
        },
        {
            "node_id": "mf-5",
            "text": "失效商品",
            "node_type": "main_function",
            "children": [
                {
                    "node_id": "sf-5-1",
                    "text": "下架处理",
                    "node_type": "sub_function",
                    "children": [
                        {"node_id": "tp-5-1-1", "text": "下架商品被标记为失效且不可结算", "node_type": "test_point", "children": []},
                        {"node_id": "tp-5-1-2", "text": "一键清理仅移除失效商品", "node_type": "test_point", "children": []},
                    ],
                },
            ],
        },
    ],
}

# 规则条款：从需求中抽取的可验证约束，modal 为触发抽取的模态词
RULE_CLAUSES: List[Dict[str, str]] = [
    {"id": "R1", "modal": "不得", "text": "同一 SKU 重复加入时合并为一行，数量累加，不得新增重复行。"},
    {"id": "R2", "modal": "必须", "text": "数量为 0 时必须移除该商品，并提示「已从购物车移除」。"},
    {"id": "R3", "modal": "必须", "text": "数量超过库存时必须自动截断为库存上限并提示。"},
    {"id": "R4", "modal": "限购", "text": "营销活动商品单用户限购 3 件，超出时提示「该商品限购 3 件」。"},
    {"id": "R5", "modal": "仅", "text": "同一订单仅可使用一张优惠券，多张优惠券不可叠加使用。"},
    {"id": "R6", "modal": "应", "text": "购物车为空时结算按钮应置灰不可点击，点击时提示「购物车为空」。"},
    {"id": "R7", "modal": "应", "text": "商品下架后应标记为「失效」，不参与金额计算，并支持一键清理。"},
]

# 风险提示：对应真实校验里的「规则冲突 / 边界缺失 / 不可测表述」
RISKS: List[Dict[str, str]] = [
    {
        "level": "high",
        "title": "边界值密集，容易漏测",
        "detail": "数量 0、库存上限、库存上限 + 1、限购 3 件与第 4 件，四组边界必须各自成用例。",
    },
    {
        "level": "medium",
        "title": "并发语义未定义冲突策略",
        "detail": "需求只写「以最后一次提交为准」，未说明版本号或时间戳依据，需在接口层确认。",
    },
    {
        "level": "medium",
        "title": "优惠券互斥缺少提示文案",
        "detail": "规则要求不可叠加，但未定义用户同时勾选两张券时的提示内容，属于不可测表述。",
    },
    {
        "level": "low",
        "title": "失效商品与优惠券门槛的联动未覆盖",
        "detail": "清理失效商品后订单金额可能跌破优惠券门槛，需求未说明此时优惠券是否自动取消。",
    },
]

# 用例：字段与用例库对齐，steps 为有序字符串数组
CASES: List[Dict[str, Any]] = [
    {
        "case_no": "TC-001",
        "title": "同 SKU 重复加入购物车，合并为一行并累加数量",
        "priority": "P0",
        "test_type": "功能测试",
        "module": "加入购物车",
        "main_function": "加入购物车",
        "sub_function": "重复加入",
        "test_point_id": "tp-1-2-1",
        "preconditions": ["已登录普通用户", "商品 A 在售且库存 ≥ 5"],
        "steps": [
            "在商品 A 详情页点击「加入购物车」",
            "返回商品 A 详情页，再次点击「加入购物车」",
            "打开购物车页面",
        ],
        "expected_result": "购物车中商品 A 仅一行，数量显示为 2，不出现重复行",
        "tags": ["购物车", "合并", "规则 R1"],
    },
    {
        "case_no": "TC-002",
        "title": "不同 SKU 分别加入购物车后分行展示",
        "priority": "P1",
        "test_type": "功能测试",
        "module": "加入购物车",
        "main_function": "加入购物车",
        "sub_function": "重复加入",
        "test_point_id": "tp-1-2-2",
        "preconditions": ["已登录普通用户", "商品 A、商品 B 均在售"],
        "steps": ["加入商品 A", "加入商品 B", "打开购物车页面"],
        "expected_result": "购物车展示两行，分别为商品 A 与商品 B，数量各为 1",
        "tags": ["购物车", "多商品"],
    },
    {
        "case_no": "TC-003",
        "title": "未登录用户加入购物车后跳转登录并保留购物车",
        "priority": "P1",
        "test_type": "功能测试",
        "module": "加入购物车",
        "main_function": "加入购物车",
        "sub_function": "首次加入",
        "test_point_id": "tp-1-1-2",
        "preconditions": ["未登录状态", "商品 A 在售"],
        "steps": ["在商品 A 详情页点击「加入购物车」", "完成登录", "打开购物车页面"],
        "expected_result": "登录后购物车仍包含商品 A，数量为 1",
        "tags": ["购物车", "登录态"],
    },
    {
        "case_no": "TC-004",
        "title": "数量减至 0 时移除商品并提示",
        "priority": "P0",
        "test_type": "功能测试",
        "module": "数量管理",
        "main_function": "数量管理",
        "sub_function": "数量增减",
        "test_point_id": "tp-2-1-2",
        "preconditions": ["购物车中有商品 A，数量为 1"],
        "steps": ["点击商品 A 数量「-」按钮", "观察页面提示与列表变化"],
        "expected_result": "商品 A 从购物车移除，并提示「已从购物车移除」",
        "tags": ["购物车", "边界值", "规则 R2"],
    },
    {
        "case_no": "TC-005",
        "title": "手动输入数量超过库存时截断为库存上限",
        "priority": "P0",
        "test_type": "功能测试",
        "module": "数量管理",
        "main_function": "数量管理",
        "sub_function": "库存与限购",
        "test_point_id": "tp-2-2-2",
        "preconditions": ["购物车中有商品 A，库存为 3"],
        "steps": ["在数量输入框输入 10", "按回车或点击页面空白处提交"],
        "expected_result": "数量被截断为 3，并提示「库存不足，已调整为最大可购数量」",
        "tags": ["购物车", "库存", "规则 R3"],
    },
    {
        "case_no": "TC-006",
        "title": "数量等于库存上限时允许保存",
        "priority": "P1",
        "test_type": "边界值测试",
        "module": "数量管理",
        "main_function": "数量管理",
        "sub_function": "库存与限购",
        "test_point_id": "tp-2-2-1",
        "preconditions": ["购物车中有商品 A，库存为 3"],
        "steps": ["在数量输入框输入 3 并提交", "刷新购物车页面"],
        "expected_result": "数量保存为 3，刷新后仍为 3，无任何截断提示",
        "tags": ["购物车", "边界值"],
    },
    {
        "case_no": "TC-007",
        "title": "活动商品第 4 件被限购规则拦截",
        "priority": "P0",
        "test_type": "功能测试",
        "module": "数量管理",
        "main_function": "数量管理",
        "sub_function": "库存与限购",
        "test_point_id": "tp-2-2-3",
        "preconditions": ["已登录用户", "活动商品 A 库存 10，限购 3 件"],
        "steps": ["将商品 A 数量改为 3", "再次尝试将数量改为 4"],
        "expected_result": "数量保持 3，并提示「该商品限购 3 件」",
        "tags": ["购物车", "限购", "规则 R4"],
    },
    {
        "case_no": "TC-008",
        "title": "数量输入非法字符时被拦截且不改变原数量",
        "priority": "P2",
        "test_type": "异常测试",
        "module": "数量管理",
        "main_function": "数量管理",
        "sub_function": "数量增减",
        "test_point_id": "tp-2-1-3",
        "preconditions": ["购物车中有商品 A，数量为 2"],
        "steps": ["在数量输入框输入「abc」", "再输入「-1」"],
        "expected_result": "输入被拦截，数量保持为 2，不出现负数或报错白屏",
        "tags": ["购物车", "异常输入"],
    },
    {
        "case_no": "TC-009",
        "title": "两张优惠券不可同时勾选",
        "priority": "P0",
        "test_type": "功能测试",
        "module": "优惠券",
        "main_function": "优惠券",
        "sub_function": "互斥校验",
        "test_point_id": "tp-3-2-1",
        "preconditions": ["账号持有优惠券 C1、C2", "购物车金额同时满足两张券门槛"],
        "steps": ["在结算页勾选优惠券 C1", "再勾选优惠券 C2"],
        "expected_result": "C1 自动取消勾选，仅 C2 生效，订单只抵扣一张券的金额",
        "tags": ["优惠券", "互斥", "规则 R5"],
    },
    {
        "case_no": "TC-010",
        "title": "购物车为空时结算按钮置灰",
        "priority": "P1",
        "test_type": "功能测试",
        "module": "结算",
        "main_function": "结算",
        "sub_function": "空车校验",
        "test_point_id": "tp-4-1-1",
        "preconditions": ["购物车中无任何商品"],
        "steps": ["打开购物车页面", "尝试点击结算按钮"],
        "expected_result": "结算按钮为置灰不可点击状态；触发点击时提示「购物车为空」",
        "tags": ["结算", "空态", "规则 R6"],
    },
    {
        "case_no": "TC-011",
        "title": "失效商品不计入合计金额",
        "priority": "P1",
        "test_type": "功能测试",
        "module": "结算",
        "main_function": "结算",
        "sub_function": "金额计算",
        "test_point_id": "tp-4-2-2",
        "preconditions": ["购物车含商品 A（¥100 × 2）与已下架商品 B（¥50 × 1）"],
        "steps": ["打开购物车页面", "查看合计金额"],
        "expected_result": "商品 B 标记为失效，合计金额为 ¥200，不含商品 B 的 ¥50",
        "tags": ["结算", "金额", "规则 R7"],
    },
    {
        "case_no": "TC-012",
        "title": "一键清理仅移除失效商品",
        "priority": "P2",
        "test_type": "功能测试",
        "module": "失效商品",
        "main_function": "失效商品",
        "sub_function": "下架处理",
        "test_point_id": "tp-5-1-2",
        "preconditions": ["购物车含 1 件在售商品与 2 件失效商品"],
        "steps": ["点击「一键清理失效商品」", "查看购物车列表"],
        "expected_result": "仅 2 件失效商品被移除，在售商品仍保留，合计金额同步更新",
        "tags": ["购物车", "清理", "规则 R7"],
    },
]

def _summary_text(counts: Dict[str, int]) -> str:
    """解析摘要：数字全部来自脑图与规则统计，避免与树结构不一致。"""
    return (
        f"识别出 {counts['main_functions']} 个主功能、{counts['sub_functions']} 个子功能、"
        f"{counts['test_points']} 个测试点，抽取 {counts['rule_clauses']} 条可验证规则。"
        "其中数量 0、库存上限、限购 3 件、失效商品金额四处属于边界值密集区，建议优先覆盖。"
    )


def _count_nodes(node: Dict[str, Any], node_type: str) -> int:
    total = 1 if node.get("node_type") == node_type else 0
    for child in node.get("children") or []:
        total += _count_nodes(child, node_type)
    return total


def _priority_stats(cases: List[Dict[str, Any]]) -> Dict[str, int]:
    stats = {"P0": 0, "P1": 0, "P2": 0, "P3": 0}
    for case in cases:
        key = str(case.get("priority") or "P2")
        stats[key] = stats.get(key, 0) + 1
    return stats


def get_demo_dataset() -> Dict[str, Any]:
    """返回完整的演示数据集（纯静态，不读库、不调模型）。"""
    counts = {
        "main_functions": _count_nodes(MINDMAP, "main_function"),
        "sub_functions": _count_nodes(MINDMAP, "sub_function"),
        "test_points": _count_nodes(MINDMAP, "test_point"),
        "rule_clauses": len(RULE_CLAUSES),
        "cases": len(CASES),
        "risks": len(RISKS),
    }
    return {
        "dataset_id": DATASET_ID,
        "project": {
            "name": "演示项目 · 电商购物车",
            "description": "预置需求与产物，用于在没有配置模型的情况下体验完整链路。",
        },
        "requirement": {
            "title": REQUIREMENT_TITLE,
            "source": REQUIREMENT_SOURCE,
            "text": REQUIREMENT_TEXT,
        },
        "analysis": {
            "summary": _summary_text(counts),
            "counts": counts,
            "rule_clauses": RULE_CLAUSES,
            "risks": RISKS,
        },
        "mindmap": MINDMAP,
        "cases": CASES,
        "case_stats": _priority_stats(CASES),
    }

"""P4 测试规划与用例校验单元测试"""
from services.test_planning_service import (
    build_test_plan,
    collect_test_points,
    select_methods,
    validate_cases,
)


def _root():
    return {
        "node_id": "root",
        "node_type": "root",
        "text": "电商下单",
        "children": [
            {
                "node_id": "mf-1",
                "node_type": "main_function",
                "text": "购物车",
                "children": [
                    {
                        "node_id": "sf-1",
                        "node_type": "sub_function",
                        "text": "添加商品",
                        "children": [
                            {"node_id": "tp-1", "node_type": "test_point", "text": "未登录添加商品", "priority": "P0"},
                            {"node_id": "tp-2", "node_type": "test_point", "text": "库存为0时不可下单", "priority": "P1"},
                        ],
                    }
                ],
            }
        ],
    }


def test_collect_test_points_keeps_path():
    points = collect_test_points(_root())
    assert [p["test_point_id"] for p in points] == ["tp-1", "tp-2"]
    assert points[0]["path"] == ["电商下单", "购物车", "添加商品", "未登录添加商品"]
    assert points[0]["priority"] == "P0"


def test_select_methods_by_keyword():
    assert "scenario" in select_methods("未登录添加商品", "P0")
    assert "boundary" in select_methods("库存为0时不可下单", "P1")
    # 无关键词时给默认方法
    assert select_methods("查看商品详情", "P2") == ["equivalence", "scenario"]


def test_build_test_plan_counts_and_reasons():
    plan = build_test_plan(_root(), "MV-1")
    assert plan["total_test_points"] == 2
    assert plan["total_estimated_cases"] > 0
    for point in plan["test_points"]:
        assert point["scenarios"]
        for scene in point["scenarios"]:
            assert scene["basis"]
            assert scene["estimated_case_count"] >= 1
    assert sum(p["estimated_case_count"] for p in plan["test_points"]) == plan["total_estimated_cases"]


def _case(**overrides):
    data = {
        "title": "未登录点击加入购物车跳转登录",
        "test_point_id": "tp-1",
        "priority": "P0",
        "preconditions": "处于未登录状态",
        "steps": ["打开商品详情页", "点击加入购物车"],
        "expected_result": "跳转到登录页面并保留商品",
    }
    data.update(overrides)
    return data


def test_validate_accepts_qualified_case():
    plan = build_test_plan(_root(), "MV-1")
    report = validate_cases([_case()], plan)
    assert report["valid"] == 1
    assert report["invalid"] == 0
    assert report["covered_test_points"] == 1
    assert report["missing_test_points"] == ["tp-2"]


def test_validate_detects_duplicate_and_placeholder():
    plan = build_test_plan(_root(), "MV-1")
    cases = [
        _case(),
        _case(steps=["TODO 补充步骤"]),
    ]
    report = validate_cases(cases, plan)
    assert report["duplicate_count"] == 1
    assert report["invalid"] >= 1
    problems = [p for issue in report["issues"] for p in issue["problems"]]
    assert any("重复" in p for p in problems)
    assert any("占位" in p for p in problems)


def test_validate_detects_unknown_test_point():
    plan = build_test_plan(_root(), "MV-1")
    report = validate_cases([_case(test_point_id="tp-unknown")], plan)
    assert report["invalid"] == 1
    assert any("不在计划中" in p for issue in report["issues"] for p in issue["problems"])


def test_validate_rejects_unverifiable_expected_result():
    plan = build_test_plan(_root(), "MV-1")
    report = validate_cases([_case(expected_result="正确")], plan)
    assert report["invalid"] == 1


# ==================== 回归：脑图节点真实字段是 label，不是 text ====================

def _root_with_label():
    """与 WorkflowService._normalize_node 输出保持一致的真实结构（用 label）"""
    return {
        "node_id": "root",
        "node_type": "root",
        "label": "优惠券中心",
        "priority": "P0",
        "children": [
            {
                "node_id": "mf-1",
                "node_type": "main_function",
                "label": "下单使用",
                "priority": "P0",
                "children": [
                    {
                        "node_id": "sf-1",
                        "node_type": "sub_function",
                        "label": "用券限制",
                        "priority": "P0",
                        "children": [
                            {
                                "node_id": "tp-1",
                                "node_type": "test_point",
                                "label": "同一订单只能使用1张券",
                                "priority": "P0",
                                "description": "多张券不可叠加",
                            }
                        ],
                    }
                ],
            }
        ],
    }


def test_collect_test_points_reads_label():
    """回归：真实脑图节点只有 label，测试点文本不能为空

    缺陷表现：text 恒为空 → 生成阶段所有用例标题退化为
    「【阻塞】<node_id>：测试点描述为空导致无法生成业务用例」。
    """
    points = collect_test_points(_root_with_label())

    assert len(points) == 1
    assert points[0]["text"] == "同一订单只能使用1张券"
    assert points[0]["path"] == ["优惠券中心", "下单使用", "用券限制", "同一订单只能使用1张券"]


def test_build_test_plan_from_label_root_has_scenarios():
    plan = build_test_plan(_root_with_label())

    assert plan["total_test_points"] == 1
    assert plan["total_estimated_cases"] > 0
    scenario = plan["test_points"][0]["scenarios"][0]
    assert "同一订单只能使用1张券" in scenario["basis"]


def test_node_text_prefers_text_then_label():
    from services.test_planning_service import node_text

    assert node_text({"text": "A", "label": "B"}) == "A"
    assert node_text({"label": "B"}) == "B"
    assert node_text({"description": "C"}) == "C"
    assert node_text({}) == ""

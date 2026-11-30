"""P1-2 功能层级分析单测。"""
from orchestrator.graph.nodes import build_function_hierarchy
from services.test_planning_service import build_test_plan_from_hierarchy


def _three_level_tree():
    return {
        "node_id": "root",
        "node_type": "root",
        "text": "商城",
        "children": [
            {
                "node_id": "m1",
                "node_type": "main_function",
                "text": "购物车",
                "children": [
                    {
                        "node_id": "s1",
                        "node_type": "sub_function",
                        "text": "添加商品",
                        "children": [
                            {"node_id": "p1", "node_type": "test_point", "text": "未登录添加商品跳登录", "priority": "P0"},
                            {"node_id": "p2", "node_type": "test_point", "text": "库存不足时提示", "priority": "P1"},
                        ],
                    },
                    {
                        "node_id": "s2",
                        "node_type": "sub_function",
                        "text": "删除商品",
                        "children": [
                            {"node_id": "p3", "node_type": "test_point", "text": "删除后数量减少", "priority": "P2"},
                        ],
                    },
                ],
            },
            {
                "node_id": "m2",
                "node_type": "main_function",
                "text": "下单",
                "children": [
                    {"node_id": "p4", "node_type": "test_point", "text": "提交订单成功", "priority": "P0"},
                ],
            },
        ],
    }


def test_build_hierarchy_three_levels():
    hierarchy = build_function_hierarchy(_three_level_tree())

    assert [item["main_function"] for item in hierarchy] == ["购物车", "下单"]
    cart = hierarchy[0]
    assert [sub["sub_function"] for sub in cart["sub_functions"]] == ["添加商品", "删除商品"]
    assert [point["test_point_id"] for point in cart["sub_functions"][0]["test_points"]] == ["p1", "p2"]
    assert cart["sub_functions"][0]["test_points"][0]["priority"] == "P0"

    order = hierarchy[1]
    assert order["sub_functions"][0]["test_points"][0]["test_point_id"] == "p4"


def test_build_hierarchy_two_levels_uses_root_as_main():
    tree = {
        "node_id": "root",
        "node_type": "root",
        "text": "电商下单",
        "children": [
            {"node_id": "tp-1", "node_type": "test_point", "text": "未登录添加商品", "priority": "P0"},
        ],
    }
    hierarchy = build_function_hierarchy(tree)

    assert len(hierarchy) == 1
    assert hierarchy[0]["main_function"] == "电商下单"
    assert hierarchy[0]["sub_functions"][0]["test_points"][0]["test_point_id"] == "tp-1"


def test_plan_from_hierarchy_covers_all_points():
    hierarchy = build_function_hierarchy(_three_level_tree())
    plan = build_test_plan_from_hierarchy(hierarchy, "MV-1")

    assert plan["mindmap_version_id"] == "MV-1"
    assert plan["total_test_points"] == 4
    assert plan["total_estimated_cases"] > 0
    paths = [point["path"] for point in plan["test_points"]]
    assert ["购物车", "添加商品", "未登录添加商品跳登录"] in paths

"""P3 工作流状态与脑图规范化单元测试"""
from orchestrator.graph.state import (
    NODE_TYPES,
    default_state,
    normalize_mindmap,
)


def _tree():
    return {
        "node_id": "root",
        "text": "电商下单",
        "children": [
            {
                "node_id": "mf-1",
                "text": "购物车",
                "children": [
                    {
                        "node_id": "sf-1",
                        "text": "添加商品",
                        "children": [
                            {"node_id": "tp-1", "text": "未登录添加商品"},
                        ],
                    }
                ],
            }
        ],
    }


def test_default_state_contains_required_keys():
    state = default_state("GR-1", "u1")
    assert state["task_id"] == "GR-1"
    assert state["stage"] == "pending"
    assert state["status"] == "running"
    assert state["errors"] == []
    assert state["metrics"] == []


def test_normalize_valid_tree_fills_type_and_parent():
    result = normalize_mindmap(_tree())
    assert result["ok"] is True
    root = result["root_node"]
    assert root["node_type"] == "root"
    assert root["parent_id"] is None

    main = root["children"][0]
    assert main["node_type"] == "main_function"
    assert main["parent_id"] == "root"

    sub = main["children"][0]
    assert sub["node_type"] == "sub_function"

    tp = sub["children"][0]
    assert tp["node_type"] == "test_point"
    assert tp["parent_id"] == "sf-1"


def test_normalize_rejects_duplicate_node_id():
    tree = _tree()
    tree["children"].append({"node_id": "mf-1", "text": "重复节点"})
    result = normalize_mindmap(tree)
    assert result["ok"] is False
    assert any("重复" in item["reason"] for item in result["errors"])


def test_normalize_rejects_invalid_node_type():
    tree = _tree()
    tree["node_type"] = "unknown_type"
    result = normalize_mindmap(tree)
    assert result["ok"] is False
    assert result["root_node"]["node_type"] in NODE_TYPES
    assert any("node_type" in item["reason"] for item in result["errors"])


def test_normalize_rejects_parent_mismatch():
    tree = _tree()
    tree["children"][0]["parent_id"] = "wrong-parent"
    result = normalize_mindmap(tree)
    assert result["ok"] is False
    assert any("parent_id" in item["reason"] for item in result["errors"])


def test_normalize_rejects_missing_root():
    result = normalize_mindmap({})
    assert result["ok"] is False
    assert result["errors"][0]["path"] == "root_node"

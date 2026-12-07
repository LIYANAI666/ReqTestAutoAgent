"""演示模式接口回归测试。

覆盖：需要登录、数据集结构完整、统计数字与脑图一致、用例字段可用于渲染。
"""
from services.demo_service import DATASET_ID

DEMO_API = "/api/v1/demo/dataset"
GUEST_API = "/api/v1/auth/guest"


def _token(client) -> str:
    return client.post(GUEST_API).json()["data"]["token"]


def _walk(node: dict):
    yield node
    for child in node.get("children") or []:
        yield from _walk(child)


def test_demo_dataset_requires_auth(test_app):
    """未登录不能读取演示数据（走统一 token 中间件）。

    注意：`client` 夹具会自动注入 Authorization 头，这里必须用裸 TestClient。
    """
    from fastapi.testclient import TestClient

    with TestClient(test_app) as raw:
        assert raw.get(DEMO_API).status_code == 401


def test_demo_dataset_shape(client):
    """数据集包含需求、解析、脑图、用例四段产物。"""
    response = client.get(DEMO_API, headers={"Authorization": f"Bearer {_token(client)}"})
    assert response.status_code == 200

    body = response.json()
    assert body["success"] is True
    data = body["data"]
    assert data["dataset_id"] == DATASET_ID

    assert data["requirement"]["text"].strip()
    assert data["analysis"]["rule_clauses"]
    assert data["analysis"]["risks"]
    assert data["mindmap"]["node_type"] == "root"
    assert len(data["cases"]) >= 10


def test_demo_counts_match_mindmap(client):
    """解析摘要里的数量必须与脑图节点数一致，不能出现自相矛盾的数字。"""
    data = client.get(
        DEMO_API, headers={"Authorization": f"Bearer {_token(client)}"}
    ).json()["data"]

    nodes = list(_walk(data["mindmap"]))
    counts = data["analysis"]["counts"]
    for node_type, key in (
        ("main_function", "main_functions"),
        ("sub_function", "sub_functions"),
        ("test_point", "test_points"),
    ):
        assert counts[key] == sum(1 for n in nodes if n["node_type"] == node_type)

    assert counts["cases"] == len(data["cases"])
    assert counts["rule_clauses"] == len(data["analysis"]["rule_clauses"])
    # 摘要文案引用的也是同一组数字
    assert str(counts["test_points"]) in data["analysis"]["summary"]


def test_demo_node_ids_are_unique(client):
    """脑图 node_id 必须唯一，否则前端渲染会串节点。"""
    data = client.get(
        DEMO_API, headers={"Authorization": f"Bearer {_token(client)}"}
    ).json()["data"]
    ids = [n["node_id"] for n in _walk(data["mindmap"])]
    assert len(ids) == len(set(ids))


def test_demo_cases_are_renderable(client):
    """用例字段齐备，优先级与用例库枚举一致。"""
    data = client.get(
        DEMO_API, headers={"Authorization": f"Bearer {_token(client)}"}
    ).json()["data"]

    case_nos = set()
    for case in data["cases"]:
        assert case["case_no"] not in case_nos, "用例编号重复"
        case_nos.add(case["case_no"])
        assert case["title"]
        assert case["priority"] in {"P0", "P1", "P2", "P3"}
        assert case["module"]
        assert case["preconditions"]
        assert case["steps"] and all(isinstance(s, str) and s.strip() for s in case["steps"])
        assert case["expected_result"]

    stats = data["case_stats"]
    assert sum(stats.values()) == len(data["cases"])

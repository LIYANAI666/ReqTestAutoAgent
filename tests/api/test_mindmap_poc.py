"""
脑图 PoC 快照接口测试

验证：
- 无数据时返回 version_no=0
- 首次保存生成 v1 并可按快照读回
- base_version 落后时返回 409（乐观锁）
- 基于最新版本可继续生成 v2
"""

SNAPSHOT_URL = "/api/v1/mindmaps/poc/snapshot"

SAMPLE_TREE = {
    "node_id": "root",
    "text": "电商下单流程",
    "node_type": "root",
    "children": [
        {
            "node_id": "mf-cart",
            "text": "购物车",
            "node_type": "main_function",
            "children": [
                {
                    "node_id": "sf-add",
                    "text": "添加商品",
                    "node_type": "sub_function",
                    "children": [
                        {
                            "node_id": "tp-add-1",
                            "text": "未登录添加商品",
                            "node_type": "test_point",
                            "children": [],
                        }
                    ],
                }
            ],
        }
    ],
}

SAMPLE_RENDER = {
    "layout": "logicalStructure",
    "theme": {"template": "default", "config": {}},
    "view": {"transform": {"scaleX": 1, "scaleY": 1, "translateX": 0, "translateY": 0}},
    "root": {
        "data": {"text": "电商下单流程", "node_id": "root", "node_type": "root", "uid": "root"},
        "children": [],
    },
}


def _save(client, base_version: int, summary: str = "测试保存"):
    return client.post(
        SNAPSHOT_URL,
        json={
            "base_version": base_version,
            "business_tree": SAMPLE_TREE,
            "render_snapshot": SAMPLE_RENDER,
            "change_summary": summary,
        },
    )


def test_get_empty_snapshot(client):
    resp = client.get(SNAPSHOT_URL)
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert body["data"]["version_no"] == 0
    assert body["data"]["business_tree"] is None
    assert body["data"]["render_snapshot"] is None


def test_save_then_get_snapshot(client):
    save_resp = _save(client, base_version=0)
    assert save_resp.status_code == 200, save_resp.text
    saved = save_resp.json()["data"]
    assert saved["version_no"] == 1
    assert saved["version_id"].startswith("MMV-")
    assert saved["business_tree"] == SAMPLE_TREE
    assert saved["render_snapshot"] == SAMPLE_RENDER

    get_resp = client.get(SNAPSHOT_URL)
    assert get_resp.status_code == 200
    loaded = get_resp.json()["data"]
    assert loaded["version_no"] == 1
    assert loaded["version_id"] == saved["version_id"]
    assert loaded["business_tree"]["children"][0]["text"] == "购物车"


def test_stale_base_version_returns_409(client):
    assert _save(client, base_version=0).status_code == 200
    stale = _save(client, base_version=0, summary="并发覆盖")
    assert stale.status_code == 409
    assert "版本冲突" in stale.json()["detail"]


def test_save_next_version(client):
    assert _save(client, base_version=0).status_code == 200
    second = _save(client, base_version=1, summary="第二次保存")
    assert second.status_code == 200
    assert second.json()["data"]["version_no"] == 2

    loaded = client.get(SNAPSHOT_URL).json()["data"]
    assert loaded["version_no"] == 2

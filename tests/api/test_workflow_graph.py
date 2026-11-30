"""P3 工作流接口测试（图服务用替身，不触发真实 LLM）"""
import pytest


class FakeGraphService:
    def __init__(self):
        self.states = {}

    def start(self, requirement_text="", user_id="", file_path="", **kwargs):
        task_id = "GR-TEST-1"
        self.states[task_id] = {
            "task_id": task_id,
            "stage": "mindmap_review",
            "status": "awaiting_mindmap_review",
            "interrupt": {"map_id": "MM-1", "total_nodes": 1},
            "errors": [],
        }
        return self.states[task_id]

    def get_status(self, task_id):
        return self.states.get(task_id, {"task_id": task_id, "status": "not_found"})

    def confirm(self, task_id, decision="confirm", map_data=None, comment=""):
        state = dict(self.states[task_id])
        state.update({
            "stage": "planning",
            "status": "awaiting_plan",
            "mindmap_version_id": "MV-1",
            "review_decision": decision,
        })
        self.states[task_id] = state
        return state

    def cancel(self, task_id):
        state = dict(self.states.get(task_id, {}))
        state["status"] = "cancelled"
        return state


@pytest.fixture()
def fake_service(test_app):
    from api.routes.workflow_graph import get_graph_service

    service = FakeGraphService()
    test_app.dependency_overrides[get_graph_service] = lambda: service
    yield service
    test_app.dependency_overrides.pop(get_graph_service, None)


def test_start_requires_input(client):
    resp = client.post("/api/v1/workflow/graph/start", json={"requirement_text": "  "})
    assert resp.status_code == 400


def test_start_and_query(client, fake_service):
    resp = client.post("/api/v1/workflow/graph/start", json={"requirement_text": "下单需求"})
    assert resp.status_code == 200
    assert resp.json()["stage"] == "mindmap_review"

    task_id = resp.json()["task_id"]
    resp = client.get(f"/api/v1/workflow/graph/{task_id}")
    assert resp.status_code == 200
    assert resp.json()["status"] == "awaiting_mindmap_review"


def test_query_unknown_task_returns_404(client, fake_service):
    resp = client.get("/api/v1/workflow/graph/GR-NOT-EXIST")
    assert resp.status_code == 404


def test_confirm_in_review_stage(client, fake_service):
    started = client.post("/api/v1/workflow/graph/start", json={"requirement_text": "下单需求"}).json()
    task_id = started["task_id"]

    resp = client.post(
        f"/api/v1/workflow/graph/{task_id}/confirm",
        json={"decision": "confirm", "comment": "确认"},
    )
    assert resp.status_code == 200
    assert resp.json()["stage"] == "planning"
    assert resp.json()["mindmap_version_id"] == "MV-1"


def test_confirm_in_wrong_stage_returns_409(client, fake_service):
    started = client.post("/api/v1/workflow/graph/start", json={"requirement_text": "下单需求"}).json()
    task_id = started["task_id"]
    client.post(f"/api/v1/workflow/graph/{task_id}/confirm", json={"decision": "confirm"})

    resp = client.post(f"/api/v1/workflow/graph/{task_id}/confirm", json={"decision": "confirm"})
    assert resp.status_code == 409

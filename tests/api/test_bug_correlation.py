"""历史缺陷关联接口回归测试。

重点覆盖：主流程只落 ``workflow_analyses``、不建 ``requirements`` 记录时，
``POST /bugs/correlate`` 仍能通过 ``analysis_id`` 定位需求。
"""
from types import SimpleNamespace

import pytest

ANALYSIS_ID = "ana-correlate-001"
ROW_ID = "row-correlate-001"
OTHER_USER = "other-user-999"


@pytest.fixture()
def analysis_row():
    """造一条需求分析记录（归属测试用户）"""
    from data.database import get_session
    from data.entities.workflow_entity import WorkflowAnalysisEntity

    session = get_session()
    try:
        session.add(
            WorkflowAnalysisEntity(
                id=ROW_ID,
                analysis_id=ANALYSIS_ID,
                user_id="test-user-001",
                source_type="document",
                source_name="下单用券需求",
                summary="用户下单时可使用优惠券抵扣",
                requirement_analysis={"business_rules": ["一单限用一张券"]},
                function_hierarchy={"name": "下单"},
                test_points_data=[{"id": "tp1", "text": "同一订单只用一张券"}],
                status="analyzed",
            )
        )
        session.commit()
    finally:
        session.close()

    yield ANALYSIS_ID

    session = get_session()
    try:
        session.query(WorkflowAnalysisEntity).filter_by(analysis_id=ANALYSIS_ID).delete()
        session.commit()
    finally:
        session.close()


@pytest.fixture()
def stub_llm(monkeypatch):
    """隔离两处 LLM 调用：需求解析与 BUG 关联"""
    captured = {}

    def fake_parse(self, text=None, file_path=None):
        captured["text"] = text
        return {
            "success": True,
            "requirement": SimpleNamespace(requirement_id="REQ-FROM-ANALYSIS"),
        }

    def fake_correlate(self, requirement, historical_bugs=None):
        captured["historical"] = historical_bugs
        return {
            "success": True,
            "similar_bugs": [],
            "bug_analysis": {},
            "exception_test_cases": [],
            "risk_assessment": {"risk_level": "low"},
            "metrics": {},
        }

    monkeypatch.setattr(
        "services.requirement_service.RequirementService.parse_requirement", fake_parse
    )
    monkeypatch.setattr("services.bug_service.BugService.correlate_bugs", fake_correlate)
    return captured


def test_correlate_resolves_requirement_from_analysis(client, analysis_row, stub_llm):
    response = client.post("/api/v1/bugs/correlate", json={"analysis_id": ANALYSIS_ID})

    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    # 需求文本由分析记录还原，且带上结构化事实与测试点
    text = stub_llm["text"]
    assert "下单用券需求" in text
    assert "一单限用一张券" in text
    assert "同一订单只用一张券" in text


def test_correlate_rejects_unknown_analysis(client, stub_llm):
    response = client.post("/api/v1/bugs/correlate", json={"analysis_id": "ana-not-exist"})

    assert response.status_code == 404


def test_correlate_requires_some_requirement_reference(client, stub_llm):
    response = client.post("/api/v1/bugs/correlate", json={})

    assert response.status_code == 422


def test_analysis_text_builder_skips_empty_fields():
    from api.routes.bug import _analysis_to_requirement_text

    row = SimpleNamespace(
        source_name=None,
        summary=None,
        requirement_analysis=None,
        function_hierarchy=None,
        test_points_data=None,
    )

    assert _analysis_to_requirement_text(row) == ""

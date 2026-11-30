"""P1-4 生成幂等与无效用例过滤单测。"""
import orchestrator.graph.nodes as nodes


def _case(title: str, case_no: str):
    return {
        "case_no": case_no,
        "title": title,
        "test_point_id": "tp-1",
        "steps": ["打开页面", "提交表单"],
        "expected_result": "提交成功并提示",
        "priority": "P1",
    }


def test_persist_filters_invalid_cases_and_replaces(monkeypatch):
    captured = {}

    def fake_save(cases, analysis_id, user_id, **kwargs):
        captured["cases"] = cases
        captured["analysis_id"] = analysis_id
        captured["kwargs"] = kwargs
        return len(cases)

    monkeypatch.setattr(nodes, "_save_cases", fake_save)

    state = {
        "analysis_id": "AN-P14",
        "user_id": "u1",
        "generation_task_id": "GEN-1",
        "cases": [_case("好用例", "TC-0001"), _case("坏用例", "TC-0002")],
        "validation": {
            "issues": [{"title": "坏用例", "problems": ["缺少测试步骤"]}],
        },
    }

    result = nodes.persist_results(state)

    assert result["status"] == "completed"
    assert [case["title"] for case in captured["cases"]] == ["好用例"]
    # 重复执行时按分析维度替换，避免重复用例
    assert captured["kwargs"]["replace"] is True
    assert result["metrics"][0]["skipped_invalid"] == 1


def test_persist_fails_when_all_cases_invalid(monkeypatch):
    monkeypatch.setattr(nodes, "_save_cases", lambda *args, **kwargs: 0)

    state = {
        "analysis_id": "AN-P14",
        "user_id": "u1",
        "cases": [_case("坏用例", "TC-0001")],
        "validation": {"issues": [{"title": "坏用例", "problems": ["缺少预期结果"]}]},
    }

    result = nodes.persist_results(state)

    assert result["status"] == "failed"
    assert result["metrics"][0]["saved"] == 0

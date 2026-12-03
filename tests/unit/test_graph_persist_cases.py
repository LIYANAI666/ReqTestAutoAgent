"""回归：persist_results 的 replace 参数必须真正透传到持久化层

真实缺陷（2026-12-03 真实模型冒烟暴露）：
`_save_cases()` 签名里没有 `replace`，但 persist_results 调用时传了
`replace=True` → TypeError: _save_cases() got an unexpected keyword argument 'replace'。
后果：脑图确认后走到落库必然失败，status=failed，一条用例都存不下来。
即使不传，函数体里还硬编码了 `replace=False`，会让「重新生成」无法清掉旧用例。

为什么单测没抓到：持久化层在测试里被整体替身，从未真正调用 `_save_cases`。
"""
import contextlib

import pytest

import data
import services.testcase_persistence as persistence
from orchestrator.graph import nodes


@contextlib.contextmanager
def _fake_session_scope():
    yield "fake-session"


@pytest.fixture
def captured(monkeypatch):
    box = {}

    def fake_persist(session, cases, **kwargs):
        box["session"] = session
        box["cases"] = cases
        box.update(kwargs)
        return len(cases)

    monkeypatch.setattr(data, "session_scope", _fake_session_scope)
    monkeypatch.setattr(persistence, "persist_generated_cases", fake_persist)
    return box


def test_save_cases_signature_accepts_replace():
    """签名层面兜底：调用方传 replace 时不能 TypeError"""
    import inspect

    params = inspect.signature(nodes._save_cases).parameters
    assert "replace" in params


def test_save_cases_forwards_replace_true(captured):
    saved = nodes._save_cases(
        [{"title": "用例1"}, {"title": "用例2"}],
        "AN-1",
        "u-1",
        replace=True,
    )

    assert saved == 2
    assert captured["replace"] is True, "replace=True 必须透传，否则重复生成会残留旧用例"


def test_save_cases_defaults_to_not_replace(captured):
    nodes._save_cases([{"title": "用例1"}], "AN-1", "u-1")

    assert captured["replace"] is False


def test_save_cases_forwards_scope_fields(captured):
    nodes._save_cases(
        [{"title": "用例1"}],
        "AN-1",
        "u-1",
        project_id="P-1",
        requirement_id="REQ-1",
        task_id="TASK-1",
    )

    assert captured["analysis_id"] == "AN-1"
    assert captured["user_id"] == "u-1"
    assert captured["project_id"] == "P-1"
    assert captured["requirement_id"] == "REQ-1"
    assert captured["task_id"] == "TASK-1"

"""LLM 复核轮（utils.logic_critic）单元测试。

复核轮用于兜住规则四通道抓不到的逻辑反转：称谓近义替换、中英标识错位、
隐式反转。默认关闭，开启后全量用例送 LLM，失败静默降级。

测试不真实调用 LLM：用 monkeypatch 替换 ``get_llm_client``，验证
——开关语义、prompt 构造、结果解析、失败降级四件事。
"""
import json

import pytest

from utils import logic_critic
from utils.logic_critic import _critic_payload, _parse_result, run_logic_critic

PRD = """
## 4.5 Power Play
- 主队在左、客队在右。
- 例如：主队受罚、客队无罚时，客队显示 Power Play，主队的罚时倒计时展示在客队优势区域旁。
- 主队、客队名称，为空时分别显示 `HOME`、`AWAY`。
"""


def _case(**kwargs):
    base = {
        "case_no": "TC-0001",
        "title": "Power Play 优势方展示",
        "priority": "P0",
        "preconditions": ["主队受罚"],
        "steps": ["制造主队受罚", "观察优势方展示"],
        "expected_result": "客队显示 Power Play。",
        "test_point_id": "tp-1",
    }
    base.update(kwargs)
    return base


class _FakeClient:
    """按调用返回预设响应的假 LLM 客户端。"""

    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def generate(self, prompt, system_message=None, **kwargs):
        self.calls.append({"prompt": prompt, "system": system_message, **kwargs})
        if not self.responses:
            return '{"is_reversal": false, "reason": "", "confidence": "high"}'
        return self.responses.pop(0)


def _install_fake(monkeypatch, responses):
    fake = _FakeClient(responses)
    monkeypatch.setattr(
        "integrations.llm.langchain_client.get_llm_client",
        lambda user_id=None, task=None: fake,
    )
    return fake


def test_disabled_returns_empty_and_never_calls_llm(monkeypatch):
    """开关关闭：零调用，返回 enabled=False 空结果。"""
    monkeypatch.setattr(logic_critic.settings, "LOGIC_CRITIC_ENABLED", False)
    fake = _install_fake(monkeypatch, ['{"is_reversal": true, "reason": "x", "confidence": "high"}'])

    result = run_logic_critic([_case()], PRD)

    assert result["enabled"] is False
    assert result["checked"] == 0
    assert result["findings"] == []
    assert fake.calls == []


def test_enabled_detects_near_synonym_reversal(monkeypatch):
    """开启后：近义改写反转（LLM 判 is_reversal=true）被计入 findings。"""
    monkeypatch.setattr(logic_critic.settings, "LOGIC_CRITIC_ENABLED", True)
    fake = _install_fake(
        monkeypatch,
        ['{"is_reversal": true, "reason": "需求主队受罚→客队优势，用例写成客队受罚→主队优势", "confidence": "high"}'],
    )

    result = run_logic_critic([_case()], PRD)

    assert result["enabled"] is True
    assert result["checked"] == 1
    assert result["reversal_count"] == 1
    assert result["findings"][0]["kind"] == "llm_critic"
    assert result["findings"][0]["case"] == "TC-0001"
    assert "主队受罚" in fake.calls[0]["prompt"]


def test_enabled_no_reversal(monkeypatch):
    """开启后：LLM 判非反转 → findings 为空。"""
    monkeypatch.setattr(logic_critic.settings, "LOGIC_CRITIC_ENABLED", True)
    _install_fake(
        monkeypatch,
        ['{"is_reversal": false, "reason": "", "confidence": "high"}'],
    )

    result = run_logic_critic([_case()], PRD)

    assert result["checked"] == 1
    assert result["reversal_count"] == 0
    assert result["findings"] == []


def test_llm_failure_silently_degrades(monkeypatch):
    """单条调用抛异常 → 静默降级，不抛错、不阻断。"""

    class _Boom:
        def generate(self, prompt, system_message=None, **kwargs):
            raise RuntimeError("network down")

    monkeypatch.setattr(logic_critic.settings, "LOGIC_CRITIC_ENABLED", True)
    monkeypatch.setattr(
        "integrations.llm.langchain_client.get_llm_client",
        lambda user_id=None, task=None: _Boom(),
    )

    result = run_logic_critic([_case(), _case(case_no="TC-0002", title="另一条")], PRD)

    assert result["enabled"] is True
    assert result["checked"] == 0
    assert result["findings"] == []


def test_failure_reason_is_recorded(monkeypatch):
    """失败原因必须进 errors/error，避免「检查 0 条」被误读成「没有反转」。

    真实场景：DeepSeek 余额耗尽返回 402，全部调用失败但 checked=0、findings=[]，
    若无错误记录会被当成「一切正常」。
    """

    class _PaymentRequired:
        def generate(self, prompt, system_message=None, **kwargs):
            raise RuntimeError("Error code: 402 - Insufficient Balance")

    monkeypatch.setattr(logic_critic.settings, "LOGIC_CRITIC_ENABLED", True)
    monkeypatch.setattr(
        "integrations.llm.langchain_client.get_llm_client",
        lambda user_id=None, task=None: _PaymentRequired(),
    )

    result = run_logic_critic([_case()], PRD)

    assert result["checked"] == 0
    assert result["errors"], "失败原因必须被记录"
    assert "402" in result["errors"][0]
    assert result["error"] and "402" in result["error"]


def test_client_init_failure_degrades_with_error(monkeypatch):
    """get_llm_client 本身抛异常（如无 key）→ 降级并记录 error。"""
    monkeypatch.setattr(logic_critic.settings, "LOGIC_CRITIC_ENABLED", True)

    def _raise(user_id=None, task=None):
        raise RuntimeError("no api key")

    monkeypatch.setattr(
        "integrations.llm.langchain_client.get_llm_client", _raise
    )

    result = run_logic_critic([_case()], PRD)

    assert result["enabled"] is True
    assert result["checked"] == 0
    assert result["findings"] == []
    assert result["error"]


def test_parse_result_handles_malformed(monkeypatch):
    assert _parse_result('{"is_reversal": true, "reason": "r", "confidence": "high"}')["is_reversal"] is True
    assert _parse_result("这不是 JSON") is None
    assert _parse_result('{"is_reversal": false, "reason": "", "confidence": "low"}')["is_reversal"] is False
    assert _parse_result("[]") is None


def test_payload_contains_clause_and_case_text():
    payload = _critic_payload(PRD, _case())
    assert "主队受罚" in payload
    assert "客队显示 Power Play" in payload
    assert "Power Play 优势方展示" in payload  # 标题进 payload
    assert "is_reversal" in payload


def test_payload_keeps_modality_free_rule():
    """防回归：payload 必须保留无模态词的归属规则。

    历史缺陷：初版复用 ``extract_rule_clauses`` 过滤条款，它只保留带「可/禁止」
    的句子，会把「主队受罚、客队无罚时，客队显示 Power Play」这类归属绑定规则
    整段丢弃（实测该段需求过滤后只剩「均可修正」1 条），导致模型看不到规则、
    连明显反转都判不出（真实 LLM 实测准确率 2/4）。修复为直接喂原文。
    """
    from utils.logic_conflicts import extract_rule_clauses

    # 确认 extract_rule_clauses 确实丢弃了这条归属规则（固化缺陷前提）
    clause_texts = [c["text"] for c in extract_rule_clauses(PRD)]
    assert not any("客队显示 Power Play" in t for t in clause_texts)

    # 而 payload 必须包含它
    payload = _critic_payload(PRD, _case())
    assert "客队显示 Power Play" in payload


def test_payload_truncates_overlong_requirement():
    long_prd = "规则" * 5000  # 10000 字，超过默认 8000
    payload = _critic_payload(long_prd, _case())
    assert "已截断" in payload

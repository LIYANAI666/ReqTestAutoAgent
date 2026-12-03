"""BUG 关联链路冒烟（进程内，不启 HTTP 服务）

目的：验证「需求解析 → exception_scenarios 落库 → BUG 关联 → exception_test_cases 非空」这条链路。
默认配合 scripts/stub_openai_server.py 使用：

    python scripts/stub_openai_server.py --port 8799
    python scripts/smoke_bug_correlate.py

也可以通过 --base-url / --model / --api-key 指向真实模型端点。
"""
import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", default="http://127.0.0.1:8799/v1")
    ap.add_argument("--model", default="stub-model")
    ap.add_argument("--api-key", default="sk-stub")
    ap.add_argument("--requirement", default=str(ROOT / "scripts" / "smoke_requirement.md"))
    args = ap.parse_args()

    os.environ["LLM_BASE_URL"] = args.base_url
    os.environ["LLM_MODEL"] = args.model
    os.environ["LLM_API_KEY"] = args.api_key
    os.environ.setdefault("OPENAI_API_KEY", args.api_key)

    text = Path(args.requirement).read_text(encoding="utf-8")

    from agents.requirement.requirement_parser_agent import RequirementParserAgent
    from agents.bug.bug_correlator_agent import BugCorrelatorAgent

    print("[1/3] 需求解析 ...")
    parsed = RequirementParserAgent().run({"text": text})
    if not parsed.is_success():
        print(f"  ✗ 解析失败: {parsed.error}")
        return 2
    req = parsed.data["requirement"]
    print(f"  功能点={len(req.function_points)} 业务规则={len(req.business_rules)} "
          f"异常场景={len(req.exception_scenarios)}")
    if not req.exception_scenarios:
        print("  ✗ exception_scenarios 为空，后续异常用例必然为 0")
        return 3

    print("[2/3] BUG 关联（无历史 BUG，走需求异常场景分支）...")
    correlated = BugCorrelatorAgent().run({"requirement": req, "historical_bugs": []})
    if not correlated.is_success():
        print(f"  ✗ 关联失败: {correlated.error}")
        return 4
    cases = correlated.data["exception_test_cases"]
    print(f"  异常用例={len(cases)} 风险等级="
          f"{correlated.data['risk_assessment'].get('risk_level')}")

    print("[3/3] 校验 ...")
    for case in cases:
        priority = getattr(case.priority, "value", case.priority)
        print(f"  - [{priority}] {case.test_id} {case.title}")
    if not cases:
        print("  ✗ exception_test_cases 为空")
        return 5

    print("\n✓ 冒烟通过：异常场景已贯通到异常测试用例")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

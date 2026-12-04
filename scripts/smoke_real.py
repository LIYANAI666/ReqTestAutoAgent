"""真实模型端到端冒烟：需求文本 → 测试点脑图 → 人工确认 → 用例落库

与单测的区别：全程走真实 HTTP + 真实 LLM 调用，不使用 monkeypatch。

用法（Key 通过环境变量传入，不落盘、不打印）：
    set LLM_API_KEY=sk-xxx
    set LLM_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
    set LLM_MODEL=qwen-plus
    .venv310\\Scripts\\python.exe scripts\\smoke_real.py

隔离性：
    - 业务库：data/smoke_<ts>.db（独立 SQLite，启动时自动 alembic upgrade head）
    - 检查点：data/smoke_ckpt_<ts>.db
    - 不读写 data/reqtestagent.db；默认结束后清理临时库，--keep-db 可保留排查

判定：
    - status 必须走到 completed
    - 脑图不能是「未分类功能」降级结果（说明 LLM 没真正生效）
    - 用例库必须能查到本次生成的用例，且含 test_point_id / steps / expected_result
    任一不满足即非零退出。
"""
import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]

# 自动加载项目根 .env（Key 已在 .env 中时无需再手动 set；环境变量优先，不覆盖已有值）
try:
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env", override=False)
except Exception:  # dotenv 缺失时保持原有「手动 set 环境变量」用法
    pass


def log(msg: str) -> None:
    print(f"[{datetime.now():%H:%M:%S}] {msg}", flush=True)


def fail(msg: str, code: int = 2) -> "NoReturn":  # noqa: F821
    print(f"\n[FAIL] {msg}", flush=True)
    sys.exit(code)


def wait_health(client: httpx.Client, base: str, timeout: float = 120.0) -> None:
    deadline = time.time() + timeout
    last = ""
    while time.time() < deadline:
        try:
            resp = client.get(f"{base}/health", timeout=5)
            if resp.status_code == 200:
                log(f"服务就绪：{resp.json().get('status')}")
                return
            last = f"HTTP {resp.status_code}"
        except Exception as exc:  # noqa: BLE001
            last = str(exc)
        time.sleep(1.5)
    fail(f"服务在 {timeout}s 内未就绪：{last}")


def collect_labels(node: dict, level: int = 0) -> list:
    rows = [("  " * level) + str(node.get("label") or node.get("text") or "")]
    for child in node.get("children") or []:
        rows.extend(collect_labels(child, level + 1))
    return rows


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--requirement", default=str(ROOT / "scripts" / "smoke_requirement.md"))
    parser.add_argument("--port", type=int, default=8123)
    parser.add_argument("--keep-db", action="store_true")
    parser.add_argument("--timeout", type=float, default=900.0, help="单次生成请求超时（秒）")
    parser.add_argument(
        "--logic-critic",
        action="store_true",
        help="启用逻辑反转 LLM 复核轮（每用例一次额外 LLM 调用，成本 +20%%）",
    )
    args = parser.parse_args()

    api_key = (os.getenv("LLM_API_KEY") or "").strip()
    if not api_key:
        fail("未设置 LLM_API_KEY，无法进行真实模型冒烟", 1)

    requirement_path = Path(args.requirement)
    if not requirement_path.is_file():
        fail(f"需求文件不存在：{requirement_path}", 1)
    requirement_text = requirement_path.read_text(encoding="utf-8").strip()

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    db_path = ROOT / "data" / f"smoke_{ts}.db"
    ckpt_path = ROOT / "data" / f"smoke_ckpt_{ts}.db"
    server_log = ROOT / "data" / f"smoke_server_{ts}.log"
    report_path = ROOT / "data" / f"smoke_report_{ts}.json"

    env = os.environ.copy()
    env.update({
        "DATABASE_URL": f"sqlite:///{db_path.as_posix()}",
        "GRAPH_CHECKPOINT_DB": ckpt_path.as_posix(),
        "ENVIRONMENT": "development",
        "AUTO_MIGRATE_ON_STARTUP": "true",
        "LOG_LEVEL": "WARNING",
        "CACHE_ENABLED": "false",
        "PYTHONUTF8": "1",
        "LOGIC_CRITIC_ENABLED": "true" if args.logic_critic else "false",
    })

    base = f"http://127.0.0.1:{args.port}"
    log(f"需求文件：{requirement_path.name}（{len(requirement_text)} 字）")
    log(f"模型：{os.getenv('LLM_MODEL', '<默认>')} @ {os.getenv('LLM_BASE_URL', '<默认>')}"
        f"；LLM 复核轮 {'开启' if args.logic_critic else '关闭'}")

    server = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "api.main:app",
         "--host", "127.0.0.1", "--port", str(args.port), "--log-level", "warning"],
        cwd=str(ROOT),
        env=env,
        stdout=server_log.open("w", encoding="utf-8"),
        stderr=subprocess.STDOUT,
    )

    report = {"started_at": ts, "steps": {}, "verdict": "failed"}
    exit_code = 2
    try:
        with httpx.Client(timeout=60) as client:
            wait_health(client, base)

        with httpx.Client(timeout=args.timeout) as client:
            # ---------- 1. 注册 + 登录 ----------
            t0 = time.time()
            username = f"smoke{ts}"
            password = "Smoke1234"
            email = f"smoke{ts}@example.com"

            resp = client.post(f"{base}/api/v1/auth/register/email", json={
                "email": email, "password": password, "username": username,
            })
            log(f"注册：HTTP {resp.status_code} {resp.text[:120]}")
            if resp.status_code >= 400:
                fail(f"注册失败：{resp.text[:300]}")

            resp = client.post(f"{base}/api/v1/auth/login", json={
                "username": username, "password": password,
            })
            if resp.status_code != 200 or not resp.json().get("success"):
                fail(f"登录失败：HTTP {resp.status_code} {resp.text[:300]}")
            data = resp.json()["data"]
            token = data["token"]
            user_id = data["user"]["user_id"]
            headers = {"Authorization": f"Bearer {token}"}
            report["steps"]["auth"] = {"user_id": user_id, "seconds": round(time.time() - t0, 2)}
            log(f"登录成功 user_id={user_id} token={token[:12]}…")

            # ---------- 2. 配置用户默认模型 ----------
            t0 = time.time()
            resp = client.post(f"{base}/api/v1/llm/providers", headers=headers, json={
                "name": "smoke-real",
                "provider": "openai-compatible",
                "base_url": os.getenv("LLM_BASE_URL", ""),
                "model_name": os.getenv("LLM_MODEL", "gpt-4o-mini"),
                "api_key": api_key,
                "is_default": True,
            })
            log(f"模型配置：HTTP {resp.status_code} {resp.text[:160]}")
            provider_ok = resp.status_code == 200
            report["steps"]["provider"] = {
                "ok": provider_ok, "seconds": round(time.time() - t0, 2),
            }
            if not provider_ok:
                log("模型配置未建立，将回退到环境变量全局配置")

            # ---------- 3. 启动 LangGraph（跑到人工审核中断点） ----------
            t0 = time.time()
            resp = client.post(f"{base}/api/v1/workflow/graph/start", headers=headers, json={
                "requirement_text": requirement_text,
            })
            if resp.status_code >= 400:
                fail(f"启动工作流失败：HTTP {resp.status_code} {resp.text[:400]}")
            state = resp.json()
            start_seconds = round(time.time() - t0, 2)
            review = state.get("interrupt") or {}
            log(f"启动完成 status={state.get('status')} stage={state.get('stage')} "
                f"nodes={review.get('total_nodes', 0)} 用时 {start_seconds}s")
            if state.get("status") == "failed":
                log(f"失败详情：{json.dumps(state.get('errors'), ensure_ascii=False)[:600]}")
            report["steps"]["start"] = {
                "status": state.get("status"), "stage": state.get("stage"),
                "seconds": start_seconds, "errors": state.get("errors"),
            }
            if state.get("status") == "failed":
                fail(f"工作流在解析/脑图阶段失败：{state.get('errors')}")

            task_id = state["task_id"]
            interrupt = state.get("interrupt") or {}
            root = interrupt.get("root_node") or {}
            tree = collect_labels(root) if root else []
            report["steps"]["mindmap"] = {
                "total_nodes": interrupt.get("total_nodes", 0),
                "tree": tree,
            }
            if tree:
                log("脑图结构：")
                for line in tree[:40]:
                    print("   " + line, flush=True)

            if any("未分类功能" in line for line in tree):
                fail("脑图走了降级路径（LLM 调用失败，退化为『未分类功能』），不是真实生成结果")

            # ---------- 4. 人工确认，恢复执行 ----------
            t0 = time.time()
            resp = client.post(f"{base}/api/v1/workflow/graph/{task_id}/confirm",
                               headers=headers, json={"decision": "confirm"})
            if resp.status_code >= 400:
                fail(f"确认失败：HTTP {resp.status_code} {resp.text[:400]}")
            final = resp.json()
            gen_seconds = round(time.time() - t0, 2)
            log(f"确认后 status={state.get('status')}→{final.get('status')} 用时 {gen_seconds}s")
            report["steps"]["generate"] = {
                "status": final.get("status"),
                "plan_summary": final.get("plan_summary"),
                "validation": final.get("validation"),
                "seconds": gen_seconds,
                "errors": final.get("errors"),
            }

            if final.get("status") != "completed":
                fail(f"工作流未完成：status={final.get('status')} errors={final.get('errors')}")

            # ---------- 5. 用例出库校验 ----------
            resp = client.get(f"{base}/api/v1/testcases/library",
                              headers=headers, params={"page": 1, "page_size": 100})
            if resp.status_code >= 400:
                fail(f"用例库查询失败：HTTP {resp.status_code} {resp.text[:300]}")
            library = resp.json()
            items = library.get("items") or []
            total = library.get("total", 0)
            log(f"用例库 total={total} 返回 {len(items)} 条")

            def complete(case: dict) -> bool:
                steps = case.get("steps") or []
                return bool(case.get("test_point_id")
                            and steps
                            and str(case.get("expected_result") or "").strip())

            complete_count = sum(1 for case in items if complete(case))
            report["steps"]["library"] = {
                "total": total,
                "complete": complete_count,
                # 全量导出：人工对照/复盘需要逐条比对，只留 3 条样例不够用
                "cases": [
                    {
                        "case_no": case.get("case_no"),
                        "title": case.get("title"),
                        "priority": case.get("priority"),
                        "preconditions": case.get("preconditions"),
                        "steps": case.get("steps"),
                        "expected_result": case.get("expected_result"),
                        "test_point_id": case.get("test_point_id"),
                        "test_method": case.get("test_method"),
                        "basis": case.get("basis"),
                    }
                    for case in items
                ],
                "sample": [
                    {
                        "case_no": case.get("case_no"),
                        "title": case.get("title"),
                        "priority": case.get("priority"),
                        "test_point_id": case.get("test_point_id"),
                        "steps": case.get("steps"),
                        "expected_result": case.get("expected_result"),
                        "mindmap_version_id": case.get("mindmap_version_id"),
                    }
                    for case in items[:3]
                ],
            }

            for case in items[:3]:
                log(f"样例 {case.get('case_no')} [{case.get('priority')}] {case.get('title')} "
                    f"(test_point_id={str(case.get('test_point_id'))[:10]}…)")

            if total <= 0:
                fail("用例库为空，生成结果未落库")
            if complete_count != len(items):
                fail(f"有 {len(items) - complete_count} 条用例缺少追溯字段/步骤/预期结果")

            # 占位用例检测：测试点文本/描述缺失时，模型会返回「【阻塞】<id>：测试点描述为空」
            # 这类用例字段齐全、能通过上面的完整性校验，但业务上完全不可用，
            # 若不拦截会把「脑图字段读错」这类缺陷判成 PASS。
            placeholders = [
                case for case in items
                if "【阻塞】" in str(case.get("title") or "")
                or "测试点描述为空" in str(case.get("title") or "")
            ]
            if placeholders:
                fail(f"{len(placeholders)}/{len(items)} 条用例是占位用例（标题含【阻塞】/描述为空），"
                     f"说明送进生成器的测试点文本为空：{placeholders[0].get('title')}")

            plan = final.get("plan_summary") or {}
            validation = final.get("validation") or {}
            log(f"规划：测试点 {plan.get('total_test_points')} 预估 {plan.get('total_estimated_cases')} 条；"
                f"校验：有效 {validation.get('valid')}/{validation.get('total')} "
                f"覆盖率 {validation.get('coverage_ratio')}")

            # 需求一致性：结构完整不等于业务可用（历史缺陷：131 条全判有效，实际三成参数与原文不符）
            fidelity = validation.get("fidelity") or {}
            logic = validation.get("logic") or {}
            gate = validation.get("quality_gate") or {}
            report["steps"]["fidelity"] = {"fidelity": fidelity, "gate": gate, "logic": logic}
            if fidelity:
                log(f"一致性：锚点覆盖 {fidelity.get('anchor_ratio')} "
                    f"未锚定参数用例占比 {fidelity.get('ungrounded_ratio')} "
                    f"虚构实体用例 {len(fidelity.get('fabricated_entity_cases') or [])} 条 "
                    f"闸门 {'通过' if gate.get('passed') else '未通过'}")
                if fidelity.get("ungrounded_metrics"):
                    log(f"  原文未出现的参数样例：{fidelity['ungrounded_metrics'][:8]}")
                if fidelity.get("missing_anchors"):
                    log(f"  未被沿用的原文锚点：{fidelity['missing_anchors'][:8]}")

            if logic:
                log(f"逻辑一致性：{logic.get('conflict_count')} 条断言与需求极性相反 "
                    f"（{logic.get('by_kind')}，检查 {logic.get('checked_assertions')} 个断言）")
                for item in (logic.get("conflicts") or [])[:5]:
                    log(f"  {item['case']} [{item.get('kind')}] 断言「{item['assertion'][:36]}」"
                        f" ↔ 需求「{item['clause'][:36]}」")

                # LLM 复核轮：兜住规则四通道漏掉的近义改写反转。它只做「概率性兜底」，
                # 不参与闸门判定（避免误报误杀），只统计并与规则结果并列输出供人工核对。
                critic = logic.get("critic") or {}
                if critic.get("enabled"):
                    findings = critic.get("findings") or []
                    log(f"LLM 复核轮：检查 {critic.get('checked')} 条用例，"
                        f"判反转 {critic.get('reversal_count')} 条")
                    # 检查数为 0 时必须暴露失败原因，否则会被误读成「没有反转」
                    for err in (critic.get("errors") or []):
                        log(f"  [复核失败] {err}")
                    for item in findings[:10]:
                        log(f"  {item['case']} [llm_critic/{item.get('confidence')}] "
                            f"{item.get('reason') or '（无理由）'}")
                    # 与规则通道的互补性：critic 报的用例里有多少规则没抓到
                    rule_cases = {c.get("case") for c in (logic.get("conflicts") or [])}
                    novel = [f for f in findings if f.get("case") not in rule_cases]
                    log(f"  其中规则四通道未命中的 {len(novel)} 条（复核轮增量召回）")
                    report["steps"]["fidelity"]["logic_critic"] = {
                        "checked": critic.get("checked"),
                        "reversal_count": critic.get("reversal_count"),
                        "novel_vs_rules": len(novel),
                        "errors": critic.get("errors") or [],
                        "findings": findings,
                    }

            if gate and not gate.get("passed"):
                report["verdict"] = "fidelity_failed"
                fail(f"需求一致性闸门未通过（用例已生成，但参数/实体/逻辑与原文不符）：{gate.get('failures')}", 3)

            report["verdict"] = "passed"
            exit_code = 0

    finally:
        server.terminate()
        try:
            server.wait(timeout=15)
        except subprocess.TimeoutExpired:
            server.kill()
        report["finished_at"] = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\n报告：{report_path}")
        print(f"服务日志：{server_log}")
        if not args.keep_db:
            for path in (db_path, ckpt_path):
                for suffix in ("", "-wal", "-shm"):
                    candidate = Path(str(path) + suffix)
                    if candidate.exists():
                        try:
                            candidate.unlink()
                        except OSError:
                            pass
        else:
            print(f"临时库：{db_path}")

    print(f"\n[{'PASS' if exit_code == 0 else 'FAIL'}] 冒烟结束，退出码 {exit_code}")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())

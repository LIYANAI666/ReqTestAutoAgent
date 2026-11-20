"""
前端 UI 冒烟走查（Playwright）

用途：登录 → 逐页截图 → 断言「页面标题正确 / 无横向溢出 / 无控制台错误」。
结果同时输出 JSON 报告，失败时退出码为 1，可直接接入 CI。

前置：
- 后端 8000、前端 5173 已启动（推荐用同目录 run_ui_smoke.ps1 一键启动）
- .venv310 已安装 playwright==1.40.0 及对应 Chromium

用法：
    .venv310\\Scripts\\python.exe tools/e2e/ui_smoke.py
    ... --base-url http://127.0.0.1:5173 --api-base http://127.0.0.1:8000 --out screenshots
    ... --headed                # 本地调试时显示浏览器

账号：默认读取环境变量 E2E_USERNAME / E2E_PASSWORD，未设置时使用开发测试账号。
"""
import argparse
import json
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

import requests
from playwright.sync_api import sync_playwright

# 页面清单：路径、期望标题（i18n 中文标题 + 站点名后缀）
PAGES = [
    ("/dashboard", "首页"),
    ("/projects", "我的项目"),
    ("/projects/new", "新建项目"),
    ("/analysis", "AI 需求分析"),
    ("/mindmap", "思维导图"),
    ("/testcases", "测试用例"),
    ("/models", "AI 模型管理"),
    ("/settings", "系统设置"),
    ("/guide", "使用指南"),
]

SITE_NAME = "ReqTestAutoAgent"
VIEWPORT = {"width": 1440, "height": 900}


def api_login(api_base: str, username: str, password: str) -> dict:
    response = requests.post(
        f"{api_base}/api/v1/auth/login",
        json={"username": username, "password": password},
        timeout=20,
    )
    response.raise_for_status()
    body = response.json()
    data = body.get("data") or body
    token = data.get("token") or data.get("access_token")
    user = data.get("user") or data.get("user_info")
    if not token or not user:
        raise RuntimeError(f"登录响应缺少 token/user: {body}")
    return {"token": token, "user": user}


def inject_session(page, base_url: str, session: dict) -> None:
    page.goto(f"{base_url}/login", wait_until="domcontentloaded")
    page.evaluate(
        """({ token, user }) => {
            localStorage.setItem('token', token)
            localStorage.setItem('user', JSON.stringify(user))
        }""",
        {"token": session["token"], "user": session["user"]},
    )


def wait_ready(page, expected_title: str, timeout_ms: int = 15000) -> None:
    try:
        page.wait_for_function(
            "expected => document.title === expected",
            arg=expected_title,
            timeout=timeout_ms,
        )
    except Exception:
        # dev server 首次加载新依赖时会触发一次自动 reload，重载后重试一次
        page.reload(wait_until="domcontentloaded")
        page.wait_for_function(
            "expected => document.title === expected",
            arg=expected_title,
            timeout=timeout_ms,
        )


def settle(page) -> None:
    """等待异步接口渲染完成（最多 5s，超时不视为失败）"""
    try:
        page.wait_for_load_state("networkidle", timeout=5000)
    except Exception:
        pass
    page.wait_for_timeout(400)


def collect_overflow(page) -> dict:
    return page.evaluate(
        """() => ({
            scrollWidth: document.documentElement.scrollWidth,
            clientWidth: document.documentElement.clientWidth,
            bodyScrollWidth: document.body.scrollWidth
        })"""
    )


def slugify(path: str) -> str:
    if path == "/dashboard":
        return "dashboard"
    return re.sub(r"[^a-z0-9]+", "-", path.strip("/")).strip("-")


def capture(context, base_url: str, path: str, title: str, out_dir: Path, name: str) -> dict:
    page = context.new_page()
    errors: list[str] = []
    page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
    page.on("pageerror", lambda exc: errors.append(f"pageerror: {exc}"))

    expected_title = f"{title} · {SITE_NAME}"
    result = {"path": path, "name": name, "expectedTitle": expected_title}

    page.goto(f"{base_url}{path}", wait_until="domcontentloaded")
    wait_ready(page, expected_title)
    settle(page)

    overflow = collect_overflow(page)
    result["title"] = page.title()
    result["overflowX"] = overflow["scrollWidth"] > overflow["clientWidth"] + 1
    result["width"] = overflow
    result["consoleErrors"] = errors

    screenshot = out_dir / f"{name}.png"
    page.screenshot(path=str(screenshot), full_page=False)
    result["screenshot"] = str(screenshot)

    page.close()
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="前端 UI 冒烟走查")
    parser.add_argument("--base-url", default=os.getenv("E2E_BASE_URL", "http://127.0.0.1:5173"))
    parser.add_argument("--api-base", default=os.getenv("E2E_API_BASE", "http://127.0.0.1:8000"))
    parser.add_argument("--out", default="screenshots")
    parser.add_argument("--report", default="logs/ui_smoke_report.json")
    parser.add_argument("--headed", action="store_true")
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    out_dir = (root / args.out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    report_path = (root / args.report).resolve()
    report_path.parent.mkdir(parents=True, exist_ok=True)

    username = os.getenv("E2E_USERNAME", "uiverify")
    password = os.getenv("E2E_PASSWORD", "Verify1234")

    started = time.time()
    session = api_login(args.api_base, username, password)
    print(f"[ui-smoke] 登录成功，用户 {session['user'].get('username')}")

    results: list[dict] = []
    failures: list[str] = []

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=not args.headed)

        desktop = browser.new_context(viewport=VIEWPORT, locale="zh-CN")
        bootstrap = desktop.new_page()
        inject_session(bootstrap, args.base_url, session)
        bootstrap.close()

        for path, title in PAGES:
            name = slugify(path)
            item = capture(desktop, args.base_url, path, title, out_dir, name)
            results.append(item)
            if item["overflowX"]:
                failures.append(f"{path} 存在横向溢出 {item['width']}")
            if item["consoleErrors"]:
                failures.append(f"{path} 控制台错误: {item['consoleErrors'][:3]}")
            print(f"[ui-smoke] {path:14s} overflow={item['overflowX']} errors={len(item['consoleErrors'])}")

        # 大屏：仅首页，验证栅格不塌陷
        wide = browser.new_context(viewport={"width": 1920, "height": 1080}, locale="zh-CN")
        bootstrap = wide.new_page()
        inject_session(bootstrap, args.base_url, session)
        bootstrap.close()
        wide_item = capture(wide, args.base_url, "/dashboard", "首页", out_dir, "dashboard-1920")
        results.append(wide_item)
        if wide_item["overflowX"]:
            failures.append("/dashboard(1920) 存在横向溢出")
        wide.close()

        # 移动端：仅首页，验证单列与抽屉入口
        mobile = browser.new_context(viewport={"width": 390, "height": 844}, locale="zh-CN")
        bootstrap = mobile.new_page()
        inject_session(bootstrap, args.base_url, session)
        bootstrap.close()
        mobile_item = capture(mobile, args.base_url, "/dashboard", "首页", out_dir, "dashboard-mobile-390")
        results.append(mobile_item)
        if mobile_item["overflowX"]:
            failures.append("/dashboard(390) 存在横向溢出")
        mobile.close()

        desktop.close()
        browser.close()

    report = {
        "ok": not failures,
        "baseUrl": args.base_url,
        "apiBase": args.api_base,
        "generatedAt": datetime.now().isoformat(timespec="seconds"),
        "durationSeconds": round(time.time() - started, 1),
        "pages": results,
        "failures": failures,
    }
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"[ui-smoke] 报告: {report_path}")
    if failures:
        print("[ui-smoke] 失败项:")
        for failure in failures:
            print(f"  - {failure}")
        return 1
    print(f"[ui-smoke] 全部通过（{len(results)} 个页面）")
    return 0


if __name__ == "__main__":
    sys.exit(main())

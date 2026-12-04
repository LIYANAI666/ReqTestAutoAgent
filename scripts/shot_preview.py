"""一条命令完成「起预览 → 截图 → 杀进程」，避免长驻 vite 进程泄漏。

背景：2026-12-04 一次 `vite preview` 后台任务挂了一个半小时没退出，从外部看就是
任务停滞。这里把服务器生命周期收进同一个进程的 try/finally，异常也会被杀掉。

用法：
    python scripts/shot_preview.py                       # 截 /login
    python scripts/shot_preview.py /login /dashboard     # 截多个路由
    python scripts/shot_preview.py --out temp/e2e_shots
"""
from __future__ import annotations

import argparse
import pathlib
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
FRONTEND = ROOT / "frontend"
DEFAULT_CHROME = (
    r"C:\Users\Lenovo\AppData\Local\ms-playwright\chromium-1255\chrome-win64\chrome.exe"
)


def free_port(preferred: int = 4173) -> int:
    for port in range(preferred, preferred + 20):
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", port)) != 0:
                return port
    raise RuntimeError("找不到空闲端口")


def wait_ready(url: str, timeout: float = 40.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2) as resp:
                if resp.status < 500:
                    return
        except (urllib.error.URLError, ConnectionError):
            time.sleep(0.5)
    raise RuntimeError(f"预览服务 {timeout:.0f}s 内未就绪：{url}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("routes", nargs="*", default=["/login"])
    ap.add_argument("--out", default="temp/e2e_shots")
    ap.add_argument("--width", type=int, default=1440)
    ap.add_argument("--height", type=int, default=900)
    args = ap.parse_args()

    if not (FRONTEND / "dist" / "index.html").exists():
        sys.exit("frontend/dist 不存在，请先 npm run build")

    port = free_port()
    base = f"http://127.0.0.1:{port}"
    out_dir = (ROOT / args.out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    npx = "npx.cmd" if sys.platform == "win32" else "npx"
    proc = subprocess.Popen(
        [npx, "vite", "preview", "--port", str(port), "--strictPort",
         "--host", "127.0.0.1"],
        cwd=str(FRONTEND),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        wait_ready(f"{base}/login")
        print(f"[preview] {base} (pid={proc.pid})")

        from playwright.sync_api import sync_playwright

        chrome = pathlib.Path(DEFAULT_CHROME)
        with sync_playwright() as p:
            browser = p.chromium.launch(
                executable_path=str(chrome) if chrome.exists() else None
            )
            ctx = browser.new_context(
                viewport={"width": args.width, "height": args.height},
                reduced_motion="reduce",
            )
            page = ctx.new_page()
            for route in args.routes:
                # Git Bash(MSYS) 会把以 / 开头的参数转成 Windows 路径，
                # 所以这里要求传 login / dashboard 这种不带前导斜杠的写法。
                if ":" in route or "\\" in route:
                    sys.exit(
                        f"路由参数被 MSYS 转换成了路径：{route!r}；"
                        "请去掉前导斜杠，例如 `login` 而不是 `/login`"
                    )
                url = f"{base}/{route.strip('/')}"
                page.goto(url, wait_until="networkidle", timeout=45000)
                page.wait_for_timeout(1200)
                name = route.strip("/").replace("/", "_") or "index"
                path = out_dir / f"{name}.png"
                page.screenshot(path=str(path), animations="disabled")
                print(f"[shot] {url} -> {path}")
            browser.close()
    finally:
        # npx 会再拉起 node 子进程，Windows 上必须杀整棵树，否则端口不释放
        if sys.platform == "win32":
            subprocess.run(
                ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        else:
            proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
        print("[preview] 已停止")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

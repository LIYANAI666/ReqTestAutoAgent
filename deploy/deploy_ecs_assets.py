"""ECS 部署脚本（前端静态资源 + 后端源码，可选重建镜像）。

背景：线上 8080 由宿主 nginx 托管 `/opt/reqtestagent/frontend/dist`，后端跑在
docker 容器 `reqtestagent-api` 里，且**代码是烤进镜像的**（只有 data/logs 是
bind mount），所以「改代码」必须重建镜像才能生效。

用法：
    python deploy/deploy_ecs_assets.py                # 前端 + 源码同步（不重建镜像）
    python deploy/deploy_ecs_assets.py --rebuild      # 上面两步 + 重建镜像并重建容器
    python deploy/deploy_ecs_assets.py --frontend-only
    python deploy/deploy_ecs_assets.py --hot-sync     # 前端 + 源码同步 + 热更新进容器并重启

前置：
    - 项目根 `.ecs_pass`（口令，已在 .gitignore 中），或环境变量 ECS_PASSWORD
    - 前端已构建：`cd frontend && npm run build`

注意（踩过的坑）：
    1. 不要用 `docker cp` 热更新代码：`/app/data` 是 bind mount，cp 会穿透写宿主，
       还会把属主改成 root，导致 SQLite 报 readonly，必须 chown 1000:1000 + 重启。
       —— `--hot-sync` 因此只 cp 非挂载目录（api/services/orchestrator/config/utils/core），
       data 下的文件走宿主同步（bind mount 天然可见）。
    2. 新代码可能引入新依赖（如 langgraph-checkpoint-sqlite），只有重建镜像能补。
       本次改动若只加业务代码、不加依赖，可用 `--hot-sync` 省掉 25 分钟构建。
    3. 镜像构建在 2C1.6G 机器上约 25 分钟，脚本用 nohup 后台跑，需自行 tail 日志。
"""
import argparse
import os
import pathlib
import sys
import tarfile
import time

import paramiko

ROOT = pathlib.Path(__file__).resolve().parent.parent
HOST = os.environ.get("ECS_HOST", "223.4.179.237")
USER = os.environ.get("ECS_USER", "root")
REMOTE = os.environ.get("ECS_PROJECT_DIR", "/opt/reqtestagent")
TS = time.strftime("%Y%m%d_%H%M%S")

SRC_ITEMS = [
    "api", "agents", "config", "core", "data", "integrations", "migrations",
    "orchestrator", "scripts", "services", "utils",
    "requirements.txt", "requirements_fixed.txt", "alembic.ini", "Dockerfile",
    "docker-compose.ecs.yml",
]


def read_password() -> str:
    env = os.environ.get("ECS_PASSWORD")
    if env:
        return env
    f = ROOT / ".ecs_pass"
    if not f.exists():
        sys.exit("缺少口令：设置环境变量 ECS_PASSWORD 或写入项目根 .ecs_pass")
    return f.read_text(encoding="utf-8").strip()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--frontend-only", action="store_true")
    ap.add_argument("--rebuild", action="store_true", help="重建镜像并重启容器（约 25 分钟）")
    ap.add_argument(
        "--hot-sync",
        action="store_true",
        help="把源码热更新进运行中的容器并重启（仅限未新增依赖的改动）",
    )
    args = ap.parse_args()

    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh.connect(HOST, 22, USER, read_password(), timeout=25)
    sftp = ssh.open_sftp()

    def run(cmd, desc="", timeout=180, quiet=False):
        print(f"\n>>> {desc or cmd}")
        _, out, err = ssh.exec_command(cmd, timeout=timeout)
        o = out.read().decode(errors="replace").strip()
        e = err.read().decode(errors="replace").strip()
        if o and not quiet:
            print(o[:1200])
        if e:
            print("[stderr]", e[:400])
        return o

    # ---------- 备份 ----------
    run(f"mkdir -p {REMOTE}/backup", "创建备份目录")
    run(
        f"tar czf {REMOTE}/backup/dist_{TS}.tgz -C {REMOTE}/frontend dist && "
        f"cp {REMOTE}/data/reqtestagent.db {REMOTE}/backup/reqtestagent_{TS}.db 2>/dev/null; "
        f"ls -lh {REMOTE}/backup/dist_{TS}.tgz",
        "备份线上 dist 与数据库",
    )
    if not args.frontend_only:
        run(
            f"tar czf {REMOTE}/backup/src_{TS}.tgz -C {REMOTE} api services config utils core "
            f"orchestrator data/*.py data/entities data/repositories 2>/dev/null; "
            f"ls -lh {REMOTE}/backup/src_{TS}.tgz",
            "备份线上后端源码",
        )

    # ---------- 前端 ----------
    dist = ROOT / "frontend" / "dist"
    if not (dist / "index.html").exists():
        sys.exit("本地 frontend/dist 不存在，请先执行 npm run build")

    tgz = ROOT / "temp" / "dist_upload.tgz"
    tgz.parent.mkdir(exist_ok=True)
    with tarfile.open(tgz, "w:gz") as tf:
        tf.add(dist, arcname="dist")
    sftp.put(str(tgz), "/tmp/dist_upload.tgz")
    run("rm -rf /tmp/dist && tar xzf /tmp/dist_upload.tgz -C /tmp", "解包到 /tmp/dist")
    run(
        f"rm -rf {REMOTE}/frontend/dist_old && mv {REMOTE}/frontend/dist {REMOTE}/frontend/dist_old "
        f"&& mv /tmp/dist {REMOTE}/frontend/dist && ls -l {REMOTE}/frontend/dist/index.html",
        "原子切换 dist",
    )

    # ---------- 后端源码 ----------
    if not args.frontend_only:
        src = ROOT / "temp" / "backend_src.tgz"
        items = [str(ROOT / i) for i in SRC_ITEMS if (ROOT / i).exists()]
        with tarfile.open(src, "w:gz") as tf:
            for i in SRC_ITEMS:
                p = ROOT / i
                if not p.exists():
                    continue
                if p.is_dir():
                    tf.add(p, arcname=i, filter=lambda ti: None if (
                        "__pycache__" in ti.name or ti.name.endswith((".pyc", ".db", ".log"))
                    ) else ti)
                else:
                    tf.add(p, arcname=i)
        print(f"源码包 {src.stat().st_size/1024:.0f} KB / {len(items)} 项")
        sftp.put(str(src), "/tmp/backend_src.tgz")
        run(f"tar xzf /tmp/backend_src.tgz -C {REMOTE}", "解包后端源码")
        # data 是 bind mount，解包后统一属主，避免 SQLite readonly
        run("chown -R 1000:1000 " + f"{REMOTE}/data", "修正 data 属主为 appuser")

    # ---------- 热更新进容器 ----------
    if args.hot_sync:
        # 只 cp 非 bind mount 的目录；data/ 已随宿主同步，再 cp 会改属主导致 SQLite readonly
        for folder in ("api", "services", "orchestrator", "config", "utils", "core", "agents"):
            if (ROOT / folder).exists():
                run(
                    f"docker cp {REMOTE}/{folder}/. reqtestagent-api:/app/{folder}/",
                    f"热更新 {folder}/ 到容器",
                    timeout=300,
                )
        run("docker restart reqtestagent-api", "重启容器加载新代码", timeout=180)
        time.sleep(15)
        run(
            "docker exec reqtestagent-api python -c "
            '"import data.entities; from data.database import get_database; '
            'get_database().create_all()"',
            "幂等补建缺失数据表（只建缺的，不动已有数据）",
            timeout=180,
        )
        run(
            'docker ps --filter name=reqtestagent-api --format "{{.Status}}"; '
            "curl -s -m 10 -o /dev/null -w \"health=%{http_code}\\n\" http://127.0.0.1:8000/health",
            "容器状态与健康检查",
        )

    # ---------- nginx ----------
    run("nginx -t 2>&1 | tail -1 && nginx -s reload && echo RELOADED", "重载 nginx")

    # ---------- 重建镜像 ----------
    if args.rebuild:
        run(
            f"cd {REMOTE} && (nohup docker compose -f docker-compose.ecs.yml build api "
            f"> /tmp/build.log 2>&1 & echo BUILD_STARTED)",
            "后台重建镜像（日志 /tmp/build.log）",
        )
        print("\n构建需 20~30 分钟，完成后执行：")
        print(f"  cd {REMOTE} && docker compose -f docker-compose.ecs.yml up -d api")
        print(f"  chown -R 1000:1000 {REMOTE}/data && docker restart reqtestagent-api")

    sftp.close()
    ssh.close()
    print(f"\n完成（备份时间戳 {TS}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

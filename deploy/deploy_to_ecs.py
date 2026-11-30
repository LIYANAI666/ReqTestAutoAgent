"""ECS 部署修复 v2 - 检查进程并重启"""
import paramiko
import time
import os

HOST = os.environ.get("ECS_HOST", "223.4.179.237")
USER = os.environ.get("ECS_USER", "root")
PASSWORD = os.environ.get("ECS_PASSWORD", "")
ADMIN_USER = os.environ.get("DEPLOY_ADMIN_USER", "")
ADMIN_PASSWORD = os.environ.get("DEPLOY_ADMIN_PASSWORD", "")
if not PASSWORD:
    raise SystemExit("请先设置环境变量 ECS_PASSWORD（ECS 登录口令）")
if not ADMIN_USER or not ADMIN_PASSWORD:
    raise SystemExit("请先设置环境变量 DEPLOY_ADMIN_USER / DEPLOY_ADMIN_PASSWORD")

def run_cmd(ssh, cmd, desc=""):
    label = f" [{desc}]" if desc else ""
    print(f"\n>>>{label} {cmd}")
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=30)
    out = stdout.read().decode().strip()
    err = stderr.read().decode().strip()
    if out:
        print(out)
    if err:
        print(f"  [stderr] {err}")
    return out, err

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())

try:
    print("=" * 50)
    print("  ECS 部署修复 v2")
    print("=" * 50)

    ssh.connect(HOST, 22, USER, PASSWORD)
    print("连接成功")

    # 0. 检查目录结构
    print("\n[0] 检查目录结构...")
    run_cmd(ssh, "ls -la /opt/ | grep -i reqtest", "查找项目目录")
    run_cmd(ssh, "ls -la /opt/reqtestagent/api/routes/testcases.py 2>&1 || echo 'NOT FOUND'", "检查旧文件")
    run_cmd(ssh, "ls -la /opt/ReqTestAutoAgent/api/routes/testcases.py 2>&1 || echo 'NOT FOUND'", "检查新文件")

    # 确定正确的项目目录
    out, _ = run_cmd(ssh, "test -d /opt/reqtestagent && echo 'EXISTS' || echo 'NOT_FOUND'", "")
    if "EXISTS" in out:
        PROJECT_DIR = "/opt/reqtestagent"
    else:
        PROJECT_DIR = "/opt/ReqTestAutoAgent"
    print(f"\n  使用项目目录: {PROJECT_DIR}")

    # 如果上传到了错误目录，复制过去
    if PROJECT_DIR == "/opt/reqtestagent":
        print("\n[0.5] 复制修复文件到正确目录...")
        run_cmd(ssh, "cp /opt/ReqTestAutoAgent/api/routes/testcases.py /opt/reqtestagent/api/routes/testcases.py")
        run_cmd(ssh, "cp /opt/ReqTestAutoAgent/data/repositories/testcase_repository.py /opt/reqtestagent/data/repositories/testcase_repository.py")

    # 1. 检查当前 uvicorn 进程
    print("\n[1] 检查后端进程...")
    run_cmd(ssh, "ps aux | grep -E 'uvicorn|python.*main' | grep -v grep")

    # 2. 杀掉旧进程
    print("\n[2] 停止旧进程...")
    run_cmd(ssh, "pkill -f 'uvicorn.*main' || true")
    time.sleep(2)

    # 3. 重新启动
    print("\n[3] 启动后端服务...")
    run_cmd(ssh,
        f"cd {PROJECT_DIR} && "
        "nohup python3 -m uvicorn api.main:app --host 127.0.0.1 --port 8000 "
        "> /tmp/uvicorn.log 2>&1 &",
        "启动 uvicorn")

    # 4. 等待就绪
    print("\n[4] 等待服务就绪...")
    for i in range(1, 21):
        time.sleep(1)
        out, _ = run_cmd(ssh,
            "curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8000/health",
            "")
        if "200" in out:
            print(f"  服务就绪 (耗时 {i} 秒)")
            break
        if i == 20:
            print("  [WARN] 超时")

    # 5. 测试批量导入 (简化版)
    print("\n[5] 测试批量导入接口...")
    # Step 1: 登录
    out, _ = run_cmd(ssh,
        """curl -s -X POST http://127.0.0.1:8000/api/v1/auth/login """
        """-H 'Content-Type: application/json' """
        f"""-d '{{"username":"{ADMIN_USER}","password":"{ADMIN_PASSWORD}"}}'""",
        "登录获取token")

    # 提取 token
    import json
    try:
        data = json.loads(out)
        token = data.get("data", {}).get("token", "")
        if token:
            print(f"  登录成功, token: {token[:30]}...")
        else:
            print(f"  登录返回: {out}")
    except:
        print(f"  登录解析失败: {out}")
        token = ""

    if token:
        # Step 2: 批量导入
        import subprocess
        # 用 SSH 直接执行简单的 curl
        cmd = (
            f"curl -s -X POST http://127.0.0.1:8000/api/v1/testcases/library/batch "
            f"-H 'Content-Type: application/json' "
            f"-H 'Authorization: Bearer {token}' "
            f"-d '{{\"cases\":[{{\"title\":\"部署验证测试\",\"test_type\":\"功能测试\",\"priority\":\"P2\",\"test_steps\":\"步骤1\",\"expected_result\":\"成功\"}}]}}'"
        )
        out, _ = run_cmd(ssh, cmd, "批量导入测试")

        if '"success":true' in out and '"created_count":1' in out:
            print("\n  [PASS] 批量导入接口正常! 修复成功!")
        else:
            print(f"\n  [FAIL] 返回: {out}")

    # 6. 检查进程是否存活
    print("\n[6] 确认进程状态...")
    run_cmd(ssh, "ps aux | grep -E 'uvicorn.*main' | grep -v grep")

except Exception as e:
    print(f"\n[ERROR] {e}")
    import traceback
    traceback.print_exc()
finally:
    ssh.close()

print(f"\n{'=' * 50}")
print(f"  完成! 访问 http://223.4.179.237")
print(f"{'=' * 50}")
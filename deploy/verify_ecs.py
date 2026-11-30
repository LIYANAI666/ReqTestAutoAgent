"""快速验证 ECS 部署状态"""
import os

import paramiko, time, json

HOST = os.environ.get("ECS_HOST", "223.4.179.237")
USER = os.environ.get("ECS_USER", "root")
PASSWORD = os.environ.get("ECS_PASSWORD", "")
ADMIN_USER = os.environ.get("DEPLOY_ADMIN_USER", "")
ADMIN_PASSWORD = os.environ.get("DEPLOY_ADMIN_PASSWORD", "")
if not PASSWORD:
    raise SystemExit("请先设置环境变量 ECS_PASSWORD（ECS 登录口令）")
if not ADMIN_USER or not ADMIN_PASSWORD:
    raise SystemExit("请先设置环境变量 DEPLOY_ADMIN_USER / DEPLOY_ADMIN_PASSWORD")

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())

def run(ssh, cmd, timeout=10):
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=timeout)
    out = stdout.read().decode().strip()
    err = stderr.read().decode().strip()
    return out, err

ssh.connect(HOST, 22, USER, PASSWORD)
print("=" * 50)

# 1. 检查进程
print("[1] 进程状态:")
out, _ = run(ssh, "ps aux | grep -E 'uvicorn.*main' | grep -v grep")
print(f"  {out if out else '进程未运行，正在启动...'}")

if not out:
    # 启动
    ssh.exec_command("cd /opt/reqtestagent && nohup python3 -m uvicorn api.main:app --host 127.0.0.1 --port 8000 > /tmp/uvicorn.log 2>&1 &")
    time.sleep(3)

# 2. 健康检查
print("\n[2] 健康检查:")
for i in range(1, 11):
    time.sleep(1)
    out, _ = run(ssh, "curl -s http://127.0.0.1:8000/health")
    if out and "healthy" in out:
        print(f"  [OK] 服务就绪 ({i}秒)")
        print(f"  {out}")
        break
else:
    out, _ = run(ssh, "cat /tmp/uvicorn.log | tail -10")
    print(f"  [FAIL] 启动失败，日志:\n{out}")
    ssh.close()
    exit(1)

# 2.5 初始化用户（如果登录失败）
print("\n[2.5] 检查用户是否存在:")
out, _ = run(ssh, f"""curl -s -X POST http://127.0.0.1:8000/api/v1/auth/login -H 'Content-Type: application/json' -d '{{"username":"{ADMIN_USER}","password":"{ADMIN_PASSWORD}"}}'""")
print(f"  登录返回: {out[:200]}")
data = json.loads(out)
if not data.get("success"):
    print("  用户不存在，正在初始化...")
    # 上传并运行 init_users_prod.py
    sftp = ssh.open_sftp()
    sftp.put("scripts/init_users_prod.py", "/opt/reqtestagent/scripts/init_users_prod.py")
    sftp.close()
    run(ssh, "cd /opt/reqtestagent && python3 scripts/init_users_prod.py", timeout=30)
    time.sleep(1)
    out, _ = run(ssh, f"""curl -s -X POST http://127.0.0.1:8000/api/v1/auth/login -H 'Content-Type: application/json' -d '{{"username":"{ADMIN_USER}","password":"{ADMIN_PASSWORD}"}}'""")
    data = json.loads(out)

if not data.get("success"):
    print(f"  [FAIL] 登录失败: {out}")
    ssh.close()
    exit(1)

token = data["data"]["token"]
print(f"  [OK] token: {token[:40]}...")

# 3. 批量导入测试
print("\n[3] 批量导入测试:")
cmd = f"""curl -s -X POST http://127.0.0.1:8000/api/v1/testcases/library/batch -H 'Content-Type: application/json' -H 'Authorization: Bearer {token}' -d '{{"cases":[{{"title":"部署验证-批量导入修复","test_type":"功能测试","priority":"P2","test_steps":"步骤1","expected_result":"成功"}}]}}'"""
out, _ = run(ssh, cmd)
result = json.loads(out)
if result.get("success") and result.get("created_count", 0) > 0:
    print(f"  [PASS] 批量导入成功! created_count={result['created_count']}")
else:
    print(f"  [FAIL] {out}")

# 4. Nginx 检查
print("\n[4] 外网访问检查:")
out, _ = run(ssh, "curl -s -o /dev/null -w '%{http_code}' http://localhost/")
print(f"  Nginx: HTTP {out}")

ssh.close()
print("\n" + "=" * 50)
print("  修复完成! 浏览器访问 http://223.4.179.237 测试")
print("=" * 50)
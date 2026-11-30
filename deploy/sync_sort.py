"""快速同步 + 验证排序"""
import os

import paramiko, time, json

HOST = os.environ.get("ECS_HOST", "223.4.179.237")
USER = os.environ.get("ECS_USER", "root")
PWD = os.environ.get("ECS_PASSWORD", "")
ADMIN_USER = os.environ.get("DEPLOY_ADMIN_USER", "")
ADMIN_PASSWORD = os.environ.get("DEPLOY_ADMIN_PASSWORD", "")
if not PWD:
    raise SystemExit("请先设置环境变量 ECS_PASSWORD（ECS 登录口令）")
if not ADMIN_USER or not ADMIN_PASSWORD:
    raise SystemExit("请先设置环境变量 DEPLOY_ADMIN_USER / DEPLOY_ADMIN_PASSWORD")
ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST, 22, USER, PWD)

def run(cmd, timeout=10):
    _, out, err = ssh.exec_command(cmd, timeout=timeout)
    return out.read().decode().strip(), err.read().decode().strip()

# 上传
sftp = ssh.open_sftp()
sftp.put("api/routes/testcases.py", "/opt/reqtestagent/api/routes/testcases.py")
sftp.close()
print("[OK] 文件已上传")

# 重启 - 不等待 nohup 输出
ssh.exec_command("pkill -f 'uvicorn.*main' || true")
time.sleep(2)
ssh.exec_command("cd /opt/reqtestagent && nohup python3 -m uvicorn api.main:app --host 127.0.0.1 --port 8000 > /tmp/uvicorn.log 2>&1 &")
time.sleep(4)

# 等待就绪
for i in range(1, 16):
    out, _ = run("curl -s http://127.0.0.1:8000/health")
    if "healthy" in out:
        print(f"[OK] 服务就绪 ({i}秒)")
        break
    time.sleep(1)
else:
    print("[FAIL] 启动超时")
    out, _ = run("tail -5 /tmp/uvicorn.log")
    print(out)
    ssh.close()
    exit(1)

# 登录
out, _ = run(f"""curl -s -X POST http://127.0.0.1:8000/api/v1/auth/login -H 'Content-Type: application/json' -d '{{"username":"{ADMIN_USER}","password":"{ADMIN_PASSWORD}"}}'""")
token = json.loads(out)["data"]["token"]
print(f"[OK] 登录成功")

# 验证排序
out, _ = run(
    f"curl -s 'http://127.0.0.1:8000/api/v1/testcases/library?page_size=10' "
    f"-H 'Authorization: Bearer {token}'"
)
data = json.loads(out)
ids = [item["test_id"] for item in data.get("items", [])]
is_sorted = ids == sorted(ids)
print(f"[{'PASS' if is_sorted else 'FAIL'}] 排序验证: {ids}")
print(f"  共 {data['total']} 条用例")

ssh.close()
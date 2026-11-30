# -*- coding: utf-8 -*-
import paramiko, sys, io, os
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

# 服务器连接信息从环境变量读取，禁止硬编码口令
host = os.environ.get("ECS_HOST", "223.4.179.237")
port = 22
user = os.environ.get("ECS_USER", "root")
pwd = os.environ.get("ECS_PASSWORD", "")
if not pwd:
    raise SystemExit("请先设置环境变量 ECS_PASSWORD（ECS 登录口令）")

client = paramiko.SSHClient()
client.set_missing_host_key_policy(paramiko.AutoAddPolicy())

try:
    client.connect(host, port, user, pwd, timeout=15)
    
    sftp = client.open_sftp()
    
    # remove old dist
    stdin, stdout, stderr = client.exec_command("rm -rf /opt/reqtestagent/frontend/dist")
    stdout.read()
    client.exec_command("mkdir -p /opt/reqtestagent/frontend/dist")
    
    # upload new dist
    local_dist = r"e:\ReqTestAutoAgent\frontend\dist"
    remote_dist = "/opt/reqtestagent/frontend/dist"
    
    count = 0
    for root, dirs, files in os.walk(local_dist):
        rel = os.path.relpath(root, local_dist)
        remote_dir = (remote_dist + '/' + rel).replace('\\', '/')
        if rel != '.':
            try:
                sftp.mkdir(remote_dir)
            except:
                pass
        for f in files:
            local_f = os.path.join(root, f)
            remote_f = (remote_dir + '/' + f).replace('\\', '/')
            sftp.put(local_f, remote_f)
            count += 1
    
    sftp.close()
    print(f"[OK] 已上传 {count} 个文件")
    
    # restart nginx
    stdin, stdout, stderr = client.exec_command("systemctl restart nginx; echo 'nginx restarted'")
    out = stdout.read().decode('utf-8')
    print(out)

finally:
    client.close()
    del pwd
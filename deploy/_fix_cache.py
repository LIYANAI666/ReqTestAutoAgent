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
    
    # Update nginx cache config
    cmds = [
        "sed -i 's|expires 30d;|expires 1h;|' /etc/nginx/nginx.conf",
        'sed -i \'s|add_header Cache-Control "public, immutable";|add_header Cache-Control "public, must-revalidate";|\' /etc/nginx/nginx.conf',
        "systemctl reload nginx",
        "echo 'nginx reloaded'"
    ]
    
    for cmd in cmds:
        stdin, stdout, stderr = client.exec_command(cmd)
        out = stdout.read().decode('utf-8')
        err = stderr.read().decode('utf-8')
        if out:
            print(out.strip())
        if err:
            print('ERR:', err.strip())
    
    # Verify the change
    stdin, stdout, stderr = client.exec_command("grep -n 'expires\\|immutable\\|must-revalidate' /etc/nginx/nginx.conf")
    out = stdout.read().decode('utf-8')
    print('=== Updated config ===')
    print(out)
    
finally:
    client.close()
    del pwd
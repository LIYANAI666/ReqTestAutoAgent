# -*- coding: utf-8 -*-
import paramiko, sys, io, hashlib, os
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
    
    # check md5 of testcase js on server
    stdin, stdout, stderr = client.exec_command('md5sum /opt/reqtestagent/frontend/dist/assets/testcase-*.js 2>/dev/null')
    out = stdout.read().decode('utf-8')
    print('=== Server testcase JS md5 ===')
    print(out)
    
    # check local md5
    import glob as g
    local_files = g.glob(r'e:\ReqTestAutoAgent\frontend\dist\assets\testcase-*.js')
    print('=== Local testcase JS md5 ===')
    for f in local_files:
        with open(f, 'rb') as fp:
            h = hashlib.md5(fp.read()).hexdigest()
        print(f'{h}  {f}')
    
    # check nginx config
    stdin, stdout, stderr = client.exec_command('cat /etc/nginx/conf.d/reqtestagent.conf 2>/dev/null || cat /etc/nginx/nginx.conf 2>/dev/null | head -50')
    out2 = stdout.read().decode('utf-8')
    print('=== Nginx config ===')
    print(out2[:2000] if out2 else 'not found')
    
finally:
    client.close()
    del pwd
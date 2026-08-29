# -*- coding: utf-8 -*-
import paramiko, sys, io, hashlib
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

host, port, user, pwd = "223.4.179.237", 22, "root", "Ly750720"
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
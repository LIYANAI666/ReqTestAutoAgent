# -*- coding: utf-8 -*-
import paramiko, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

host, port, user, pwd = "223.4.179.237", 22, "root", "Ly750720"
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
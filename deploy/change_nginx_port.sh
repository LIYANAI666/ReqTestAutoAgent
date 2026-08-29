#!/bin/bash
# 将 Nginx 端口从 80 改为 8080
# 用法: bash change_nginx_port.sh

set -e

echo "========================================"
echo "  Nginx 端口修改: 80 -> 8080"
echo "========================================"

# 1. 查找 Nginx 配置文件
CONFIG_FILE=""
for f in /etc/nginx/nginx.conf /etc/nginx/conf.d/default.conf /etc/nginx/sites-enabled/default; do
    if [ -f "$f" ]; then
        CONFIG_FILE="$f"
        break
    fi
done

if [ -z "$CONFIG_FILE" ]; then
    echo "[FAIL] 未找到 Nginx 配置文件"
    exit 1
fi

echo "[1/4] 配置文件: $CONFIG_FILE"

# 2. 备份
cp "$CONFIG_FILE" "${CONFIG_FILE}.bak.$(date +%Y%m%d_%H%M%S)"
echo "[2/4] 已备份"

# 3. 修改端口 (只改 listen 80 不带 ssl 的行)
sed -i 's/listen 80;/listen 8080;/g' "$CONFIG_FILE"
sed -i 's/listen \[::\]:80;/listen [::]:8080;/g' "$CONFIG_FILE"
echo "[3/4] 端口已改为 8080"

# 4. 测试配置并重启
if nginx -t; then
    systemctl restart nginx
    echo "[4/4] Nginx 已重启"
    echo ""
    echo "========================================"
    echo "  完成! 新地址: http://223.4.179.237:8080"
    echo "========================================"
else
    echo "[FAIL] Nginx 配置测试失败，已还原备份"
    cp "${CONFIG_FILE}.bak."* "$CONFIG_FILE" 2>/dev/null
    exit 1
fi
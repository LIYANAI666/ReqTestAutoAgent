#!/bin/bash
# ============================================================
# ECS 部署脚本 (直接文件替换模式)
# 用法: bash deploy/deploy_ecs.sh
# 前提: 已通过 scp 上传修复后的文件
# ============================================================

set -e

PROJECT_DIR="/opt/ReqTestAutoAgent"

# 管理员账号由环境变量注入，禁止在脚本中保存明文口令
: "${DEPLOY_ADMIN_USER:?请先设置环境变量 DEPLOY_ADMIN_USER}"
: "${DEPLOY_ADMIN_PASSWORD:?请先设置环境变量 DEPLOY_ADMIN_PASSWORD}"

echo "========================================"
echo "  ReqTestAutoAgent ECS 部署 (直接替换)"
echo "  时间: $(date '+%Y-%m-%d %H:%M:%S')"
echo "========================================"
echo ""

# 1. 验证上传的文件
echo "[1/4] 验证修复文件..."
for f in api/routes/testcases.py data/repositories/testcase_repository.py; do
    if [ -f "$PROJECT_DIR/$f" ]; then
        echo "  [OK] $f 存在"
    else
        echo "  [FAIL] $f 不存在, 请先执行: scp $f root@223.4.179.237:$PROJECT_DIR/$f"
        exit 1
    fi
done

# 2. 重启后端服务
echo "[2/4] 重启后端服务..."
systemctl restart reqtest-api
echo "  服务已重启"

# 3. 等待服务就绪
echo "[3/4] 等待服务就绪..."
for i in $(seq 1 20); do
    sleep 1
    if curl -sf http://127.0.0.1:8000/health > /dev/null 2>&1; then
        echo "  服务就绪 (耗时 ${i} 秒)"
        break
    fi
    if [ $i -eq 20 ]; then
        echo "  [WARN] 启动超时"
        journalctl -u reqtest-api -n 20 --no-pager
    fi
done

# 4. 测试批量导入接口
echo "[4/4] 测试批量导入接口..."
# 先登录获取 token
TOKEN=$(curl -s -X POST http://127.0.0.1:8000/api/v1/auth/login \
    -H "Content-Type: application/json" \
    -d "{\"username\":\"${DEPLOY_ADMIN_USER}\",\"password\":\"${DEPLOY_ADMIN_PASSWORD}\"}" | python3 -c "import sys,json; print(json.load(sys.stdin)['data']['token'])")

# 测试批量导入
RESULT=$(curl -s -X POST http://127.0.0.1:8000/api/v1/testcases/library/batch \
    -H "Content-Type: application/json" \
    -H "Authorization: Bearer $TOKEN" \
    -d '{"cases":[{"title":"部署验证测试","test_type":"功能测试","test_method":"等价类划分","priority":"P2","test_steps":"步骤1","expected_result":"成功"}]}')

echo "  $RESULT"

if echo "$RESULT" | grep -q '"success":true'; then
    echo "  [PASS] 批量导入接口正常!"
else
    echo "  [FAIL] 批量导入接口仍有问题, 请检查日志"
    journalctl -u reqtest-api -n 30 --no-pager
fi

echo ""
echo "========================================"
echo "  部署完成!"
echo "========================================"
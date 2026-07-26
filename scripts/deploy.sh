#!/bin/bash
# ============================================================
# ReqTestAutoAgent 一键部署脚本
# 用途: 在阿里云 ECS 上部署/更新项目
# 使用: bash scripts/deploy.sh [--build-frontend] [--no-pull]
# ============================================================
set -euo pipefail

# 配置
PROJECT_DIR="/opt/reqtestagent"
DOMAIN="${DOMAIN:-reqtest.pro}"
BUILD_FRONTEND=false
NO_PULL=false

# 解析参数
for arg in "$@"; do
    case $arg in
        --build-frontend) BUILD_FRONTEND=true ;;
        --no-pull) NO_PULL=true ;;
        *) echo "未知参数: $arg"; exit 1 ;;
    esac
done

echo "============================================"
echo " ReqTestAutoAgent 部署脚本"
echo " 时间: $(date '+%Y-%m-%d %H:%M:%S')"
echo "============================================"

# 切换到项目目录
cd "$PROJECT_DIR"

# 1. 拉取最新代码
if [ "$NO_PULL" = false ]; then
    echo "[1/6] 拉取最新代码..."
    git pull origin main
    echo "✓ 代码更新完成"
else
    echo "[1/6] 跳过代码拉取 (--no-pull)"
fi

# 2. 构建前端（可选）
if [ "$BUILD_FRONTEND" = true ]; then
    echo "[2/6] 构建前端..."
    if [ ! -d "frontend/node_modules" ]; then
        cd frontend
        npm ci --production
        cd ..
    fi
    cd frontend
    npm run build
    cd ..
    # 将构建产物复制到 nginx 静态文件目录
    mkdir -p frontend-dist
    cp -r frontend/dist/* frontend-dist/
    echo "✓ 前端构建完成"
else
    echo "[2/6] 跳过前端构建 (使用已有构建产物)"
fi

# 3. 检查环境变量
echo "[3/6] 检查环境变量..."
if [ ! -f ".env" ]; then
    echo "⚠ 警告: .env 文件不存在，请先创建！"
    echo "  参考 .env.example 创建 .env 文件"
    exit 1
fi
echo "✓ 环境变量文件存在"

# 4. 拉取 Docker 镜像
echo "[4/6] 拉取 Docker 镜像..."
docker-compose pull 2>/dev/null || echo "  (跳过，使用本地构建)"
echo "✓ 镜像准备完成"

# 5. 启动/重启服务
echo "[5/6] 启动服务..."
docker-compose up -d --remove-orphans
echo "✓ 服务启动完成"

# 6. 健康检查
echo "[6/6] 健康检查..."
sleep 5

# 检查容器状态
echo ""
echo "容器状态:"
docker-compose ps

echo ""
echo "API 健康检查:"
HEALTH_RESPONSE=$(curl -s -o /dev/null -w "%{http_code}" http://localhost:8000/health 2>/dev/null || echo "000")
if [ "$HEALTH_RESPONSE" = "200" ]; then
    echo "✓ API 健康检查通过 (HTTP $HEALTH_RESPONSE)"
else
    echo "✗ API 健康检查失败 (HTTP $HEALTH_RESPONSE)"
    echo "查看日志: docker-compose logs api"
    exit 1
fi

# Nginx 检查
NGINX_RESPONSE=$(curl -s -o /dev/null -w "%{http_code}" http://localhost:80/health 2>/dev/null || echo "000")
if [ "$NGINX_RESPONSE" = "200" ]; then
    echo "✓ Nginx 代理检查通过 (HTTP $NGINX_RESPONSE)"
else
    echo "⚠ Nginx 代理检查返回 HTTP $NGINX_RESPONSE (可能未配置域名)"
fi

echo ""
echo "============================================"
echo " 部署完成！"
echo " 访问地址: https://$DOMAIN"
echo " 健康检查: https://$DOMAIN/health"
echo " API 文档: https://$DOMAIN/docs"
echo "============================================"
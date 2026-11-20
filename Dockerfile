# 基础构建阶段
FROM python:3.10-slim as builder

WORKDIR /app

# 安装构建依赖（切换 apt 源到阿里云，避免 deb.debian.org 在国内超慢）
RUN sed -i 's/deb\.debian\.org/mirrors.aliyun.com/g' /etc/apt/sources.list.d/debian.sources /etc/apt/sources.list 2>/dev/null || true \
    && apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# 复制依赖文件
COPY requirements.txt requirements-dev.txt ./

# 安装Python依赖
RUN pip install --no-cache-dir --user -i https://mirrors.aliyun.com/pypi/simple/ -r requirements.txt -r requirements-dev.txt


# 生产镜像
FROM python:3.10-slim

WORKDIR /app

# 安装运行时依赖（切换 apt 源到阿里云）
RUN sed -i 's/deb\.debian\.org/mirrors.aliyun.com/g' /etc/apt/sources.list.d/debian.sources /etc/apt/sources.list 2>/dev/null || true \
    && apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# 补充运行时依赖（Pillow 用于验证码生成、python-multipart 用于文件上传，单独安装以复用 pip 缓存层）
RUN pip install --no-cache-dir -i https://mirrors.aliyun.com/pypi/simple/ \
    "Pillow>=10.0.0" \
    "python-multipart>=0.0.9"

# 从构建阶段复制已安装的包到 /usr/local（全局可读，非 root 用户 appuser 也能访问）
COPY --from=builder /root/.local /usr/local

# 复制应用代码
COPY . .

# 设置环境变量
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    LOG_LEVEL=INFO

# 创建非root用户
RUN adduser --disabled-password --gecos '' appuser && \
    chown -R appuser:appuser /app
USER appuser

# 暴露端口
EXPOSE 8000

# 健康检查
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# 启动命令
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]

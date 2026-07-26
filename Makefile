.PHONY: help install dev test test-unit test-integration test-api test-all lint format clean docker-build docker-up docker-down deploy

# 帮助信息
help:
	@echo "可用命令:"
	@echo "  make install          - 安装项目依赖"
	@echo "  make dev              - 安装开发依赖"
	@echo "  make test             - 运行所有测试"
	@echo "  make test-unit        - 运行单元测试"
	@echo "  make test-integration - 运行集成测试"
	@echo "  make test-api         - 运行API测试"
	@echo "  make test-all         - 运行完整测试套件"
	@echo "  make lint             - 运行代码检查"
	@echo "  make format           - 代码格式化"
	@echo "  make clean            - 清理缓存文件"
	@echo "  make docker-build     - 构建Docker镜像"
	@echo "  make docker-up        - 启动Docker容器"
	@echo "  make docker-down      - 停止Docker容器"
	@echo "  make deploy           - 部署到服务器"

# 安装项目依赖
install:
	pip install -r requirements.txt

# 安装开发依赖
dev:
	pip install -r requirements.txt
	pip install -r requirements-dev.txt

# 运行所有测试
test:
	python -m pytest tests/ -v --tb=short

# 运行单元测试
test-unit:
	python -m pytest tests/unit/ -v --tb=short

# 运行集成测试
test-integration:
	python -m pytest tests/integration/ -v --tb=short

# 运行API测试
test-api:
	python -m pytest tests/api/ -v --tb=short

# 运行完整测试套件（带覆盖率）
test-all:
	python -m pytest tests/ --cov=src --cov-report=xml --cov-report=html --cov-fail-under=80

# 代码检查
lint:
	flake8 . --count --select=E9,F63,F7,F82 --show-source --statistics
	black --check . --exclude='(\.git|\.venv|__pycache__|build|dist)'

# 代码格式化
format:
	black . --exclude='(\.git|\.venv|__pycache__|build|dist)'
	isort . --skip-gitignore

# 清理缓存文件
clean:
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".mypy_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name "htmlcov" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true
	find . -type f -name ".coverage" -delete 2>/dev/null || true
	rm -rf dist/ build/ *.egg-info/

# 构建Docker镜像
docker-build:
	docker build -t reqtestagent:latest .

# 启动Docker容器（生产环境）
docker-up:
	docker-compose up -d

# 停止Docker容器
docker-down:
	docker-compose down

# 启动Docker容器（开发环境）
docker-dev:
	docker-compose -f docker-compose.dev.yml up -d

# 部署到服务器
deploy:
	@echo "请确保已配置SSH和服务器信息"
	scp -r ./dist/* user@server:/var/www/reqtestagent/
	@echo "部署完成"

# 运行Docker Compose测试
docker-test:
	docker-compose -f docker-compose.yml up -d
	sleep 10
	python -m pytest tests/ --tb=short
	docker-compose down

# 生成 coverage 报告
coverage:
	python -m pytest tests/ --cov=src --cov-report=html --cov-report=term
	open htmlcov/index.html || xdg-open htmlcov/index.html || start htmlcov/index.html

# 运行类型检查
type-check:
	mypy src --ignore-missing-imports

# 运行安全扫描
security:
	trufflehog filesystem .

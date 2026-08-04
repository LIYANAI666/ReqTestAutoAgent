# ============================================================
# 本地部署脚本 - 提交代码并推送到 GitHub
# 用法: powershell -File deploy/deploy_local.ps1
# ============================================================

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $repoRoot

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  ReqTestAutoAgent 本地部署脚本" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# 1. 检查是否有未提交的更改
Write-Host "[1/4] 检查代码变更..." -ForegroundColor Yellow
$changes = git status --short
if (-not $changes) {
    Write-Host "  [SKIP] 没有未提交的更改" -ForegroundColor Green
} else {
    Write-Host "  变更文件:" -ForegroundColor White
    Write-Host $changes
    
    # 2. 添加修复文件
    Write-Host "[2/4] 添加修复文件..." -ForegroundColor Yellow
    git add api/routes/testcases.py data/repositories/testcase_repository.py
    
    # 3. 提交
    Write-Host "[3/4] 提交代码..." -ForegroundColor Yellow
    git commit -m "fix: 修复测试用例批量导入500错误 - _create_audit缺少user_id字段"

    # 4. 推送到 GitHub
    Write-Host "[4/4] 推送到 GitHub..." -ForegroundColor Yellow
    $branch = git rev-parse --abbrev-ref HEAD
    git push origin $branch
    
    Write-Host "  推送完成! 分支: $branch" -ForegroundColor Green
}

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  本地部署完成! 下一步: 在 ECS 上执行 deploy_ecs.sh" -ForegroundColor Cyan
Write-Host "  上传命令: scp deploy/deploy_ecs.sh root@223.4.179.237:/opt/ReqTestAutoAgent/deploy/" -ForegroundColor White
Write-Host "========================================" -ForegroundColor Cyan
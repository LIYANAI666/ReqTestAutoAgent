# E2E 冒烟测试本地一键执行
# 依赖：前端已 npm install，后端 .venv310 已就绪，Playwright 浏览器已安装（npm run e2e:install）
$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $repoRoot

if (-not (Test-Path ".\.venv310\Scripts\python.exe")) {
    throw "未找到 .venv310，请先创建虚拟环境并安装依赖"
}

Push-Location (Join-Path $repoRoot "frontend")
try {
    npm run build
    if ($LASTEXITCODE -ne 0) { throw "前端构建失败" }

    npm run e2e
    exit $LASTEXITCODE
}
finally {
    Pop-Location
}

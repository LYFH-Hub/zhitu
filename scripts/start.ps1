$ErrorActionPreference = "Stop"

if (-not (Test-Path -LiteralPath ".env")) {
    Write-Host "未找到 .env。服务会启动，但配置百炼 API Key 前不能开始面试。" -ForegroundColor Yellow
}

docker compose up --build -d
docker compose ps

Write-Host "工作台: http://localhost:8080" -ForegroundColor Green
Write-Host "Swagger: http://localhost:8000/docs" -ForegroundColor Green

$ErrorActionPreference = "Stop"

Push-Location backend
try {
    uv sync --all-groups
    uv run ruff check app tests migrations evaluation
    uv run alembic check
    uv run pytest -q
}
finally {
    Pop-Location
}

Push-Location frontend
try {
    pnpm install --frozen-lockfile
    pnpm run typecheck
    pnpm run build
}
finally {
    Pop-Location
}

docker compose config --quiet
Write-Host "全部检查通过。" -ForegroundColor Green

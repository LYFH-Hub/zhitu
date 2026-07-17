param(
    [string]$OutputDirectory = ""
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
if (-not $OutputDirectory) {
    $OutputDirectory = Join-Path $root "backups"
}
$OutputDirectory = [System.IO.Path]::GetFullPath($OutputDirectory)
New-Item -ItemType Directory -Force -Path $OutputDirectory | Out-Null

Push-Location $root
try {
    $container = (docker compose ps -q postgres).Trim()
    if (-not $container) { throw "PostgreSQL is not running. Run docker compose up -d first." }
    $stamp = Get-Date -Format "yyyyMMdd-HHmmss"
    $name = "career-interviewer-$stamp.dump"
    $containerFile = "/tmp/$name"
    $target = Join-Path $OutputDirectory $name
    docker exec $container pg_dump -U interview -d interview -Fc -f $containerFile
    if ($LASTEXITCODE -ne 0) { throw "pg_dump failed." }
    docker cp "${container}:$containerFile" $target
    docker exec $container rm -f $containerFile
    Write-Host "Backup created: $target"
} finally {
    Pop-Location
}

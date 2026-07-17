param(
    [Parameter(Mandatory = $true)]
    [string]$BackupFile,
    [switch]$ConfirmRestore
)

$ErrorActionPreference = "Stop"
if (-not $ConfirmRestore) {
    throw "Restore replaces the current database. Add -ConfirmRestore to continue."
}
$root = Split-Path -Parent $PSScriptRoot
$resolvedBackup = (Resolve-Path -LiteralPath $BackupFile).Path
if ([System.IO.Path]::GetExtension($resolvedBackup) -ne ".dump") {
    throw "Only .dump files created by backup.ps1 are accepted."
}

Push-Location $root
try {
    $container = (docker compose ps -q postgres).Trim()
    if (-not $container) { throw "PostgreSQL is not running." }
    $containerFile = "/tmp/career-interviewer-restore.dump"
    docker compose stop backend worker
    docker cp $resolvedBackup "${container}:$containerFile"
    docker exec $container pg_restore -U interview -d interview --clean --if-exists --no-owner $containerFile
    if ($LASTEXITCODE -ne 0) { throw "pg_restore failed; application services remain stopped." }
    docker exec $container rm -f $containerFile
    docker compose up -d backend worker frontend
    Write-Host "Restore complete. Backend and worker restarted."
} finally {
    Pop-Location
}

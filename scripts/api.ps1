#requires -Version 7.4
param([switch]$Setup)
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
Push-Location (Split-Path $PSScriptRoot)
try {
    $python = './.venv/Scripts/python.exe'
    if ($Setup) {
        docker compose -p factorypulse up -d --wait
        & $python -m alembic upgrade head
        & $python -m factorypulse.api.store
    }
    & $python -m uvicorn factorypulse.api.main:app --host 127.0.0.1 --port 8001 --no-access-log
} finally { Pop-Location }

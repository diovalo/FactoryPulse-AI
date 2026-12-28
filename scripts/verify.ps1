#requires -Version 7.4
param([switch]$RequireCuda)
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
Push-Location (Split-Path $PSScriptRoot)
try {
    docker compose -p factorypulse config -q
    & ./.tools/Scripts/uv.exe pip check --python .venv/Scripts/python.exe
    & ./.venv/Scripts/ruff.exe format --check src tests
    & ./.venv/Scripts/ruff.exe check src tests
    & ./.venv/Scripts/python.exe -m factorypulse.checks $RequireCuda.IsPresent
    & ./.venv/Scripts/python.exe -m pytest -q --tb=short
} finally { Pop-Location }

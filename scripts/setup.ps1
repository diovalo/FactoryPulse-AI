#requires -Version 7.4
param([ValidateSet("cpu","cuda")][string]$Device = "cpu")
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
Push-Location (Split-Path $PSScriptRoot)
try {
    & ./scripts/init-env.ps1
    $python = py -3.13 -c 'import sys; print(sys.executable)'
    if (!(Test-Path .tools/Scripts/uv.exe)) {
        & $python -m venv .tools
        & ./.tools/Scripts/python.exe -m pip install uv==0.14.0
    }
    & ./.tools/Scripts/uv.exe sync --cache-dir .uv-cache --locked --python $python --group ml --group api --group monitoring --group $Device
    docker compose -p factorypulse up --build -d --wait --wait-timeout 240
} finally { Pop-Location }

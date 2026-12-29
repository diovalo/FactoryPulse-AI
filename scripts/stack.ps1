#requires -Version 7.4
param([ValidateSet("up","check","stop","status")][string]$Action="up")
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
Push-Location (Split-Path $PSScriptRoot)
try {
    & ./scripts/init-env.ps1
    $compose = @('compose','-p','factorypulse-full','-f','compose.yaml','-f','compose.full.yaml')
    switch ($Action) {
        up {
            docker @compose config --quiet
            docker @compose --parallel 1 up --build -d --wait --wait-timeout 2400
        }
        check {
            docker @compose exec -T api uv pip check --python .venv/bin/python
            docker @compose exec -T api python -m factorypulse.fd001 --verify
            docker @compose exec -T -e FACTORYPULSE_REQUIRE_ALL=1 api python -m pytest -q -p no:cacheprovider
        }
        stop { docker @compose stop }
        status { docker @compose ps -a }
    }
} finally { Pop-Location }

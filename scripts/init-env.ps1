$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot
$path = Join-Path $root '.env'
if (Test-Path $path) { return }
$content = Get-Content -Raw (Join-Path $root '.env.example')
$content = $content -replace '(?m)PASSWORD=(?=\r?$)', { 'PASSWORD=' + [Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(32)) }
$stream = [IO.File]::Open($path, [IO.FileMode]::CreateNew)
try { $stream.Write([Text.Encoding]::UTF8.GetBytes($content)) } finally { $stream.Dispose() }

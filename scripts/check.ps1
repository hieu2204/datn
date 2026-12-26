# Runs every automatic check, one heavy command at a time, and prints a summary.
# Usage: .\scripts\check.ps1 [-Api] [-Web]   (no switch = both)
param([switch]$Api, [switch]$Web)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$apiDir = Join-Path $root 'apps\api'
$webDir = Join-Path $root 'apps\web'
$python = Join-Path $apiDir '.venv\Scripts\python.exe'
$heavy = Join-Path $PSScriptRoot 'heavy.py'
$env:PYTHONUTF8 = '1'
if (-not $Api -and -not $Web) { $Api = $true; $Web = $true }
$results = [ordered]@{}

function Invoke-Check([string]$name, [string]$workDir, [string[]]$command) {
    Write-Host "`n=== $name"
    Push-Location $workDir
    try {
        python $heavy -- @command
        $script:results[$name] = $LASTEXITCODE
    } finally { Pop-Location }
}

# Secrets must not be in any file git would track.
Write-Host '=== secrets'
Push-Location $root
try {
    $keyFiles = git grep --untracked -lE 'sk-ant-[A-Za-z0-9_-]{20,}'
    $envFiles = git ls-files --cached --others --exclude-standard | Where-Object { $_ -match '(^|/)\.env($|\.)' -and $_ -notmatch '\.env(\.production)?\.example$' }
    $keyFiles; $envFiles
    $results['secrets'] = [int][bool]($keyFiles -or $envFiles)
} finally { Pop-Location }

if ($Api) {
    if (Test-Path (Join-Path $root 'an-tam-data\tools\validate_seed.py')) {
        Invoke-Check 'validate_seed' $root @($python, 'an-tam-data/tools/validate_seed.py')
    }
    Invoke-Check 'ruff check' $apiDir @($python, '-m', 'ruff', 'check', '.')
    Invoke-Check 'ruff format' $apiDir @($python, '-m', 'ruff', 'format', '--check', '.')
    Invoke-Check 'contract' $apiDir @($python, '-m', 'tests.contract')
    Invoke-Check 'openapi.json' $apiDir @($python, '-m', 'app.openapi_export', '--check')
    Invoke-Check 'pytest' $apiDir @($python, '-m', 'pytest', '-q')
}
if ($Web) {
    if (Test-Path (Join-Path $webDir 'node_modules')) {
        Invoke-Check 'tsc' $webDir @('npx', '--no-install', 'tsc', '--noEmit')
        Invoke-Check 'eslint' $webDir @('npx', '--no-install', 'eslint', '.')
        Invoke-Check 'check:hex' $webDir @('npm', 'run', 'check:hex')
        Invoke-Check 'test:unit' $webDir @('npm', 'run', 'test:unit')
    } else {
        Write-Warning 'apps\web has no node_modules, web checks did not run'
        $results['web'] = 1
    }
}

Write-Host "`n=== Summary"
$failed = 0
foreach ($name in $results.Keys) {
    $status = 'OK'
    if ($results[$name] -ne 0) { $status = 'FAILED'; $failed++ }
    Write-Host ('{0,-14} {1}' -f $name, $status)
}
exit [int]($failed -gt 0)

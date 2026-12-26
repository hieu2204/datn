# Starts An Tam: database, API (8010), worker, web (3100).
# Usage: .\scripts\start.ps1 [-Dev] [-NoWeb]
#   -Dev    run "next dev" even when a production build exists
#   -NoWeb  database, API and worker only
param([switch]$Dev, [switch]$NoWeb)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$api = Join-Path $root 'apps\api'
$web = Join-Path $root 'apps\web'
$python = Join-Path $api '.venv\Scripts\python.exe'
$heavy = Join-Path $PSScriptRoot 'heavy.py'
$runDir = Join-Path $root '.run'
$logDir = Join-Path $root 'logs'
$pidFile = Join-Path $runDir 'pids.json'
$env:PYTHONUTF8 = '1'
$env:NEXT_TELEMETRY_DISABLED = '1'

function Assert-LastExit([string]$what) {
    if ($LASTEXITCODE -ne 0) { throw "$what failed (exit code $LASTEXITCODE)" }
}

function Test-Port([int]$port) {
    $client = New-Object Net.Sockets.TcpClient
    try { $client.Connect('127.0.0.1', $port); return $true } catch { return $false } finally { $client.Close() }
}

# Start-Process overwrites its log files: move the previous run aside, keep the last 5 of each.
function Save-OldLog([string]$file) {
    $path = Join-Path $logDir $file
    if (-not (Test-Path $path)) { return }
    $old = Get-Item $path
    if ($old.Length -eq 0) { return }
    Move-Item $path (Join-Path $logDir ('{0}.{1:yyyyMMdd-HHmmss}.log' -f $old.BaseName, $old.LastWriteTime)) -Force
    Get-ChildItem $logDir -Filter "$($old.BaseName).*-*.log" | Sort-Object Name -Descending |
        Select-Object -Skip 5 | Remove-Item
}

function Start-Part([string]$name, [string]$exe, [string[]]$arguments, [string]$workDir) {
    Save-OldLog "$name.out.log"
    Save-OldLog "$name.err.log"
    $process = Start-Process -FilePath $exe -ArgumentList $arguments -WorkingDirectory $workDir `
        -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput (Join-Path $logDir "$name.out.log") `
        -RedirectStandardError (Join-Path $logDir "$name.err.log")
    $script:parts += @{ name = $name; pid = $process.Id; started = $process.StartTime.Ticks }
    ConvertTo-Json @($script:parts) | Out-File -FilePath $pidFile -Encoding ascii
    Write-Host "  $name started (PID $($process.Id), log: logs\$name.err.log)"
    return $process
}

function Wait-Until([string]$name, $process, [int]$seconds, [scriptblock]$ready) {
    $deadline = (Get-Date).AddSeconds($seconds)
    while ((Get-Date) -lt $deadline) {
        if (& $ready) { return }
        if ($process -and $process.HasExited) { throw "$name stopped. See logs\$name.err.log" }
        Start-Sleep -Milliseconds 500
    }
    throw "$name is not ready after $seconds seconds. See logs\$name.err.log"
}

if (Test-Port 8010) { throw 'Port 8010 is in use. Run scripts\stop.ps1 first.' }
if (-not $NoWeb -and (Test-Port 3100)) { throw 'Port 3100 is in use. Run scripts\stop.ps1 first.' }
New-Item -ItemType Directory -Force $runDir, $logDir | Out-Null
$parts = @()

Write-Host '[1/5] Tools and .env'
if (-not (Test-Path $python)) {
    python -m venv (Join-Path $api '.venv'); Assert-LastExit 'Creating .venv'
    python $heavy -- $python -m pip install -q --disable-pip-version-check -r (Join-Path $api 'requirements.txt')
    Assert-LastExit 'pip install'
}
& $python (Join-Path $PSScriptRoot 'init_env.py'); Assert-LastExit 'Creating .env'

Write-Host '[2/5] Database'
docker compose --project-directory $root up -d --wait db; Assert-LastExit 'docker compose'

Write-Host '[3/5] Migrations and seed data'
Push-Location $api
try {
    & $python -m alembic upgrade head; Assert-LastExit 'Migration'
    $count = docker exec antam-db psql -U antam -d antam -tAc 'select count(*) from departments'
    Assert-LastExit 'Reading the database'
    if ([int]"$count".Trim() -eq 0) {
        foreach ($step in 'load', 'demo-reset') {
            & $python -m app.seed $step
            if ($LASTEXITCODE -ne 0) { Write-Warning "seed $step failed, the site will have no demo data"; break }
        }
    }
} finally { Pop-Location }

Write-Host '[4/5] API and worker'
# Keep-alive 75 s: Next reuses idle connections. With the 5 s default, uvicorn closes one just as
# Next sends on it, and the visitor gets a random 500.
# No access log: query strings can carry symptoms or emails.
$apiProcess = Start-Part 'api' $python @('-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', '8010', '--no-access-log', '--timeout-keep-alive', '75') $api
Wait-Until 'api' $apiProcess 60 {
    try { (Invoke-RestMethod 'http://127.0.0.1:8010/api/v1/health' -TimeoutSec 5).db -eq $true } catch { $false }
}
Start-Part 'worker' $python @('-m', 'app.worker') $api | Out-Null

Write-Host '[5/5] Web'
$next = Join-Path $web 'node_modules\next\dist\bin\next'
if ($NoWeb) {
    Write-Host '  skipped'
} elseif (-not (Test-Path $next)) {
    Write-Warning 'apps\web has no node_modules. Run: npm ci (in apps\web), then start again.'
} else {
    $mode = 'dev'
    if (-not $Dev -and (Test-Path (Join-Path $web '.next\BUILD_ID'))) { $mode = 'start' }
    Write-Host "  mode: next $mode"
    $node = (Get-Command node).Source
    $webProcess = Start-Part 'web' $node @("`"$next`"", $mode, '-p', '3100', '-H', '127.0.0.1') $web
    Wait-Until 'web' $webProcess 120 { Test-Port 3100 }
    Write-Host 'Ready: http://localhost:3100'
}
Write-Host 'API docs: http://127.0.0.1:8010/api/v1/docs'
Write-Host 'Stop everything: scripts\stop.ps1'

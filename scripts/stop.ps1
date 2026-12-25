# Stops what start.ps1 started. Data is kept.
# Usage: .\scripts\stop.ps1 [-KeepDb]
param([switch]$KeepDb)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$pidFile = Join-Path $root '.run\pids.json'

if (Test-Path $pidFile) {
    foreach ($part in (Get-Content $pidFile -Raw | ConvertFrom-Json)) {
        $process = Get-Process -Id $part.pid -ErrorAction SilentlyContinue
        # Windows reuses PIDs: the start time proves it is still our process.
        if ($process -and $process.StartTime.Ticks -eq $part.started) {
            taskkill /PID $part.pid /T /F | Out-Null
            Write-Host "Stopped $($part.name) (PID $($part.pid))"
        } else {
            Write-Host "$($part.name) was not running"
        }
    }
    Remove-Item $pidFile
} else {
    Write-Host 'No processes recorded by start.ps1'
}

if (-not $KeepDb) {
    docker compose --project-directory $root stop db
    if ($LASTEXITCODE -ne 0) { throw 'Stopping the database failed' }
}
exit 0

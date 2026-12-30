# Dumps one database of the antam-db container to a file and checks the file.
# Usage: .\scripts\backup.ps1 [-Database antam] [-OutDir backups] [-Keep 7]
#   -Keep   newest dumps to keep for this database, 0 = keep all
# The dump holds personal data and is NOT encrypted. Keep a copy on another, encrypted drive.
param(
    [ValidatePattern('^[a-z_][a-z0-9_]{0,49}$')][string]$Database = 'antam',
    [string]$OutDir,
    [ValidateRange(0, 1000)][int]$Keep = 7,
    [string]$Container = 'antam-db'
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
if (-not $OutDir) { $OutDir = Join-Path $root 'backups' }

function Assert-LastExit([string]$what) {
    if ($LASTEXITCODE -ne 0) { throw "$what failed (exit code $LASTEXITCODE)" }
}

New-Item -ItemType Directory -Force $OutDir | Out-Null
$name = '{0}-{1:yyyyMMdd-HHmmss}.dump' -f $Database, (Get-Date)
$target = Join-Path (Resolve-Path $OutDir).Path $name
$inside = "/tmp/$name"
$done = $false
try {
    # Dump inside the container, then copy: ">" in Windows PowerShell corrupts binary output.
    docker exec $Container pg_dump -U antam -d $Database -Fc -f $inside; Assert-LastExit 'pg_dump'
    $tables = @(docker exec $Container pg_restore --list $inside | Select-String ' TABLE DATA ')
    Assert-LastExit 'Reading the dump back'
    if ($tables.Count -eq 0) { throw 'The dump has no tables' }
    docker cp -q "${Container}:$inside" $target; Assert-LastExit 'docker cp'
    $size = [long]"$(docker exec $Container stat -c %s $inside)".Trim()
    if ((Get-Item $target).Length -ne $size) { throw 'The copied file is incomplete' }
    $done = $true
} finally {
    docker exec $Container rm -f $inside
    if (-not $done -and (Test-Path $target)) { Remove-Item $target }
}
Write-Host "Saved $target ($size bytes, $($tables.Count) tables)"

# Uploaded doctor photos live outside the database.
$uploads = Join-Path $root 'uploads'
if ($Database -eq 'antam' -and (Test-Path (Join-Path $uploads 'doctors\*'))) {
    $photos = $target -replace '\.dump$', '-uploads.zip'
    Compress-Archive -Path (Join-Path $uploads '*') -DestinationPath $photos
    Write-Host "Saved $photos"
}

if ($Keep -gt 0) {
    # The date pattern keeps "antam" from matching dumps of "antam_test_x".
    $pattern = '^' + [regex]::Escape($Database) + '-\d{8}-\d{6}\.dump$'
    Get-ChildItem $OutDir -File | Where-Object { $_.Name -match $pattern } |
        Sort-Object Name -Descending | Select-Object -Skip $Keep |
        ForEach-Object { Remove-Item $_.FullName; Write-Host "Removed old $($_.Name)" }
}
exit 0

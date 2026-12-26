# Restores a dump made by backup.ps1 into a database you name. There is no default database.
# Usage: .\scripts\restore.ps1 -File backups\antam-....dump -Database antam_test_restore
#   -Confirm        the database name again, instead of typing it when asked
#   -CompareWith    after restoring, compare row counts of every table with this database
#   -OverwriteLive  required to replace "antam". Stop the app first: scripts\stop.ps1 -KeepDb
# The dump is loaded into a temporary database first, so a bad file never destroys the old data.
param(
    [Parameter(Mandatory = $true)][string]$File,
    [Parameter(Mandatory = $true)][ValidatePattern('^[a-z_][a-z0-9_]{0,49}$')][string]$Database,
    [string]$Confirm,
    [ValidatePattern('^[a-z_][a-z0-9_]{0,49}$')][string]$CompareWith,
    [switch]$OverwriteLive,
    [string]$Container = 'antam-db'
)

$ErrorActionPreference = 'Stop'
$live = 'antam'

function Assert-LastExit([string]$what) {
    if ($LASTEXITCODE -ne 0) { throw "$what failed (exit code $LASTEXITCODE)" }
}

function Invoke-Sql([string]$db, [string]$sql) {
    $rows = docker exec $Container psql -U antam -d $db -v ON_ERROR_STOP=1 -qtAc $sql
    Assert-LastExit "SQL in $db"
    return $rows
}

function Get-RowCounts([string]$db) {
    $counts = [ordered]@{}
    $tables = Invoke-Sql $db "select tablename from pg_tables where schemaname = 'public' order by 1"
    foreach ($table in $tables) { $counts[$table] = [long](Invoke-Sql $db "select count(*) from public.$table") }
    return $counts
}

if (-not (Test-Path $File -PathType Leaf)) { throw "File not found: $File" }
if ($Database -in 'postgres', 'template0', 'template1') { throw "$Database is a system database" }
if ($Database -eq $live -and -not $OverwriteLive) {
    throw "$live is the live database. Restore into another name, or add -OverwriteLive."
}
if (-not $Confirm) {
    Write-Host "Everything in database '$Database' will be replaced."
    $Confirm = Read-Host 'Type the database name to continue'
}
if ($Confirm -cne $Database) { throw 'The name does not match. Nothing was changed.' }

$exists = Invoke-Sql 'postgres' "select 1 from pg_database where datname = '$Database'"
if ($Database -eq $live -and $exists) {
    $busy = [int](Invoke-Sql 'postgres' "select count(*) from pg_stat_activity where datname = '$live'")
    if ($busy -gt 0) { throw "$live has $busy open connections. Run scripts\stop.ps1 -KeepDb first." }
    Write-Host 'Backing up the current data first'
    & (Join-Path $PSScriptRoot 'backup.ps1') -Database $live -Keep 0 -Container $Container
    if ($LASTEXITCODE -ne 0) { throw 'The safety backup failed. Nothing was changed.' }
}

$staging = "${Database}_restoring"
$inside = "/tmp/restore-$([guid]::NewGuid().ToString('N')).dump"
try {
    docker cp -q (Resolve-Path $File).Path "${Container}:$inside"; Assert-LastExit 'docker cp'
    Invoke-Sql 'postgres' "drop database if exists $staging with (force)"
    Invoke-Sql 'postgres' "create database $staging"
    docker exec -u root $Container pg_restore -U antam -d $staging --exit-on-error --no-owner $inside
    Assert-LastExit 'pg_restore'
    Invoke-Sql 'postgres' "drop database if exists $Database with (force)"
    Invoke-Sql 'postgres' "alter database $staging rename to $Database"
} finally {
    docker exec -u root $Container rm -f $inside
    docker exec $Container psql -U antam -d postgres -qc "drop database if exists $staging with (force)"
}

$restored = Get-RowCounts $Database
$total = ($restored.Values | Measure-Object -Sum).Sum
Write-Host "Restored $Database`: $($restored.Count) tables, $total rows"
if (-not $CompareWith) { exit 0 }

$expected = Get-RowCounts $CompareWith
$different = 0
foreach ($table in @($expected.Keys) + @($restored.Keys) | Sort-Object -Unique) {
    $same = $expected.Contains($table) -and $restored.Contains($table) -and $expected[$table] -eq $restored[$table]
    if (-not $same) { $different++ }
    Write-Host ('{0,-22} {1,8} {2,8} {3}' -f $table, $expected[$table], $restored[$table], $(if ($same) { 'OK' } else { 'DIFFERENT' }))
}
if ($different) { Write-Host "$different tables differ from $CompareWith"; exit 1 }
Write-Host "All tables match $CompareWith"
exit 0

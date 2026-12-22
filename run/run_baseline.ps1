# Quick machine check before each work session (SQLite round B1, about 1 minute)
# If B1 differs from earlier runs by more than ~5-10%, something is off with the machine that day - find out why before running more
param([ValidateSet('S', 'M', 'L')][string]$Size = 'S')
. "$PSScriptRoot\_common.ps1"
# Folders are named baseline_<size>_<time> and are left out of the scoreboard
Invoke-DbBench -Database sqlite -Size $Size -Rounds 'A1,B1' -RunPrefix 'baseline'

$runs = Get-ChildItem (Join-Path $Root 'results') -Directory -Filter "baseline_${Size}_*" | Sort-Object Name
$rows = foreach ($r in $runs) {
    $p = Join-Path $r.FullName 'results.json'
    if (Test-Path $p) {
        $j = Get-Content $p -Raw | ConvertFrom-Json
        if ($j.rounds.B1.summary) { [pscustomobject]@{ run = $r.Name; p50_ms = $j.rounds.B1.summary.p50_ms; ops_per_sec = $j.rounds.B1.summary.ops_per_sec } }
    }
}
Write-Host "`nSQLite B1 history (size $Size):" -ForegroundColor Cyan
$rows | Format-Table -AutoSize

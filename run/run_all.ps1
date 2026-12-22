# Run the whole competition for one size in one go: (create data) -> baseline -> 8 DBs in order -> scoreboard
# Example:  .\run\run_all.ps1                                   (size L, every DB, every round)
#           .\run\run_all.ps1 -Rounds "A1,B2,B3,B4,C2,E1"       (only these rounds, for every DB)
#           .\run\run_all.ps1 -Only "clickhouse,valkey"         (only some DBs, e.g. to redo ones that failed)
#           .\run\run_all.ps1 -DryRun                           (show what would run, run nothing)
# One DB failing does not stop the rest. A status table is printed at the end,
# and everything shown on screen is also saved to results\run_all_<size>_<time>.log
param(
    [ValidateSet('M', 'L')][string]$Size = 'L',
    [string]$Rounds = '',
    [string]$Only = '',
    [switch]$SkipBaseline,
    [switch]$DryRun
)
. "$PSScriptRoot\_common.ps1"

$order = 'sqlite', 'duckdb', 'postgres', 'supabase_rest', 'clickhouse', 'valkey', 'qdrant', 'opensearch'
$dbs = $order
if ($Only) {
    $wanted = @($Only -split '[,\s]+' | Where-Object { $_ })
    $bad = @($wanted | Where-Object { $order -notcontains $_ })
    if ($bad.Count -gt 0) { throw "Unknown db: $($bad -join ', ')  (choose from: $($order -join ', '))" }
    $dbs = @($order | Where-Object { $wanted -contains $_ })
}
$amazon = Join-Path $Root 'data\raw\meta_Musical_Instruments.jsonl'
$needData = -not (Test-Path (Join-Path $Root "data\$Size\queries.json"))

Write-Host "=== Run all: size $Size ===" -ForegroundColor Green
Write-Host "  create data : $(if ($needData) { 'yes (not found yet, ~25-30 min)' } else { 'no (already exists)' })"
Write-Host "  baseline    : $(if ($SkipBaseline) { 'skip' } else { 'size M (machine check)' })"
Write-Host "  DBs         : $($dbs -join ', ')"
Write-Host "  rounds      : $(if ($Rounds) { $Rounds } else { 'all' })"
if ($DryRun) { Write-Host 'Dry run - nothing was started.' -ForegroundColor Yellow; return }

$stamp = (Get-Date).ToString('yyyyMMdd-HHmmss', [Globalization.CultureInfo]::InvariantCulture)
$logFile = Join-Path $Root "results\run_all_${Size}_$stamp.log"
Start-Transcript -Path $logFile | Out-Null
$allStart = Get-Date
$report = @()
try {
    Assert-Docker

    # 1) data
    if ($needData) {
        if ($Size -eq 'L' -and -not (Test-Path $amazon)) { throw "Amazon file not found: $amazon" }
        Write-Host "`n>> Creating dataset $Size ..." -ForegroundColor Cyan
        & "$PSScriptRoot\generate_data.ps1" -Size $Size -AmazonFile $amazon
        if (-not (Test-Path (Join-Path $Root "data\$Size\queries.json"))) { throw "Creating dataset $Size failed - stopping" }
    }

    # 2) baseline (always size M: it only checks that the machine is as fast as usual)
    if (-not $SkipBaseline) {
        Write-Host "`n>> Baseline (size M) ..." -ForegroundColor Cyan
        & "$PSScriptRoot\run_baseline.ps1" -Size M
    }

    # 3) each DB, one after another
    $i = 0
    foreach ($db in $dbs) {
        $i++
        Write-Host "`n>> [$i/$($dbs.Count)] $db  (started $(Get-Date -Format 'HH:mm'))" -ForegroundColor Cyan
        $t0 = Get-Date
        try { Invoke-DbBench -Database $db -Size $Size -Rounds $Rounds }
        catch { Write-Host "!! $db stopped with an error: $_" -ForegroundColor Red }
        $mins = [math]::Round(((Get-Date) - $t0).TotalMinutes, 1)

        # find this run's folder and count bad rounds
        $dir = Get-ChildItem (Join-Path $Root 'results') -Directory -Filter "${db}_${Size}_*" |
            Where-Object { $_.CreationTime -ge $t0.AddSeconds(-5) } | Sort-Object CreationTime | Select-Object -Last 1
        $status = 'no results'
        if ($dir -and (Test-Path "$($dir.FullName)\results.json")) {
            $j = Get-Content "$($dir.FullName)\results.json" -Raw -Encoding UTF8 | ConvertFrom-Json
            $bad = @($j.rounds.PSObject.Properties | Where-Object { $_.Value.status -in 'error', 'skipped' } |
                ForEach-Object { "$($_.Name)=$($_.Value.status)" })
            $status = if (-not $j.meta.finished) { 'not finished' } elseif ($bad.Count -eq 0) { 'ok' } else { $bad -join ' ' }
        }
        $report += [pscustomobject]@{ db = $db; minutes = $mins; status = $status; folder = $(if ($dir) { $dir.Name } else { '-' }) }
    }

    # 4) scoreboard
    Write-Host "`n>> Scoreboard ..." -ForegroundColor Cyan
    & "$PSScriptRoot\compare.ps1" -Size $Size
}
finally {
    Write-Host "`n=== Summary (size $Size, total $([math]::Round(((Get-Date) - $allStart).TotalHours, 2)) h) ===" -ForegroundColor Green
    $report | Format-Table -AutoSize | Out-String | Write-Host
    $failed = @($report | Where-Object { $_.status -ne 'ok' })
    if ($failed.Count -gt 0) {
        Write-Host "Not ok: $($failed.db -join ', ')  - redo only these with:" -ForegroundColor Yellow
        Write-Host "  .\run\run_all.ps1 -Size $Size -SkipBaseline -Only `"$($failed.db -join ',')`"" -ForegroundColor Yellow
    }
    Write-Host "Scoreboard: results\scoreboard_$Size.md   Log: results\run_all_${Size}_$stamp.log"
    Stop-Transcript | Out-Null
}

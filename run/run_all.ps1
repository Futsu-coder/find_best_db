# Run round 2 for one size in one go: (prepare data) -> 4 DBs in order -> scoreboard
# Example:  .\run\run_all.ps1 -Size M                              (every DB, every round)
#           .\run\run_all.ps1 -Size S -Quick                       (quick system test of every DB)
#           .\run\run_all.ps1 -Size L -Only "greptimedb,openobserve"  (only some DBs, e.g. to redo ones that failed)
#           .\run\run_all.ps1 -Size M -Rounds "T3,T4"              (only these rounds; T1 is added automatically)
#           .\run\run_all.ps1 -DryRun                              (show what would run, run nothing)
# One DB failing does not stop the rest. A status table is printed at the end,
# and everything shown on screen is also saved to results\run_all_<size>_<time>.log
param(
    [ValidateSet('S', 'M', 'L')][string]$Size = 'L',
    [string]$Rounds = '',
    [string]$Only = '',
    [switch]$Quick,
    [switch]$DryRun
)
. "$PSScriptRoot\_common.ps1"

$dbs = $DbOrder
if ($Only) {
    $wanted = @($Only -split '[,\s]+' | Where-Object { $_ })
    $bad = @($wanted | Where-Object { $DbOrder -notcontains $_ })
    if ($bad.Count -gt 0) { throw "Unknown db: $($bad -join ', ')  (choose from: $($DbOrder -join ', '))" }
    $dbs = @($DbOrder | Where-Object { $wanted -contains $_ })
}
$needData = -not (Test-Path (Join-Path $Root "data\telemetry\$Size\queries.json"))

Write-Host "=== Run all (round 2): size $Size$(if ($Quick) { ' QUICK' }) ===" -ForegroundColor Green
Write-Host "  prepare data : $(if ($needData) { 'yes (not found yet)' } else { 'no (already exists)' })"
Write-Host "  DBs          : $($dbs -join ', ')"
Write-Host "  rounds       : $(if ($Rounds) { $Rounds } else { 'all' })"
if ($DryRun) { Write-Host 'Dry run - nothing was started.' -ForegroundColor Yellow; return }

$stamp = (Get-Date).ToString('yyyyMMdd-HHmmss', [Globalization.CultureInfo]::InvariantCulture)
$logFile = Join-Path $Root "results\run_all_${Size}_$stamp.log"
New-Item -ItemType Directory -Force (Join-Path $Root 'results') | Out-Null
Start-Transcript -Path $logFile | Out-Null
$allStart = Get-Date
$report = @()
try {
    Assert-Docker

    # 1) data
    if ($needData) {
        Write-Host "`n>> Preparing dataset $Size ..." -ForegroundColor Cyan
        & "$PSScriptRoot\prepare_data.ps1" -Size $Size
        if (-not (Test-Path (Join-Path $Root "data\telemetry\$Size\queries.json"))) { throw "Preparing dataset $Size failed - stopping" }
    }

    # 2) each DB, one after another
    $i = 0
    foreach ($db in $dbs) {
        $i++
        Write-Host "`n>> [$i/$($dbs.Count)] $db  (started $(Get-Date -Format 'HH:mm'))" -ForegroundColor Cyan
        $t0 = Get-Date
        try { Invoke-DbBench -Database $db -Size $Size -Rounds $Rounds -Quick:$Quick }
        catch { Write-Host "!! $db stopped with an error: $_" -ForegroundColor Red }
        $mins = [math]::Round(((Get-Date) - $t0).TotalMinutes, 1)

        # find this run's folder and list rounds that failed or gave wrong answers
        $dir = Get-ChildItem (Join-Path $Root 'results') -Directory -Filter "${db}_${Size}_*" |
            Where-Object { $_.CreationTime -ge $t0.AddSeconds(-5) } | Sort-Object CreationTime | Select-Object -Last 1
        $status = 'no results'
        if ($dir -and (Test-Path "$($dir.FullName)\results.json")) {
            $j = Get-Content "$($dir.FullName)\results.json" -Raw -Encoding UTF8 | ConvertFrom-Json
            $bad = @($j.rounds.PSObject.Properties | ForEach-Object {
                    $r = $_.Value
                    if ($r.status -in 'error', 'skipped') { "$($_.Name)=$($r.status)" }
                    elseif ($_.Name -eq 'T4' -and $r.summary.accuracy -lt 1) { "T4=acc$($r.summary.accuracy)" }   # info only: T4 is scored by accuracy
                    elseif ($r.summary -and ($r.summary.all_correct -eq $false -or $r.summary.counts_ok -eq $false)) { "$($_.Name)=wrong" }
                })
            $serious = @($bad | Where-Object { $_ -notlike 'T4=acc*' })
            $status = if (-not $j.meta.finished) { 'not finished' } elseif ($serious.Count -eq 0) { (@('ok') + $bad) -join ' ' } else { $bad -join ' ' }
        }
        $report += [pscustomobject]@{ db = $db; minutes = $mins; status = $status; folder = $(if ($dir) { $dir.Name } else { '-' }) }
    }

    # 3) scoreboard (quick runs are not counted)
    if (-not $Quick) {
        Write-Host "`n>> Scoreboard ..." -ForegroundColor Cyan
        & "$PSScriptRoot\compare.ps1" -Size $Size
    }
}
finally {
    Write-Host "`n=== Summary (size $Size, total $([math]::Round(((Get-Date) - $allStart).TotalHours, 2)) h) ===" -ForegroundColor Green
    $report | Format-Table -AutoSize | Out-String | Write-Host
    $failed = @($report | Where-Object { $_.status -notlike 'ok*' })
    if ($failed.Count -gt 0) {
        Write-Host "Not ok: $($failed.db -join ', ')  - see results\<folder>\summary.md; redo only these with:" -ForegroundColor Yellow
        Write-Host "  .\run\run_all.ps1 -Size $Size -Only `"$($failed.db -join ',')`"" -ForegroundColor Yellow
    }
    if (-not $Quick) { Write-Host "Scoreboard: results\scoreboard_r2_$Size.md" }
    Write-Host "Log: results\run_all_${Size}_$stamp.log"
    Stop-Transcript | Out-Null
}

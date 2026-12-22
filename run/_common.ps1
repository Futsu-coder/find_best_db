# Shared functions for every run_*.ps1 script (do not run this file directly)
# Works on both Windows PowerShell 5.1 and PowerShell 7
# Use 'Continue' (not 'Stop'): in PowerShell 5.1 any docker output on stderr would stop the script,
# even when it is not an error. Failures are checked with $LASTEXITCODE and `throw` instead.
$ErrorActionPreference = 'Continue'
$Root = Split-Path $PSScriptRoot -Parent
$ComposeFile = Join-Path $Root 'docker\docker-compose.yml'
$EnvFile = Join-Path $Root 'docker\.env'

function Invoke-Compose {
    & docker compose -f $ComposeFile --env-file $EnvFile @args
}

# Settings for each DB: compose profile, services to start, path inside the container used to measure E1, volume to delete
$DbConfig = @{
    sqlite        = @{ Profile = $null;        Services = @();                        DuService = $null;        DuPath = $null;                          Volume = $null }
    duckdb        = @{ Profile = $null;        Services = @();                        DuService = $null;        DuPath = $null;                          Volume = $null }
    postgres      = @{ Profile = 'postgres';   Services = @('postgres');              DuService = 'postgres';   DuPath = '/var/lib/postgresql/data';     Volume = 'dbbench_pg_data' }
    supabase_rest = @{ Profile = 'postgres';   Services = @('postgres', 'postgrest'); DuService = 'postgres';   DuPath = '/var/lib/postgresql/data';     Volume = 'dbbench_pg_data' }
    clickhouse    = @{ Profile = 'clickhouse'; Services = @('clickhouse');            DuService = 'clickhouse'; DuPath = '/var/lib/clickhouse';          Volume = 'dbbench_ch_data' }
    opensearch    = @{ Profile = 'opensearch'; Services = @('opensearch');            DuService = 'opensearch'; DuPath = '/usr/share/opensearch/data';   Volume = 'dbbench_os_data' }
    qdrant        = @{ Profile = 'qdrant';     Services = @('qdrant');                DuService = 'qdrant';     DuPath = '/qdrant/storage';              Volume = 'dbbench_qdrant_data' }
    valkey        = @{ Profile = 'valkey';     Services = @('valkey');                DuService = 'valkey';     DuPath = '/data';                        Volume = 'dbbench_valkey_data' }
}

# Save a docker command's output (stdout + stderr) to a UTF-8 text file
# (in PowerShell 5.1, `*> file` writes UTF-16 and adds PowerShell error text to every stderr line)
function Save-Output {
    param([string]$Path, [scriptblock]$Command)
    & $Command 2>&1 | ForEach-Object { "$_" } | Set-Content -Path $Path -Encoding UTF8
}

function Assert-Docker {
    docker info --format '{{.ServerVersion}}' *> $null
    if ($LASTEXITCODE -ne 0) { throw 'Docker is not running - open Docker Desktop first.' }
}

function Assert-BenchImage {
    docker image inspect dbbench-runner:local *> $null
    if ($LASTEXITCODE -ne 0) {
        Write-Host '>> Building the bench image (first time only, takes a few minutes)...' -ForegroundColor Cyan
        Invoke-Compose build bench
        if ($LASTEXITCODE -ne 0) { throw 'Building the bench image failed' }
    }
}

# Memory profile per size. L is a separate competition with a bigger ceiling (8 GB) so every DB can finish it;
# S/M keep the original 6 GB. Every DB in the same size gets the same values. The variables are
# cleared for S/M so an earlier L run in the same terminal does not leak into the next run.
function Set-ResourceProfile {
    param([ValidateSet('S', 'M', 'L')][string]$Size)
    $names = 'BENCH_MEM', 'BENCH_PG_SHARED_BUFFERS', 'BENCH_PG_CACHE', 'BENCH_OS_HEAP', 'BENCH_VALKEY_MAXMEM', 'BENCH_DUCKDB_MEM', 'BENCH_LIMITS'
    if ($Size -eq 'L') {
        $env:BENCH_MEM = '8g'
        $env:BENCH_PG_SHARED_BUFFERS = '2GB'
        $env:BENCH_PG_CACHE = '5GB'
        $env:BENCH_OS_HEAP = '4g'
        $env:BENCH_VALKEY_MAXMEM = '7gb'
        $env:BENCH_DUCKDB_MEM = '5GB'
        $env:BENCH_LIMITS = '4 CPU / 8 GB per container (size L profile)'
        Write-Host '>> Size L profile: 4 CPU / 8 GB per container' -ForegroundColor Cyan
    }
    else {
        foreach ($n in $names) { Remove-Item "Env:$n" -ErrorAction SilentlyContinue }
    }
}

function Get-HostInfo {
    $cpu = (Get-CimInstance Win32_Processor | Select-Object -First 1).Name.Trim()
    $ram = [math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB, 1)
    $dv = (docker version --format '{{.Server.Version}}' 2>$null)
    return "$cpu | RAM $ram GB | Docker $dv"
}

function Invoke-DbBench {
    param(
        [Parameter(Mandatory)][string]$Database,
        [ValidateSet('S', 'M', 'L')][string]$Size = 'S',
        [string]$Rounds = '',
        [switch]$KeepData,
        [switch]$Quick,
        [string]$RunPrefix = ''   # folder name prefix; default = the DB name (baseline uses 'baseline')
    )
    $cfg = $DbConfig[$Database]
    if (-not $cfg) { throw "Unknown db: $Database" }

    Set-ResourceProfile -Size $Size
    Assert-Docker
    if (-not (Test-Path (Join-Path $Root "data\$Size\queries.json"))) {
        throw "Dataset $Size not found - run .\run\generate_data.ps1 -Size $Size first"
    }
    Assert-BenchImage

    $prefix = if ($RunPrefix) { $RunPrefix } else { $Database }
    $runId = "{0}_{1}_{2}" -f $prefix, $Size, (Get-Date).ToString('yyyyMMdd-HHmmss', [Globalization.CultureInfo]::InvariantCulture)
    if ($Quick) { $runId += '_quick' }
    $runDir = Join-Path $Root "results\$runId"
    New-Item -ItemType Directory -Force $runDir | Out-Null
    $bench = "dbrunner_$runId"
    $profileArgs = @()
    if ($cfg.Profile) { $profileArgs = @('--profile', $cfg.Profile) }

    Write-Host "=== $Database / size $Size  (run: $runId) ===" -ForegroundColor Green

    # Clean leftovers from the previous run so every run starts fresh
    if ($cfg.Services.Count -gt 0) {
        Invoke-Compose @profileArgs rm -fsv @($cfg.Services) *> $null
        if ($cfg.Volume) { docker volume rm -f $cfg.Volume *> $null }
    }

    $benchArgs = @('python', '-m', 'bench', 'run', '--db', $Database, '--size', $Size, '--run-id', $runId)
    if ($Rounds) { $benchArgs += @('--rounds', $Rounds) }

    $exitCode = 1
    try {
        $envArgs = @('-e', "HOST_INFO=$(Get-HostInfo)")
        if ($Quick) { $envArgs += @('-e', 'BENCH_QUICK=1') }
        Invoke-Compose run -d --name $bench @envArgs bench @benchArgs | Out-Null
        if ($LASTEXITCODE -ne 0) { throw 'Starting the bench container failed' }

        # 1) wait for the bench to be ready
        $deadline = (Get-Date).AddMinutes(15)
        while (-not (Test-Path "$runDir\bench_ready")) {
            if ((docker inspect -f '{{.State.Running}}' $bench 2>$null) -ne 'true') { break }
            if ((Get-Date) -gt $deadline) { throw 'The bench took too long to get ready' }
            Start-Sleep -Milliseconds 200
        }

        # 2) send the start signal + start the DB (E3 is timed from here)
        Set-Content -Path "$runDir\started_at" -Value ([DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds())
        if ($cfg.Services.Count -gt 0) {
            Invoke-Compose @profileArgs up -d @($cfg.Services) | Out-Null
        }

        # 3) supervise: print progress, sample docker stats (E2), answer du requests (E1)
        $shown = 0
        $statsFile = "$runDir\docker_stats.jsonl"
        while ((docker inspect -f '{{.State.Running}}' $bench 2>$null) -eq 'true') {
            if (Test-Path "$runDir\progress.log") {
                $lines = @(Get-Content "$runDir\progress.log")
                if ($lines.Count -gt $shown) { $lines[$shown..($lines.Count - 1)] | ForEach-Object { Write-Host $_ }; $shown = $lines.Count }
            }
            if ((Test-Path "$runDir\du_request") -and $cfg.DuService) {
                Remove-Item "$runDir\du_request" -Force
                $bytes = $null
                try {
                    $du = Invoke-Compose @profileArgs exec -T $cfg.DuService du -sb $cfg.DuPath 2>$null
                    $bytes = [int64](($du | Select-Object -Last 1) -split '\s+')[0]
                }
                catch { Write-Host "!! measuring disk size (du) failed: $_" -ForegroundColor Yellow }
                Set-Content -Path "$runDir\du_result.json" -Value (@{ bytes = $bytes } | ConvertTo-Json -Compress)
            }
            $phase = if (Test-Path "$runDir\phase.txt") { ([string](Get-Content "$runDir\phase.txt" -Raw -ErrorAction SilentlyContinue)).Trim() } else { '' }
            $ids = @($bench)
            if ($cfg.Services.Count -gt 0) { $ids += @(Invoke-Compose @profileArgs ps -q @($cfg.Services)) }
            $raw = docker stats --no-stream --format '{{json .}}' @ids 2>$null
            if ($raw) {
                $stats = @($raw | ForEach-Object { $_ | ConvertFrom-Json })
                $line = [ordered]@{ t = (Get-Date -Format o); phase = $phase; stats = $stats } | ConvertTo-Json -Compress -Depth 5
                Add-Content -Path $statsFile -Value $line
            }
            Start-Sleep -Milliseconds 500
        }
        if (Test-Path "$runDir\progress.log") {
            $lines = @(Get-Content "$runDir\progress.log")
            if ($lines.Count -gt $shown) { $lines[$shown..($lines.Count - 1)] | ForEach-Object { Write-Host $_ } }
        }
        $exitCode = [int](docker inspect -f '{{.State.ExitCode}}' $bench)
        if ($exitCode -ne 0) {
            Write-Host "!! bench exited with code $exitCode - last 40 log lines:" -ForegroundColor Red
            docker logs --tail 40 $bench
        }
    }
    finally {
        Save-Output "$runDir\bench_console.log" { docker logs $bench }
        docker rm -f $bench *> $null
        if ($cfg.Services.Count -gt 0) {
            Save-Output "$runDir\db_console.log" { Invoke-Compose @profileArgs logs --no-color @($cfg.Services) }
            Invoke-Compose @profileArgs rm -fsv @($cfg.Services) *> $null
            if ($cfg.Volume -and -not $KeepData) { docker volume rm -f $cfg.Volume *> $null }
        }
        elseif (-not $KeepData) {
            Invoke-Compose run --rm bench sh -c 'rm -f /dbdata/*' *> $null
        }
        foreach ($f in 'bench_ready', 'started_at', 'phase.txt', 'du_request', 'du_result.json') {
            Remove-Item "$runDir\$f" -Force -ErrorAction SilentlyContinue
        }
    }

    # 4) build summary.md (adds E2 from docker stats)
    if (Test-Path "$runDir\results.json") {
        Invoke-Compose run --rm bench python -m bench summarize --run-id $runId | Out-Null
        Write-Host ''
        Get-Content "$runDir\summary.md" | ForEach-Object { Write-Host $_ }
        Write-Host ''
        Write-Host "Results saved to: results\$runId\summary.md" -ForegroundColor Green
    }
    else {
        Write-Host "!! no results.json - see results\$runId\bench_console.log" -ForegroundColor Red
    }
}

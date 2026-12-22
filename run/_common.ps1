# Shared functions for every run_*.ps1 script of round 2 (do not run this file directly)
# Works on both Windows PowerShell 5.1 and PowerShell 7
# Use 'Continue' (not 'Stop'): in PowerShell 5.1 any docker output on stderr would stop the script,
# even when it is not an error. Failures are checked with $LASTEXITCODE and `throw` instead.
$ErrorActionPreference = 'Continue'
$Root = Split-Path $PSScriptRoot -Parent
$ComposeFile = Join-Path $Root 'docker\docker-compose.yml'
$EnvFile = Join-Path $Root 'docker\.env'
$BenchRound = '2'     # must match LABEL bench.round in docker\bench.Dockerfile

function Invoke-Compose {
    & docker compose -f $ComposeFile --env-file $EnvFile @args
}

# Settings for each DB: compose profile/service, Docker volume, folders inside the volume measured for T10
# (T10 runs `du` in a small alpine container on the volume, because some DB images have no shell or du)
$DbConfig = @{
    clickhouse  = @{ Service = 'clickhouse';  Volume = 'dbbench_ch_data'; DuPaths = @('.') }
    opensearch  = @{ Service = 'opensearch';  Volume = 'dbbench_os_data'; DuPaths = @('.') }
    greptimedb  = @{ Service = 'greptimedb';  Volume = 'dbbench_gt_data'; DuPaths = @('.') }
    # the OpenObserve volume also holds 57 MB of GeoIP files that are not data: measure only data + WAL + metadata
    openobserve = @{ Service = 'openobserve'; Volume = 'dbbench_zo_data'; DuPaths = @('stream', 'wal', 'db') }
}
$DbOrder = 'clickhouse', 'opensearch', 'greptimedb', 'openobserve'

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

# (Re)build the bench image when it is missing or still the round-1 image
function Assert-BenchImage {
    $label = docker image inspect -f '{{ index .Config.Labels "bench.round" }}' dbbench-runner:local 2>$null
    if ($LASTEXITCODE -ne 0 -or "$label".Trim() -ne $BenchRound) {
        Write-Host '>> Building the bench image (takes a few minutes the first time)...' -ForegroundColor Cyan
        Invoke-Compose build bench
        if ($LASTEXITCODE -ne 0) { throw 'Building the bench image failed' }
    }
}

# Pull the DB image once, before anything is timed (T12 must not include a download)
function Assert-DbImage {
    param([string]$Service)
    $name = (Get-Content $EnvFile | Where-Object { $_ -match "^$($Service.ToUpper())_IMAGE=" }) -replace '^[^=]+=', ''
    if (-not $name) { throw "No ${Service} image in docker\.env" }
    docker image inspect $name *> $null
    if ($LASTEXITCODE -ne 0) {
        Write-Host ">> Downloading $name (first time only)..." -ForegroundColor Cyan
        docker pull $name
        if ($LASTEXITCODE -ne 0) { throw "Downloading $name failed" }
    }
    docker image inspect alpine:latest *> $null
    if ($LASTEXITCODE -ne 0) { docker pull alpine:latest | Out-Null }
}

# Memory profile per size. L gets a bigger ceiling (8 GB) so every DB can finish it; S/M keep 6 GB.
# Every DB in the same size gets the same values. The variables are cleared for S/M so an earlier
# L run in the same terminal does not leak into the next run.
function Set-ResourceProfile {
    param([ValidateSet('S', 'M', 'L')][string]$Size)
    $names = 'BENCH_MEM', 'BENCH_OS_HEAP', 'BENCH_ZO_CACHE_MB', 'BENCH_PREPARE_MEM', 'BENCH_LIMITS'
    if ($Size -eq 'L') {
        $env:BENCH_MEM = '8g'
        $env:BENCH_OS_HEAP = '4g'
        $env:BENCH_ZO_CACHE_MB = '3072'
        $env:BENCH_PREPARE_MEM = '5GB'
        $env:BENCH_LIMITS = '4 CPU / 8 GB per container (size L profile)'
        Write-Host '>> Size L profile: 4 CPU / 8 GB per container' -ForegroundColor Cyan
    }
    else {
        foreach ($n in $names) { Remove-Item "Env:$n" -ErrorAction SilentlyContinue }
    }
}

function Get-HostInfo {
    try {
        $cpu = (Get-CimInstance Win32_Processor | Select-Object -First 1).Name.Trim()
        $ram = [math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB, 1)
    }
    catch { $cpu = 'unknown CPU'; $ram = '?' }
    $dv = (docker version --format '{{.Server.Version}}' 2>$null)
    return "$cpu | RAM $ram GB | Docker $dv"
}

# Disk space the DB really uses, in bytes, measured with du in an alpine container (read-only mount of the volume).
# Uses blocks actually allocated (du -sk), not apparent size (du -b): OpenObserve pre-allocates sparse WAL files
# that look like hundreds of MB but use almost no disk.
function Measure-VolumeBytes {
    param($Cfg)
    $paths = @($Cfg.DuPaths | ForEach-Object { "/v/$_" })
    $out = docker run --rm -v "$($Cfg.Volume):/v:ro" alpine:latest du -sk @paths 2>$null
    if ($LASTEXITCODE -ne 0 -or -not $out) { return $null }
    $sum = [int64]0
    foreach ($line in @($out)) { $sum += [int64](($line -split '\s+')[0]) * 1024 }
    return $sum
}

function Invoke-DbBench {
    param(
        [Parameter(Mandatory)][string]$Database,
        [ValidateSet('S', 'M', 'L')][string]$Size = 'S',
        [string]$Rounds = '',
        [switch]$KeepData,
        [switch]$Quick
    )
    $cfg = $DbConfig[$Database]
    if (-not $cfg) { throw "Unknown db: $Database  (choose from: $($DbOrder -join ', '))" }

    Set-ResourceProfile -Size $Size
    Assert-Docker
    if (-not (Test-Path (Join-Path $Root "data\telemetry\$Size\queries.json"))) {
        throw "Dataset $Size not found - run .\run\prepare_data.ps1 -Size $Size first"
    }
    Assert-BenchImage
    Assert-DbImage -Service $cfg.Service

    $runId = "{0}_{1}_{2}" -f $Database, $Size, (Get-Date).ToString('yyyyMMdd-HHmmss', [Globalization.CultureInfo]::InvariantCulture)
    if ($Quick) { $runId += '_quick' }
    $runDir = Join-Path $Root "results\$runId"
    New-Item -ItemType Directory -Force $runDir | Out-Null
    $bench = "dbrunner_$runId"
    $profileArgs = @('--profile', $Database)

    Write-Host "=== $Database / size $Size  (run: $runId) ===" -ForegroundColor Green

    # Clean leftovers from the previous run so every run starts with an empty DB
    Invoke-Compose @profileArgs rm -fsv $cfg.Service *> $null
    docker volume rm -f $cfg.Volume *> $null

    $benchArgs = @('python', '-m', 'bench', 'run', '--db', $Database, '--size', $Size, '--run-id', $runId)
    if ($Rounds) { $benchArgs += @('--rounds', $Rounds) }

    $exitCode = 1
    try {
        $envArgs = @('-e', "HOST_INFO=$(Get-HostInfo)")
        if ($Quick) { $envArgs += @('-e', 'BENCH_QUICK=1') }
        Invoke-Compose run -d --name $bench @envArgs bench @benchArgs | Out-Null
        if ($LASTEXITCODE -ne 0) { throw 'Starting the bench container failed' }

        # 1) wait for the bench to be ready (it first copies the dataset into the container)
        $deadline = (Get-Date).AddMinutes(30)
        while (-not (Test-Path "$runDir\bench_ready")) {
            if ((docker inspect -f '{{.State.Running}}' $bench 2>$null) -ne 'true') { break }
            if ((Get-Date) -gt $deadline) { throw 'The bench took too long to get ready' }
            Start-Sleep -Milliseconds 200
        }

        # 2) send the start signal + start the DB (T12 is timed from here)
        Set-Content -Path "$runDir\started_at" -Value ([DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds())
        Invoke-Compose @profileArgs up -d $cfg.Service | Out-Null

        # 3) supervise: print progress, sample docker stats (T11), answer du requests (T10)
        $shown = 0
        $statsFile = "$runDir\docker_stats.jsonl"
        while ((docker inspect -f '{{.State.Running}}' $bench 2>$null) -eq 'true') {
            if (Test-Path "$runDir\progress.log") {
                $lines = @(Get-Content "$runDir\progress.log")
                if ($lines.Count -gt $shown) { $lines[$shown..($lines.Count - 1)] | ForEach-Object { Write-Host $_ }; $shown = $lines.Count }
            }
            if (Test-Path "$runDir\du_request") {
                Remove-Item "$runDir\du_request" -Force
                $bytes = Measure-VolumeBytes -Cfg $cfg
                if ($null -eq $bytes) { Write-Host '!! measuring disk size (du) failed' -ForegroundColor Yellow }
                Set-Content -Path "$runDir\du_result.json" -Value (@{ bytes = $bytes } | ConvertTo-Json -Compress)
            }
            $phase = if (Test-Path "$runDir\phase.txt") { ([string](Get-Content "$runDir\phase.txt" -Raw -ErrorAction SilentlyContinue)).Trim() } else { '' }
            $ids = @($bench) + @(Invoke-Compose @profileArgs ps -q $cfg.Service)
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
        Save-Output "$runDir\db_console.log" { Invoke-Compose @profileArgs logs --no-color $cfg.Service }
        Invoke-Compose @profileArgs rm -fsv $cfg.Service *> $null
        if (-not $KeepData) { docker volume rm -f $cfg.Volume *> $null }
        foreach ($f in 'bench_ready', 'started_at', 'phase.txt', 'du_request', 'du_result.json') {
            Remove-Item "$runDir\$f" -Force -ErrorAction SilentlyContinue
        }
    }

    # 4) build summary.md (adds T11 from docker stats)
    if (Test-Path "$runDir\results.json") {
        Invoke-Compose run --rm bench python -m bench summarize --run-id $runId | Out-Null
        Write-Host ''
        Get-Content "$runDir\summary.md" -Encoding UTF8 | ForEach-Object { Write-Host $_ }
        Write-Host ''
        Write-Host "Results saved to: results\$runId\summary.md" -ForegroundColor Green
    }
    else {
        Write-Host "!! no results.json - see results\$runId\bench_console.log" -ForegroundColor Red
    }
}

# Prepare the round-2 datasets (everything runs inside the bench container; only Docker is needed)
#   1) convert RCAEval RE2 (data\raw\rcaeval\extracted\RE2-SS, RE2-OB) -> data\telemetry\converted\   (first time only)
#   2) cut size S / M / L + compute the questions and their answers  -> data\telemetry\<size>\
# Example:  .\run\prepare_data.ps1 -Size S
#           .\run\prepare_data.ps1 -Size S,M,L
#           .\run\prepare_data.ps1 -Size M -Reconvert     (convert the raw data again, e.g. after changing the converter)
param(
    [ValidateSet('S', 'M', 'L')][string[]]$Size = @('S'),
    [switch]$Reconvert
)
. "$PSScriptRoot\_common.ps1"

Assert-Docker
Assert-BenchImage

$raw = Join-Path $Root 'data\raw\rcaeval\extracted'
$converted = Join-Path $Root 'data\telemetry\converted'
$systems = @{ ss = 'sock-shop'; ob = 'online-boutique' }
$missing = @($systems.Values | Where-Object { -not (Test-Path (Join-Path $converted "$_\manifest.json")) })
$rebuild = $false

if ($Reconvert -or $missing.Count -gt 0) {
    foreach ($d in 'RE2-SS', 'RE2-OB') {
        if (-not (Test-Path (Join-Path $raw $d))) {
            throw "Not found: data\raw\rcaeval\extracted\$d - download and extract RCAEval first (roadmap-telemetry.md section 3.6)"
        }
    }
    Write-Host '>> Step 1/2: converting RCAEval RE2-SS + RE2-OB (takes a long time, one-off) ...' -ForegroundColor Cyan
    $t0 = Get-Date
    Invoke-Compose run --rm bench python -I tools/telemetry/convert_rcaeval.py --system ss --system ob `
        --raw /data/raw/rcaeval/extracted --out /data/telemetry/converted
    if ($LASTEXITCODE -ne 0) { throw 'Converting the raw data failed - see the messages above' }
    Write-Host (">> converted in {0:N0} min" -f ((Get-Date) - $t0).TotalMinutes) -ForegroundColor Green
    $rebuild = $true
}
else {
    Write-Host '>> Step 1/2: converted data already exists (use -Reconvert to convert again)' -ForegroundColor Cyan
}

foreach ($s in $Size) {
    Set-ResourceProfile -Size $s
    Write-Host ">> Step 2/2: building dataset $s ..." -ForegroundColor Cyan
    $a = @('python', '-m', 'bench', 'prepare', '--size', $s)
    if ($rebuild) { $a += '--rebuild'; $rebuild = $false }   # sort the new converted data once
    $t0 = Get-Date
    Invoke-Compose run --rm bench @a
    if ($LASTEXITCODE -ne 0) { throw "Building dataset $s failed - see the messages above" }
    Write-Host (">> dataset $s ready in {0:N0} min: data\telemetry\$s\" -f ((Get-Date) - $t0).TotalMinutes) -ForegroundColor Green
}
Set-ResourceProfile -Size S   # clear any L variables

# Create the dataset in data\<Size>\
# Examples:
#   .\run\generate_data.ps1 -Size S                                   (all synthetic data)
#   .\run\generate_data.ps1 -Size M -AmazonFile data\raw\meta_X.jsonl (products from Amazon Reviews 2023)
#   .\run\generate_data.ps1 -Size S -FakeEmbeddings                   (random vectors - for testing the code only)
param(
    [ValidateSet('S', 'M', 'L')][string]$Size = 'S',
    [string]$AmazonFile = '',
    [switch]$FakeEmbeddings
)
. "$PSScriptRoot\_common.ps1"
Set-ResourceProfile -Size $Size
Assert-Docker
Assert-BenchImage

$benchArgs = @('python', '-m', 'bench', 'generate', '--size', $Size)
if ($AmazonFile) {
    if (-not (Test-Path $AmazonFile)) { throw "File not found: $AmazonFile" }
    $full = (Resolve-Path $AmazonFile).Path
    $dataRoot = (Resolve-Path (Join-Path $Root 'data')).Path
    if (-not $full.StartsWith($dataRoot, [StringComparison]::OrdinalIgnoreCase)) {
        throw "Put the Amazon file inside the data\ folder (for example data\raw\)"
    }
    $inContainer = '/data' + $full.Substring($dataRoot.Length).Replace('\', '/')
    $benchArgs += @('--products', 'amazon', '--amazon-file', $inContainer)
}
if ($FakeEmbeddings) { $benchArgs += '--fake-embeddings' }

Invoke-Compose run --rm bench @benchArgs
if ($LASTEXITCODE -eq 0) { Write-Host "Dataset $Size is ready at data\$Size\" -ForegroundColor Green }

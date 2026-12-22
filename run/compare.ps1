# Build the round-2 scoreboard from each DB's latest run -> results\scoreboard_r2_<size>.md
# Example:  .\run\compare.ps1          (every size)
#           .\run\compare.ps1 -Size M
param([ValidateSet('S', 'M', 'L')][string]$Size = '')
. "$PSScriptRoot\_common.ps1"
Assert-Docker
Assert-BenchImage
$a = @('python', '-m', 'bench', 'compare')
if ($Size) { $a += @('--size', $Size) }
Set-ResourceProfile -Size $(if ($Size) { $Size } else { 'S' })   # clear any leftover L variables
Invoke-Compose run --rm bench @a

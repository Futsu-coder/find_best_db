# Run every round for qdrant, then save the results to results\qdrant_<size>_<time>\summary.md
# Example:  .\run\run_qdrant.ps1 -Size S
#           .\run\run_qdrant.ps1 -Size M -Rounds "B1,B2"   (only some rounds)
#           .\run\run_qdrant.ps1 -Size S -Quick           (quick system test, not counted in the scoreboard)
param(
    [ValidateSet('S', 'M', 'L')][string]$Size = 'S',
    [string]$Rounds = '',
    [switch]$KeepData,
    [switch]$Quick
)
. "$PSScriptRoot\_common.ps1"
Invoke-DbBench -Database qdrant -Size $Size -Rounds $Rounds -KeepData:$KeepData -Quick:$Quick

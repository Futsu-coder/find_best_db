# Run every round of round 2 (T1-T13) for openobserve, then save the results to results\openobserve_<size>_<time>\summary.md
# Example:  .\run\run_openobserve.ps1 -Size S -Quick           (quick system test, not counted in the scoreboard)
#           .\run\run_openobserve.ps1 -Size M
#           .\run\run_openobserve.ps1 -Size M -Rounds "T3,T4"  (only some rounds; T1 is added automatically)
param(
    [ValidateSet('S', 'M', 'L')][string]$Size = 'S',
    [string]$Rounds = '',
    [switch]$KeepData,
    [switch]$Quick
)
. "$PSScriptRoot\_common.ps1"
Invoke-DbBench -Database openobserve -Size $Size -Rounds $Rounds -KeepData:$KeepData -Quick:$Quick

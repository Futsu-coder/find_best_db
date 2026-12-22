# Run every round for supabase_rest, then save the results to results\supabase_rest_<size>_<time>\summary.md
# Example:  .\run\run_supabase_rest.ps1 -Size S
#           .\run\run_supabase_rest.ps1 -Size M -Rounds "B1,B2"   (only some rounds)
#           .\run\run_supabase_rest.ps1 -Size S -Quick           (quick system test, not counted in the scoreboard)
param(
    [ValidateSet('S', 'M', 'L')][string]$Size = 'S',
    [string]$Rounds = '',
    [switch]$KeepData,
    [switch]$Quick
)
. "$PSScriptRoot\_common.ps1"
Invoke-DbBench -Database supabase_rest -Size $Size -Rounds $Rounds -KeepData:$KeepData -Quick:$Quick

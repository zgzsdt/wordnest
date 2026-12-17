# Register a daily Windows Scheduled Task that runs tools\backup_db.ps1
#   pwsh -File tools\install_backup_task.ps1 -Check    # dry run: print what would be registered
#   pwsh -File tools\install_backup_task.ps1           # register, daily 03:30, keep 7 copies
#   pwsh -File tools\install_backup_task.ps1 -Remove   # delete the task
param(
    [string]$Root = (Split-Path -Parent $PSScriptRoot),
    [string]$Time = '03:30',
    [int]$Keep = 7,
    [switch]$Remove,
    [switch]$Check
)

$ErrorActionPreference = 'Stop'
$taskName = 'WordNestDbBackup'

if ($Remove) {
    if (Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue) {
        Unregister-ScheduledTask -TaskName $taskName -Confirm:$false
        Write-Output "removed task: $taskName"
    } else {
        Write-Output "task not found: $taskName"
    }
    return
}

$script = Join-Path $Root 'tools\backup_db.ps1'
$db     = Join-Path $Root 'words.db'
if (-not (Test-Path -LiteralPath $script)) { throw "script not found: $script" }
if (-not (Test-Path -LiteralPath $db))     { throw "database not found: $db" }

# Pick a PowerShell that exists for the *scheduled* task. Do not use Get-Command:
# it may resolve to a bundled/portable pwsh that only exists inside this session.
$cands = @(
    (Join-Path $env:ProgramFiles 'PowerShell\7\pwsh.exe'),
    (Join-Path $env:ProgramFiles 'PowerShell\7-preview\pwsh.exe'),
    "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"
)
$pwsh = $cands | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
if (-not $pwsh) { throw "no PowerShell interpreter found (tried: $($cands -join '; '))" }
$arg = '-NoProfile -ExecutionPolicy Bypass -File "{0}" -Keep {1}' -f $script, $Keep

$action  = New-ScheduledTaskAction -Execute $pwsh -Argument $arg -WorkingDirectory $Root
$trigger = New-ScheduledTaskTrigger -Daily -At $Time
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew

if ($Check) {
    Write-Output ("task   : {0}" -f $taskName)
    Write-Output ("exe    : {0}" -f $pwsh)
    Write-Output ("args   : {0}" -f $arg)
    Write-Output ("daily  : {0}, start when available, keep {1} copies" -f $Time, $Keep)
    return
}

Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger `
    -Settings $settings -Description 'WordNest daily SQLite backup (VACUUM INTO)' -Force | Out-Null
Write-Output ("registered: {0} (daily {1}, keep {2})" -f $taskName, $Time, $Keep)

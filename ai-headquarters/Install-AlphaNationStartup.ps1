#requires -Version 5.1
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$StartupScript = Join-Path $Root "Start-AlphaNationAutomation.ps1"
if (-not (Test-Path -LiteralPath $StartupScript)) { throw "Startup supervisor not found: $StartupScript" }

$TaskName = "AlphaNation AI HQ Automation"
$PowerShell = Join-Path $PSHOME "powershell.exe"
$Arguments = '-NoProfile -NonInteractive -ExecutionPolicy Bypass -WindowStyle Hidden -File "' + $StartupScript + '"'
$Action = New-ScheduledTaskAction -Execute $PowerShell -Argument $Arguments
$CurrentUser = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$Trigger = New-ScheduledTaskTrigger -AtLogOn -User $CurrentUser
$Principal = New-ScheduledTaskPrincipal -UserId $CurrentUser -LogonType Interactive -RunLevel Limited
$Settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 2) -ExecutionTimeLimit (New-TimeSpan -Days 0)
Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger -Principal $Principal -Settings $Settings -Description "Starts Alpha Nation local AI bridge and scheduled customer-acquisition automation after user logon." -Force | Out-Null
Write-Output "Installed scheduled task: $TaskName"
Write-Output "It starts at the current Windows user's logon. The laptop must be awake and connected for local AI jobs to run."
Write-Output "Startup log: $(Join-Path (Join-Path $Root 'data\logs') 'startup.log')"
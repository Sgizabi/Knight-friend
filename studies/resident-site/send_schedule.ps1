# When the page is told about the second resident, on this computer (Windows). Keeper's use.
#
#   powershell -ExecutionPolicy Bypass -File studies\resident-site\send_schedule.ps1 install -Pythonw PATH\pythonw.exe   # switched off
#   ... on | off | status | remove
#
# install copies the last COMMITTED send.py and feed.py into a folder of their own. Every five minutes they look whether there is
# anything new to tell. Switching this on doesn't put him on the page: that takes "send.py show", by hand.
param([ValidateSet('install', 'on', 'off', 'status', 'remove')][string]$Do = 'status', [string]$Pythonw,
    [string]$Code = (Join-Path $env:USERPROFILE 'knight-second-site\code'), [string]$Name = 'Second resident page')
$ErrorActionPreference = 'Stop'
$task = Get-ScheduledTask -TaskName $Name -ErrorAction SilentlyContinue
if ($Do -eq 'install') {
    if (-not $Pythonw -or -not (Test-Path $Pythonw)) { throw 'Say where pythonw.exe is: -Pythonw PATH' }
    $top = Split-Path (Split-Path $PSScriptRoot)
    $commit = "$(git -C $top rev-parse HEAD)".Trim()
    if ($LASTEXITCODE) { throw 'Run this from the project.' }
    $copy = Join-Path $Code $commit.Substring(0, 12)
    if (Test-Path $copy) { Remove-Item $copy -Recurse }
    New-Item -ItemType Directory -Force $copy | Out-Null
    git -C $top archive --format=zip -o "$copy.zip" $commit studies/resident-site/send.py studies/resident-site/feed.py
    if ($LASTEXITCODE) { throw 'git archive failed' }
    Expand-Archive "$copy.zip" $copy -Force
    Remove-Item "$copy.zip"
    $here = Join-Path $copy 'studies\resident-site'
    if (-not (Test-Path "$here\send.py") -or -not (Test-Path "$here\feed.py")) { throw 'The copy came out incomplete.' }
    $action = New-ScheduledTaskAction -Execute $Pythonw -WorkingDirectory $here -Argument "-X utf8 `"$here\send.py`" --log"
    $trigger = New-ScheduledTaskTrigger -Once -At (Get-Date).Date.AddMinutes(4) -RepetitionInterval (New-TimeSpan -Minutes 5)
    $settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 15) `
        -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
    $settings.Enabled = [bool]($task -and $task.State -ne 'Disabled')      # (a new schedule starts switched off)
    Register-ScheduledTask -TaskName $Name -Action $action -Trigger $trigger -Settings $settings -Force `
        -Description 'Tells the keep page what the second resident is doing, while this computer is on.' | Out-Null
}
elseif (-not $task) { 'No schedule here yet.'; return }
elseif ($Do -eq 'on') { Enable-ScheduledTask -TaskName $Name | Out-Null }
elseif ($Do -eq 'off') { Disable-ScheduledTask -TaskName $Name | Out-Null }
elseif ($Do -eq 'remove') { Unregister-ScheduledTask -TaskName $Name -Confirm:$false; 'Removed.'; return }
$task = Get-ScheduledTask -TaskName $Name
"$Name`: $($task.State)"
$task.Actions[0].Arguments

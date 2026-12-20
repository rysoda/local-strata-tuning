$ErrorActionPreference='Stop'
Set-Location (Split-Path $PSScriptRoot)
$vision='C:\ai\Mistral\p100-20261220-101306\vision'
$py=(Get-Command python.exe).Source
if((Test-Path state/single.json) -or (Test-Path state/STOP) -or (Get-Content state/queue-state.json -Raw|ConvertFrom-Json).phase -ne 'complete'){throw 'Not a clean follow-up'}
$prior=Get-Content state/session.log -Raw
if($prior -notmatch 'Restoring original LAN server PID (\d+)' -or !$prior.Contains('Original LAN healthy')){throw 'No verified restoration'}
$gateway=[int]$Matches[1]
$g=Get-CimInstance Win32_Process -Filter "ProcessId=$gateway"
$backend=(Get-NetTCPConnection -LocalPort 18123 -State Listen).OwningProcess
$e=Get-CimInstance Win32_Process -Filter "ProcessId=$backend"
if($g.CommandLine -notmatch 'launch_lan\.py' -or $e.ParentProcessId -ne $gateway -or $e.ExecutablePath -ne "$vision\build-sm60-vision\strata-nemochonk.exe"){throw 'Unexpected process ownership'}
foreach($l in Get-NetTCPConnection -LocalPort 8080 -State Listen){if($l.OwningProcess -ne $gateway){throw 'Other listener'}}
$a=(Invoke-RestMethod http://127.0.0.1:18123/v1/status -TimeoutSec 4).activity
if($a.in_flight -ne 0 -or $a.requests -gt 0){throw 'User has resumed serving; leave running'}
Stop-Process -Id $gateway
try {
 if((Invoke-RestMethod http://127.0.0.1:18123/v1/status -TimeoutSec 4).activity.in_flight -ne 0){throw 'Backend busy'}
 Stop-Process -Id $backend
 Start-Sleep 6
 & $py -u scripts/single.py
 if($LASTEXITCODE){throw 'Review single log'}
} finally {
 Start-Sleep 6
 if(!(Get-NetTCPConnection -LocalPort 8080,18122,18123 -State Listen -ErrorAction SilentlyContinue)){
  $proc=Start-Process -FilePath $py -ArgumentList '-u launch_lan.py' -WorkingDirectory $vision -PassThru
  "Restoring original LAN server PID $($proc.Id)"
  for($i=0;$i -lt 100;$i++){
   if($proc.HasExited){throw 'LAN launcher exited'}
   try{$h=Invoke-RestMethod http://127.0.0.1:8080/health -TimeoutSec 3; if($h.max_ctx -eq 262144){'Original LAN healthy';break}}catch{}
   Start-Sleep 3
  }
 }
}

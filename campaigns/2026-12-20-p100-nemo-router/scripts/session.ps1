$ErrorActionPreference='Stop'
Set-Location (Split-Path $PSScriptRoot)
$vision='C:\ai\Mistral\p100-20261220-101306\vision'
$py=(Get-Command python.exe).Source
$g=Get-CimInstance Win32_Process -Filter 'ProcessId=11848'
$e=Get-CimInstance Win32_Process -Filter 'ProcessId=12716'
if($g.CommandLine -notmatch 'launch_lan\.py' -or $e.ParentProcessId -ne 11848 -or $e.ExecutablePath -ne "$vision\build-sm60-vision\strata-nemochonk.exe"){throw 'Unexpected process ownership'}
foreach($l in Get-NetTCPConnection -LocalPort 8080,18123 -State Listen){if($l.OwningProcess -notin 11848,12716){throw 'Other listener'}}
if((Get-Content state/queue-state.json -Raw|ConvertFrom-Json).phase -ne 'planned'){throw 'Not a fresh campaign'}
if((Invoke-RestMethod http://127.0.0.1:18123/v1/status -TimeoutSec 4).activity.in_flight -ne 0){throw 'Server in use'}
Stop-Process -Id 11848
try {
 if((Invoke-RestMethod http://127.0.0.1:18123/v1/status -TimeoutSec 4).activity.in_flight -ne 0){throw 'Backend busy'}
 Stop-Process -Id 12716
 Start-Sleep 6
 & $py -u scripts/probe.py
 if($LASTEXITCODE){throw 'Review probe log'}
} finally {
 Start-Sleep 5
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

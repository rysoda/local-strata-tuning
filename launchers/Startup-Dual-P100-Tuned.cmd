@echo off
setlocal
rem Native Strata launch: same default as typing `strata launch` in PowerShell.
rem Preset: Dual P100 Tuned 256K; LAN + usual key + existing projection.
rem No separate server or dashboard wrapper; native launch owns both.
if /I "%~1"=="--check" goto check
timeout /t 30 /nobreak >nul
start "Strata - Dual P100 tuned" powershell.exe -NoExit -Command ". (Join-Path $env:LOCALAPPDATA 'Strata\tuning\Strata-Default.ps1'); strata launch"
exit /b
:check
powershell.exe -NoProfile -Command ". (Join-Path $env:LOCALAPPDATA 'Strata\tuning\Strata-Default.ps1'); strata launch --plan"
exit /b %errorlevel%

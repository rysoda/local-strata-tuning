@echo off
setlocal
title Strata - Dual P100 engine 0.1.67 - 256K
rem Scientific recommendation: localhost, full experts, no projection.
rem Normal LAN serving uses `strata launch` in PowerShell instead.
"%LOCALAPPDATA%\Strata\components\control\0.1.68\python\python.exe" "%~dp0..\tools\launch.py" 2026-11-25-dual-p100-engine-0167 %*
if errorlevel 1 pause

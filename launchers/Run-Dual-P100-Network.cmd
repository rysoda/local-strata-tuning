@echo off
setlocal
title Strata - Dual P100 - Network + experimental projection - 256K
"%LOCALAPPDATA%\Strata\components\control\0.1.57\python\python.exe" "%~dp0..\campaigns\2026-11-13-dual-p100-decode-tuning\scripts\launch_network.py" %*
if errorlevel 1 pause

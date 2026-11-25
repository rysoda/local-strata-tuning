@echo off
setlocal
title Strata - Live dashboard
"%LOCALAPPDATA%\Strata\components\control\0.1.57\python\python.exe" "%~dp0..\campaigns\2026-11-13-dual-p100-decode-tuning\scripts\monitor.py" %*
if errorlevel 1 pause

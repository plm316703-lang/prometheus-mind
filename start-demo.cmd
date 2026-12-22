@echo off
rem Double-click: start API and web with demo records (see start.ps1)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start.ps1" -Demo %*
if errorlevel 1 pause

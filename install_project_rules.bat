@echo off
setlocal
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install_project_rules.ps1"
echo.
echo Press any key to exit.
pause >nul

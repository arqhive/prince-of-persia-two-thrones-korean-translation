@echo off
setlocal
where pwsh.exe >nul 2>nul
if errorlevel 1 (
    echo PowerShell 7.3 or later is required. https://aka.ms/powershell
    pause
    exit /b 1
)
pwsh.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0patch.ps1" %*
if errorlevel 1 (
    pause
    exit /b 1
)
pause

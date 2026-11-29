@echo off
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup-windows.ps1" -InstallDependencies
if errorlevel 1 (
    echo Installation failed. Review the message above.
    pause
    exit /b 1
)
echo Installation complete. Start ClipFactory from your desktop.
pause

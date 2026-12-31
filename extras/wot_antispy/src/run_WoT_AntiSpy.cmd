@echo off
setlocal EnableExtensions

set "SCRIPT_PATH=%~dp0WoT_AntiSpy.ps1"
set "REQ_ACTION=%~1"
set "NEED_ADMIN=1"

if /I "%REQ_ACTION%"=="Status" set "NEED_ADMIN=0"
if /I "%REQ_ACTION%"=="LaunchGame" set "NEED_ADMIN=0"

if not exist "%SCRIPT_PATH%" (
    echo [ERROR] PowerShell script not found: "%SCRIPT_PATH%"
    pause
    exit /b 1
)

if "%NEED_ADMIN%"=="1" (
    net session >nul 2>&1
    if errorlevel 1 (
        echo [INFO] Requesting administrator privileges...
        powershell.exe -NoProfile -Command "Start-Process -FilePath 'cmd.exe' -ArgumentList '/c \"\"%~f0\" %*\"' -Verb RunAs"
        exit /b %errorlevel%
    )
)

if "%REQ_ACTION%"=="" (
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%SCRIPT_PATH%" -Action Menu
) else (
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%SCRIPT_PATH%" -Action %*
)

set "EXIT_CODE=%ERRORLEVEL%"
echo.
if not "%EXIT_CODE%"=="0" (
    echo [WARN] Finished with exit code %EXIT_CODE%.
)
pause
exit /b %EXIT_CODE%


@echo off
setlocal
title jailbreak studio - WiFi Optimizer AC6
color 0A

echo #############################################
echo #                                           #
echo #          jailbreak studio                 #
echo #          WiFi Optimizer AC6               #
echo #                                           #
echo #############################################
echo.

where python >nul 2>nul
if errorlevel 1 (
    echo [!] Python not found in PATH.
    echo     Install Python 3.10+ and check "Add to PATH".
    pause
    exit /b 1
)

echo [*] Checking dependencies...
python -m pip install --quiet --disable-pip-version-check -r requirements.txt
if errorlevel 1 (
    echo [!] Failed to install dependencies.
    pause
    exit /b 1
)

echo [*] Starting optimizer...
echo.
python wifi_optimizer_ac6.py

echo.
echo [*] Done. Press any key to exit.
pause >nul
endlocal

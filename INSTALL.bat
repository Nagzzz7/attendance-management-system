@echo off
title Installing Dependencies - Smart Attendance System
color 0B

echo ========================================
echo SMART ATTENDANCE SYSTEM
echo Installing Dependencies...
echo ========================================
echo.
echo This may take 5-10 minutes...
echo Please be patient!
echo.

cd /d "%~dp0"
pip install -r requirements.txt

if errorlevel 1 (
    echo.
    echo ========================================
    echo ERROR: Installation failed
    echo ========================================
    echo.
    echo Please check:
    echo 1. Python is installed
    echo 2. Python is added to PATH
    echo.
    echo Try running this command manually:
    echo pip install -r requirements.txt
    echo.
    pause
) else (
    echo.
    echo ========================================
    echo SUCCESS! Installation complete!
    echo ========================================
    echo.
    echo All dependencies installed successfully!
    echo.
    echo You can now run the application by
    echo double-clicking START.bat
    echo.
    pause
)

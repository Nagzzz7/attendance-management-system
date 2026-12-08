@echo off
title Smart Attendance System - Team aegisAI
color 0A

echo ========================================
echo SMART ATTENDANCE SYSTEM
echo Team: aegisAI
echo ========================================
echo.
echo Starting application...
echo.

cd /d "%~dp0"
python main.py

if errorlevel 1 (
    echo.
    echo ========================================
    echo ERROR: Application failed to start
    echo ========================================
    echo.
    echo Possible causes:
    echo 1. Python not installed
    echo 2. Missing dependencies
    echo.
    echo Solutions:
    echo 1. Install Python 3.8+
    echo 2. Run: pip install -r requirements.txt
    echo.
    pause
)

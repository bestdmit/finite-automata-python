@echo off
chcp 65001 >nul
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel% equ 0 (
    py -3 main.py
    goto finish
)
where python >nul 2>nul
if %errorlevel% equ 0 (
    python main.py
    goto finish
)
echo Python 3.10+ is required. Install it from https://www.python.org/downloads/
echo Enable "Add Python to PATH" during installation.
:finish
pause

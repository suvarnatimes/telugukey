@echo off
setlocal
cd /d "%~dp0.."
python --version >nul 2>&1
if errorlevel 1 (
  echo Python 3 is not installed or not on PATH.
  echo Please install Python 3.10+ from https://www.python.org/downloads/ and check "Add Python to PATH".
  pause
  exit /b 1
)
start "" pythonw "%~dp0telugu_keyboard_win.py"

@echo off
setlocal EnableExtensions

cd /d "%~dp0\.."

echo [1/4] Generating MSKLC layout source...
python windows\keyman\generate_layouts.py
if errorlevel 1 exit /b 1

echo [2/4] Building native Windows TSF IME DLLs (x64 + x86) and dictionary...
call windows\tsf\build_tsf.bat
if errorlevel 1 exit /b 1

echo [3/4] Building TeluguDualKeyboard.exe with PyInstaller...
pyinstaller --noconfirm windows\TeluguDualKeyboard.spec
if errorlevel 1 exit /b 1

where iscc >nul 2>&1
if not errorlevel 1 (
    echo [4/4] Building TeluguDualKeyboard-Setup.exe with Inno Setup...
    iscc windows\installer.iss
    if errorlevel 1 exit /b 1
) else (
    echo [4/4] Inno Setup (iscc) not found on PATH; skipping Setup installer.
)

echo Build complete! Outputs in dist\ and windows\tsf\build\.

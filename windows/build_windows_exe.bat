@echo off
setlocal EnableExtensions

cd /d "%~dp0\.."

echo [1/4] Generating Keyman and MSKLC layout sources...
python windows\keyman\generate_layouts.py
if errorlevel 1 exit /b 1

where npx >nul 2>&1
if not errorlevel 1 (
    echo [2/4] Compiling Keyman .kmx and .kmp package...
    if not exist "windows\keyman\build" mkdir "windows\keyman\build"
    call npx --yes @keymanapp/kmc build windows\keyman\source\telugukey.kmn --out-file windows\keyman\build\telugukey.kmx
    if errorlevel 1 exit /b 1
    call npx --yes @keymanapp/kmc build windows\keyman\source\telugukey.kps --out-file windows\keyman\build\telugukey.kmp
    if errorlevel 1 exit /b 1
) else (
    echo [2/4] Warning: npx not found; expecting prebuilt windows\keyman\build\telugukey.kmp
)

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

echo Build complete! Outputs in dist\ and windows\keyman\build\.

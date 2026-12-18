@echo off
setlocal
cd /d "%~dp0.."

python -m pip install --upgrade pyinstaller
if errorlevel 1 (
  echo Failed to install PyInstaller.
  exit /b 1
)

pyinstaller --noconfirm --onefile --windowed --icon=assets\icons\app.ico --name TeluguDualKeyboard --add-data "core;core" --add-data "assets;assets" windows\telugu_keyboard_win.py
if errorlevel 1 (
  echo PyInstaller build failed.
  exit /b 1
)

echo Built standalone executable at dist\TeluguDualKeyboard.exe

where iscc >nul 2>&1
if not errorlevel 1 (
  iscc windows\installer.iss
  if not errorlevel 1 (
    echo Built Windows installer at dist\TeluguDualKeyboard-Setup.exe
  )
) else (
  if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" (
    "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" windows\installer.iss
    if not errorlevel 1 (
      echo Built Windows installer at dist\TeluguDualKeyboard-Setup.exe
    )
  ) else (
    echo Note: Inno Setup 6 not found; skipping TeluguDualKeyboard-Setup.exe compilation.
  )
)

pause

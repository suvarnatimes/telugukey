@echo off
setlocal
set "INSTALL_DIR=%LOCALAPPDATA%\TeluguDualKeyboard"
set "DESKTOP_LNK=%USERPROFILE%\Desktop\Telugu Dual Keyboard.lnk"
set "START_LNK=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Telugu Dual Keyboard.lnk"

echo Installing Telugu Dual Keyboard to "%INSTALL_DIR%"...
if not exist "%INSTALL_DIR%" mkdir "%INSTALL_DIR%"
xcopy /E /I /Y "%~dp0..\core" "%INSTALL_DIR%\core" >nul
xcopy /E /I /Y "%~dp0..\assets" "%INSTALL_DIR%\assets" >nul
xcopy /E /I /Y "%~dp0." "%INSTALL_DIR%\windows" >nul

powershell -NoProfile -Command ^
  "$ws = New-Object -ComObject WScript.Shell; " ^
  "$ico = '%INSTALL_DIR%\assets\icons\app.ico'; " ^
  "foreach ($lnk in @('%DESKTOP_LNK%', '%START_LNK%')) { " ^
  "  $s = $ws.CreateShortcut($lnk); " ^
  "  $s.TargetPath = '%INSTALL_DIR%\windows\run_windows.bat'; " ^
  "  $s.WorkingDirectory = '%INSTALL_DIR%'; " ^
  "  if (Test-Path $ico) { $s.IconLocation = $ico }; " ^
  "  $s.Save() " ^
  "}"

echo Done! Shortcuts created on Desktop and Start Menu.
echo Launching now...
call "%INSTALL_DIR%\windows\run_windows.bat"
pause

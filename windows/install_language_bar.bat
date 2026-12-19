@echo off
setlocal EnableExtensions

set "SCRIPT_DIR=%~dp0"
set "KMP_PATH=%SCRIPT_DIR%telugukey.kmp"
if not exist "%KMP_PATH%" set "KMP_PATH=%SCRIPT_DIR%keyman\build\telugukey.kmp"

set "KLC_PATH=%SCRIPT_DIR%telugu_inscript.klc"
if not exist "%KLC_PATH%" set "KLC_PATH=%SCRIPT_DIR%msklc\telugu_inscript.klc"

set "SILENT=0"
set "UNINSTALL=0"
for %%A in (%*) do (
    if /I "%%~A"=="/silent" set "SILENT=1"
    if /I "%%~A"=="-silent" set "SILENT=1"
    if /I "%%~A"=="/uninstall" set "UNINSTALL=1"
    if /I "%%~A"=="-uninstall" set "UNINSTALL=1"
)

set "KMSHELL="
for %%P in (
    "%ProgramFiles(x86)%\Keyman\Keyman Desktop\kmshell.exe"
    "%ProgramFiles%\Keyman\Keyman Desktop\kmshell.exe"
    "%ProgramFiles(x86)%\Keyman\Keyman\kmshell.exe"
    "%ProgramFiles%\Keyman\Keyman\kmshell.exe"
    "%LOCALAPPDATA%\Programs\Keyman\Keyman Desktop\kmshell.exe"
) do (
    if exist "%%~P" if not defined KMSHELL set "KMSHELL=%%~P"
)

if not defined KMSHELL (
    for /f "delims=" %%P in ('where kmshell.exe 2^>nul') do (
        if not defined KMSHELL set "KMSHELL=%%~P"
    )
)

if "%UNINSTALL%"=="1" (
    if defined KMSHELL (
        "%KMSHELL%" -s -uk telugukey >nul 2>&1
    )
    exit /b 0
)

if defined KMSHELL (
    if exist "%KMP_PATH%" (
        echo Registering "%KMP_PATH%" in Windows Language Bar via Keyman...
        "%KMSHELL%" -s -i "%KMP_PATH%"
        "%KMSHELL%" -s -ikl telugukey te >nul 2>&1
        if "%SILENT%"=="0" (
            echo.
            echo Done! Press Win+Space or click the taskbar Language Bar to choose Telugu ^(telugukey^).
            echo Inside Keyman Telugu mode: Ctrl+Space cycles Tanglish / Direct / EN, CapsLock toggles EN Skip.
            pause
        )
        exit /b 0
    )
)

if "%SILENT%"=="1" (
    exit /b 0
)

echo ============================================================================
echo  Telugu Dual Keyboard - Windows Language Bar Setup
echo ============================================================================
echo.
echo Keyman for Windows ^(kmshell.exe^) was not detected on this PC.
echo.
echo Option A ^(Recommended - Full Tanglish + Direct InScript + Ctrl+Space^):
echo   1. Install Keyman for Windows ^(free, open-source^): https://keyman.com/windows/
echo   2. Double-click: "%KMP_PATH%"
echo   3. Press Win+Space ^(or click ENG in taskbar^) and pick Telugu.
echo.
echo Option B ^(Native Microsoft InScript layout via MSKLC^):
echo   1. Open "%KLC_PATH%" in Microsoft Keyboard Layout Creator ^(MSKLC^).
echo   2. Choose Project -^> Build DLL and Setup Package, then run setup.exe.
echo.
echo Note: Standalone TeluguDualKeyboard.exe automatically steps aside whenever
echo a native Windows Telugu Language Bar layout ^(te-IN^) is selected.
echo.
if exist "%KMP_PATH%" (
    start "" explorer.exe /select,"%KMP_PATH%"
)
pause
exit /b 0

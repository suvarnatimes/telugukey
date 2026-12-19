@echo off
setlocal EnableExtensions

cd /d "%~dp0\..\.."

echo Generating TSF dictionary TSV...
python windows\tsf\generate_tsf_dict.py
if errorlevel 1 exit /b 1

if not exist "windows\tsf\build" mkdir "windows\tsf\build"

set "VSWHERE=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
set "VCVARS="
if not exist "%VSWHERE%" goto :check_fallback_vs
for /f "usebackq delims=" %%I in (`"%VSWHERE%" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do (
    if exist "%%I\VC\Auxiliary\Build\vcvarsall.bat" set "VCVARS=%%I\VC\Auxiliary\Build\vcvarsall.bat"
)

:check_fallback_vs
set "PF86=%ProgramFiles(x86)%"
if defined VCVARS goto :vs_ready
if exist "%ProgramFiles%\Microsoft Visual Studio\2026\Enterprise\VC\Auxiliary\Build\vcvarsall.bat" set "VCVARS=%ProgramFiles%\Microsoft Visual Studio\2026\Enterprise\VC\Auxiliary\Build\vcvarsall.bat"
if not defined VCVARS if exist "%ProgramFiles%\Microsoft Visual Studio\2026\Community\VC\Auxiliary\Build\vcvarsall.bat" set "VCVARS=%ProgramFiles%\Microsoft Visual Studio\2026\Community\VC\Auxiliary\Build\vcvarsall.bat"
if not defined VCVARS if exist "%ProgramFiles%\Microsoft Visual Studio\2022\Enterprise\VC\Auxiliary\Build\vcvarsall.bat" set "VCVARS=%ProgramFiles%\Microsoft Visual Studio\2022\Enterprise\VC\Auxiliary\Build\vcvarsall.bat"
if not defined VCVARS if exist "%ProgramFiles%\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvarsall.bat" set "VCVARS=%ProgramFiles%\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvarsall.bat"
if not defined VCVARS if exist "%PF86%\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvarsall.bat" set "VCVARS=%PF86%\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvarsall.bat"
:vs_ready

if not defined VCVARS (
    echo ERROR: Visual Studio C++ Build Tools vcvarsall.bat not found.
    exit /b 1
)

call :build_arch x64 TeluguKeyTSF64.dll
if errorlevel 1 exit /b 1

call :build_arch x86 TeluguKeyTSF32.dll
if errorlevel 1 exit /b 1

echo Built windows\tsf\build\TeluguKeyTSF64.dll and TeluguKeyTSF32.dll cleanly.
exit /b 0

:build_arch
setlocal
set "ARCH=%~1"
set "OUTDLL=%~2"
if not exist "windows\tsf\build\obj_%ARCH%" mkdir "windows\tsf\build\obj_%ARCH%"
call "%VCVARS%" %ARCH% >nul
if errorlevel 1 exit /b 1

rc /nologo /fo "windows\tsf\build\res_%ARCH%.res" windows\tsf\resource.rc
if errorlevel 1 exit /b 1

cl /nologo /std:c++17 /O2 /EHsc /MT /W3 /DUNICODE /D_UNICODE /LD ^
   /Fo"windows\tsf\build\obj_%ARCH%/" ^
   /Fe"windows\tsf\build\%OUTDLL%" ^
   windows\tsf\telugu_core.cpp ^
   windows\tsf\candidate_window.cpp ^
   windows\tsf\tsf_ime.cpp ^
   "windows\tsf\build\res_%ARCH%.res" ^
   /link /DEF:windows\tsf\TeluguKeyTSF.def ^
   user32.lib gdi32.lib ole32.lib oleaut32.lib advapi32.lib uuid.lib
exit /b %errorlevel%

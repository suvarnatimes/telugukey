; Inno Setup Script for Telugu Dual Keyboard (telugukey)
; Compile with: iscc windows\installer.iss

#define MyAppName "Telugu Dual Keyboard"
#define MyAppVersion "0.0.1"
#define MyAppPublisher "suvarnatimes"
#define MyAppURL "https://github.com/suvarnatimes/telugukey"
#define MyAppExeName "TeluguDualKeyboard.exe"

[Setup]
AppId={{8F6C4B52-6F9C-4E79-9E55-9C64E8B2D412}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}/issues
AppUpdatesURL={#MyAppURL}/releases
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
AllowNoIcons=yes
LicenseFile=..\LICENSE
OutputDir=..\dist
OutputBaseFilename=TeluguDualKeyboard-Setup
SetupIconFile=..\assets\icons\app.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64
PrivilegesRequired=admin

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "tsf"; Description: "Install native Windows Language Bar IME (Win+Space, no Keyman needed)"; GroupDescription: "Windows Language Bar Integration:"
Name: "desktopicon"; Description: "Create Desktop shortcut for optional Floating HUD"; GroupDescription: "Additional icons:"; Flags: unchecked
Name: "startup"; Description: "Auto-start optional Floating HUD at Windows login"; GroupDescription: "Additional icons:"; Flags: unchecked

[Files]
Source: "..\dist\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\assets\icons\app.ico"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\windows\tsf\build\TeluguKeyTSF64.dll"; DestDir: "{app}\tsf"; Flags: ignoreversion restartreplace
Source: "..\windows\tsf\build\TeluguKeyTSF32.dll"; DestDir: "{app}\tsf"; Flags: ignoreversion restartreplace
Source: "..\windows\tsf\telugu_tsf_dict.tsv"; DestDir: "{app}\tsf"; Flags: ignoreversion
Source: "..\windows\msklc\telugu_inscript.klc"; DestDir: "{app}\language-bar"; Flags: ignoreversion

[Icons]
Name: "{group}\Enable Windows Language Bar Input"; Filename: "rundll32.exe"; Parameters: """{app}\tsf\TeluguKeyTSF64.dll"",EnableProfile"; IconFilename: "{app}\app.ico"
Name: "{group}\{#MyAppName} (Floating HUD)"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\app.ico"
Name: "{group}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\app.ico"; Tasks: desktopicon
Name: "{userstartup}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\app.ico"; Tasks: startup

[Run]
Filename: "{syswow64}\regsvr32.exe"; Parameters: "/s ""{app}\tsf\TeluguKeyTSF32.dll"""; Tasks: tsf; Flags: runhidden waituntilterminated; Check: IsWin64
Filename: "{sys}\regsvr32.exe"; Parameters: "/s ""{app}\tsf\TeluguKeyTSF32.dll"""; Tasks: tsf; Flags: runhidden waituntilterminated; Check: not IsWin64
Filename: "{sys}\regsvr32.exe"; Parameters: "/s ""{app}\tsf\TeluguKeyTSF64.dll"""; Tasks: tsf; Flags: runhidden waituntilterminated; Check: IsWin64
Filename: "rundll32.exe"; Parameters: """{app}\tsf\TeluguKeyTSF64.dll"",EnableProfile"; Tasks: tsf; Flags: runasoriginaluser runhidden waituntilterminated; Check: IsWin64
Filename: "rundll32.exe"; Parameters: """{app}\tsf\TeluguKeyTSF32.dll"",EnableProfile"; Tasks: tsf; Flags: runasoriginaluser runhidden waituntilterminated; Check: not IsWin64
Filename: "{app}\{#MyAppExeName}"; Description: "Launch optional Floating HUD"; Flags: nowait postinstall skipifsilent unchecked

[UninstallRun]
Filename: "rundll32.exe"; Parameters: """{app}\tsf\TeluguKeyTSF64.dll"",DisableProfile"; Flags: runhidden waituntilterminated; Check: IsWin64; RunOnceId: "DisableTSFProfile64"
Filename: "rundll32.exe"; Parameters: """{app}\tsf\TeluguKeyTSF32.dll"",DisableProfile"; Flags: runhidden waituntilterminated; Check: not IsWin64; RunOnceId: "DisableTSFProfile32"
Filename: "{sys}\regsvr32.exe"; Parameters: "/u /s ""{app}\tsf\TeluguKeyTSF64.dll"""; Flags: runhidden waituntilterminated; Check: IsWin64; RunOnceId: "UnregTSF64"
Filename: "{syswow64}\regsvr32.exe"; Parameters: "/u /s ""{app}\tsf\TeluguKeyTSF32.dll"""; Flags: runhidden waituntilterminated; Check: IsWin64; RunOnceId: "UnregTSF32"
Filename: "{sys}\regsvr32.exe"; Parameters: "/u /s ""{app}\tsf\TeluguKeyTSF32.dll"""; Flags: runhidden waituntilterminated; Check: not IsWin64; RunOnceId: "UnregTSF32Single"

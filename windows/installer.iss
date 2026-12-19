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
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"
Name: "startup"; Description: "Launch automatically when Windows starts"; GroupDescription: "Startup:"

[Files]
Source: "..\dist\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\assets\icons\app.ico"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\windows\keyman\build\telugukey.kmp"; DestDir: "{app}\language-bar"; Flags: ignoreversion
Source: "..\windows\keyman\build\telugukey.kmx"; DestDir: "{app}\language-bar"; Flags: ignoreversion
Source: "..\windows\msklc\telugu_inscript.klc"; DestDir: "{app}\language-bar"; Flags: ignoreversion
Source: "install_language_bar.bat"; DestDir: "{app}\language-bar"; Flags: ignoreversion

[Tasks]
Name: "languagebar"; Description: "Register in Windows Language Bar via Keyman (if installed)"; GroupDescription: "Windows Language Bar Integration:"

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\app.ico"
Name: "{group}\Windows Language Bar Setup"; Filename: "{app}\language-bar\install_language_bar.bat"; IconFilename: "{app}\app.ico"
Name: "{group}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\app.ico"; Tasks: desktopicon
Name: "{userstartup}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\app.ico"; Tasks: startup

[Run]
Filename: "{app}\language-bar\install_language_bar.bat"; Parameters: "/silent"; Tasks: languagebar; Flags: runhidden waituntilterminated
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{app}\language-bar\install_language_bar.bat"; Parameters: "/uninstall /silent"; Flags: runhidden waituntilterminated; RunOnceId: "UnregisterLanguageBar"

#define MyAppName "Xyran AI — Minecraft Community Edition"
#define MyAppVersion "0.2.1"
#define MyAppPublisher "Xyran AI — Minecraft Community Edition"
#define MyAppExeName "Xyran-Setup-win64.exe"

[Setup]
AppId={{8F61E8E2-2C9E-4E7A-9F7A-XYRAN001000}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\XyranCommunity
DisableProgramGroupPage=yes
OutputDir=..\dist
OutputBaseFilename=Xyran-Setup
SetupIconFile=..\release-tools\xyran-logo.ico
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\dist\Xyran-Setup-win64.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\dist\worker.mjs"; DestDir: "{app}\dist"; Flags: ignoreversion
Source: "..\dist\XyranBridge.jar"; DestDir: "{app}\dist"; Flags: ignoreversion
Source: "..\dist\XyranSharing.jar"; DestDir: "{app}\dist"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent

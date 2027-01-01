#define MyAppName "PoE 2 Market Terminal"
#ifndef MyAppVersion
  #define MyAppVersion "0.1.0"
#endif

[Setup]
AppId={{B1A2E3F4-4D6C-4D30-9E91-2A7C9B6E1027}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher=OPuder
DefaultDirName={localappdata}\Programs\PoE2MarketTerminal
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
OutputDir=..\dist
OutputBaseFilename=PoE2MarketTerminal-Setup-win-x64
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\PoE2MarketTerminalLauncher.exe
CloseApplications=yes

[Files]
Source: "..\package\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\PoE 2 Market Terminal"; Filename: "{app}\PoE2MarketTerminalLauncher.exe"; WorkingDir: "{app}"
Name: "{autodesktop}\PoE 2 Market Terminal"; Filename: "{app}\PoE2MarketTerminalLauncher.exe"; WorkingDir: "{app}"

[Run]
Filename: "{app}\PoE2MarketTerminalLauncher.exe"; Description: "Start PoE 2 Market Terminal"; Flags: postinstall nowait skipifsilent

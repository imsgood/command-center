#define AppVersion "3.4.0"
[Setup]
AppId=CommandCenter.Genesis.PerUser
AppName=Command Center
AppVersion={#AppVersion}
AppPublisher=Command Center
AppPublisherURL=https://imsgood.github.io/command-center/
AppSupportURL=https://discord.gg/dWDMVJJNxw
AppUpdatesURL=https://github.com/imsgood/command-center/releases
DefaultDirName={localappdata}\CommandCenterApp
DisableDirPage=yes
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
MinVersion=10.0
OutputDir=output
OutputBaseFilename=CommandCenter-Setup-3.4.0-x64
SetupIconFile=command_center.ico
UninstallDisplayIcon={app}\CommandCenter.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no
SetupLogging=yes
VersionInfoVersion=3.4.0.0
[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"
[Files]
Source: "dist\CommandCenter.exe"; DestDir: "{app}"; Flags: ignoreversion
[Icons]
Name: "{userprograms}\Command Center"; Filename: "{app}\CommandCenter.exe"; WorkingDir: "{app}"
Name: "{userdesktop}\Command Center"; Filename: "{app}\CommandCenter.exe"; WorkingDir: "{app}"; Tasks: desktopicon
[Run]
Filename: "{app}\CommandCenter.exe"; Description: "Launch Command Center"; Flags: nowait postinstall skipifsilent

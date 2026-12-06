#define AppVersion "4.0.0"
[Setup]
AppId=CommandCenter.Ascension.Preview.PerUser
AppName=Command Center ASCENSION Preview
AppVersion={#AppVersion}
AppPublisher=Command Center
AppPublisherURL=https://imsgood.github.io/command-center/
AppSupportURL=https://discord.gg/dWDMVJJNxw
AppUpdatesURL=https://github.com/imsgood/command-center/releases
DefaultDirName={localappdata}\CommandCenterAscensionApp
DisableDirPage=yes
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
MinVersion=10.0
OutputDir=output
OutputBaseFilename=CommandCenter-Ascension-Foundation-Setup-4.0.0-x64
SetupIconFile=command_center.ico
UninstallDisplayIcon={app}\CommandCenterAscension.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no
SetupLogging=yes
VersionInfoVersion=4.0.0.2
[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"
[Files]
Source: "dist\CommandCenterAscension.exe"; DestDir: "{app}"; Flags: ignoreversion
[Icons]
Name: "{userprograms}\Command Center ASCENSION Preview"; Filename: "{app}\CommandCenterAscension.exe"; WorkingDir: "{app}"
Name: "{userdesktop}\Command Center ASCENSION Preview"; Filename: "{app}\CommandCenterAscension.exe"; WorkingDir: "{app}"; Tasks: desktopicon
[Run]
Filename: "{app}\CommandCenterAscension.exe"; Description: "Launch Command Center"; Flags: nowait postinstall skipifsilent

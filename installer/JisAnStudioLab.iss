#define MyAppName "JisAn StudioLab"
#ifndef MyAppVersion
  #define MyAppVersion "1.0.6"
#endif

[Setup]
AppId={{B7B2A0D1-5C1E-4E5B-9D0A-6A7A5F0C9E11}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher=Jisan Khan
AppPublisherURL=https://www.facebook.com/emonkhanjisan6
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
; Inno Setup 6.7+ enables Windows RedirectionGuard, which the app launched
; from Setup inherits; it then refuses to traverse the junctions uv creates
; for managed Python ("untrusted mount point", os error 448) and model
; installs fail. Keep it off so the post-install launch works like a
; Start-menu launch.
RedirectionGuard=no
OutputDir=..\dist
OutputBaseFilename=JisAnStudioLab-Setup-{#MyAppVersion}
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\JisAnStudioLab.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked

[Files]
Source: "..\dist\JisAnStudioLab\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion createallsubdirs

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\JisAnStudioLab.exe"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\JisAnStudioLab.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\JisAnStudioLab.exe"; Description: "Start JisAn StudioLab"; Flags: nowait postinstall skipifsilent

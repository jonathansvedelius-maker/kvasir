; Installer for one user. Needs no administrator rights. Built by .github/workflows/build.yml:
;   iscc /DVersion=0.1.0 packaging\windows.iss      with kvasir.exe and vcruntime140.dll in dist\
#ifndef Version
  #define Version "0.0.0"
#endif

[Setup]
AppId={{6C0D9C5E-3F0B-4B0E-9A53-6B7B1D7A2E41}
AppName=Kvasir
AppVersion={#Version}
VersionInfoVersion={#Version}
DefaultDirName={autopf}\Kvasir
DisableProgramGroupPage=yes
DisableDirPage=auto
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
ChangesAssociations=yes
CloseApplications=yes
SetupIconFile=..\assets\kvasir.ico
UninstallDisplayIcon={app}\kvasir.exe
WizardStyle=modern
Compression=lzma2
SolidCompression=yes
OutputDir=..\dist
OutputBaseFilename=Kvasir-{#Version}-windows-x64-setup

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "sv"; MessagesFile: "compiler:Languages\Swedish.isl"

[CustomMessages]
en.Link=Open code and text files in Kvasir, such as .env, .ts, .js and .css, and add "Open with Kvasir" to the right-click menu
sv.Link=Öppna kod- och textfiler i Kvasir, till exempel .env, .ts, .js och .css, och lägg till "Open with Kvasir" i högerklicksmenyn

[Tasks]
Name: "link"; Description: "{cm:Link}"
Name: "desktop"; Description: "{cm:CreateDesktopIcon}"; Flags: unchecked

[Files]
Source: "..\dist\kvasir.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\dist\vcruntime140.dll"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\associate.ps1"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\extensions.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "blood-notices.md"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\Kvasir"; Filename: "{app}\kvasir.exe"
Name: "{autodesktop}\Kvasir"; Filename: "{app}\kvasir.exe"; Tasks: desktop

[Run]
Filename: "{sys}\WindowsPowerShell\v1.0\powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\associate.ps1"""; Flags: runhidden; Tasks: link
Filename: "{app}\kvasir.exe"; Description: "{cm:LaunchProgram,Kvasir}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{sys}\WindowsPowerShell\v1.0\powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\associate.ps1"" -Remove"; Flags: runhidden; RunOnceId: "Unlink"

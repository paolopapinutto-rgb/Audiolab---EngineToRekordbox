; Installer per Windows (Inno Setup 6): iscc /DAppVersion=0.7 installer\windows.iss
#ifndef AppVersion
  #define AppVersion "0.0"
#endif

[Setup]
AppId={{7D1C9E52-3B64-4E0A-9C5F-E2B0A71D0001}
AppName=EngineToRekordbox
AppVersion={#AppVersion}
AppVerName=EngineToRekordbox {#AppVersion}
AppPublisher=AudioLab
AppPublisherURL=https://github.com/paolopapinutto-rgb/Audiolab---EngineToRekordbox
DefaultDirName={localappdata}\Programs\EngineToRekordbox
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..
OutputBaseFilename=EngineToRekordbox_Setup
SetupIconFile=..\risorse\icona.ico
UninstallDisplayIcon={app}\EngineToRekordbox.exe
Compression=lzma2
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
WizardStyle=modern
CloseApplications=yes

[Languages]
Name: "it"; MessagesFile: "compiler:Languages\Italian.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\EngineToRekordbox.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\LEGGIMI.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\risorse\Istruzioni.pdf"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\EngineToRekordbox"; Filename: "{app}\EngineToRekordbox.exe"
Name: "{autodesktop}\EngineToRekordbox"; Filename: "{app}\EngineToRekordbox.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\EngineToRekordbox.exe"; Description: "{cm:LaunchProgram,EngineToRekordbox}"; Flags: nowait postinstall skipifsilent

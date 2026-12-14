; Instalador do fishmusic (Inno Setup 6)
; Compilar:  ISCC.exe /DAppVersion=1.0.0 packaging\instalador.iss
; Antes, gere _build\dist\fishmusic (veja build_windows.bat)

#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif
#define AppName "fishmusic"
#define AppExe  "fishmusic.exe"

[Setup]
AppId={{B7E2F1A4-5C3D-4E8B-9A6F-2D1C0E7B4A93}
AppName={#AppName}
AppVersion={#AppVersion}
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
OutputDir=..\_build\installer
OutputBaseFilename=fishmusic-Setup-{#AppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\{#AppExe}
SetupIconFile=..\assets\fishmusic.ico
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
; Instala so para o usuario atual (sem pedir administrador). Isso tambem
; permite que o botao "Atualizar yt-dlp" consiga atualizar o arquivo.
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\_build\dist\fishmusic\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion
Source: "..\THIRD_PARTY_NOTICES.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

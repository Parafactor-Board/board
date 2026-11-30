; ParaFactor Board telepito (Inno Setup 6). A release.ps1 forditja a release zip kicsomagolt tartalmabol:
;   ISCC /DAppVersion=26.11.30002 /DSourceDir=<kicsomagolt zip> /DOutputDir=<cel mappa> core\installer\board.iss
; Felhasznaloi mappaba telepit (rendszergazda jog nem kell), mert a keret frissitoje a gyokerbe ir.
; A Python es a .venv az elso inditaskor kerul fel (core\setup.ps1, az indito exe futtatja).

#ifndef AppVersion
  #error "AppVersion kell: /DAppVersion=EE.HH.NNBBB"
#endif
#ifndef SourceDir
  #error "SourceDir kell: /DSourceDir=<kicsomagolt release zip>"
#endif
#ifndef OutputDir
  #define OutputDir "."
#endif
#define AppName "ParaFactor Board"
#define AppExe "ParaFactor Board.exe"

[Setup]
AppId={{6F2B8C1E-4D3A-4E7B-9A51-2C8D7E0F3B64}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=Parafactor-Board
AppPublisherURL=https://github.com/Parafactor-Board
DefaultDirName={localappdata}\{#AppName}
DisableProgramGroupPage=yes
DisableDirPage=auto
PrivilegesRequired=lowest
UsedUserAreasWarning=no
OutputDir={#OutputDir}
OutputBaseFilename=ParaFactor-Board-Setup-{#AppVersion}
SetupIconFile={#SourceDir}\core\assets\icon.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes

[Languages]
Name: "hu"; MessagesFile: "compiler:Languages\Hungarian.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "de"; MessagesFile: "compiler:Languages\German.isl"
Name: "fr"; MessagesFile: "compiler:Languages\French.isl"
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"
Name: "it"; MessagesFile: "compiler:Languages\Italian.isl"
Name: "pl"; MessagesFile: "compiler:Languages\Polish.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
; config.json holds the user's settings (language, appearance): a reinstall keeps it, missing keys come from the defaults
Source: "{#SourceDir}\*"; DestDir: "{app}"; Excludes: "\core\config.json,\release.ps1,\github.ps1,\.gitignore"; Flags: recursesubdirs createallsubdirs ignoreversion
Source: "{#SourceDir}\core\config.json"; DestDir: "{app}\core"; Flags: onlyifdoesntexist

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"; WorkingDir: "{app}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; made after the install (first start, updates); plugins\ is left alone, it may hold saved games
Type: filesandordirs; Name: "{app}\.venv"
Type: filesandordirs; Name: "{app}\.godot-bin"
Type: filesandordirs; Name: "{app}\core"

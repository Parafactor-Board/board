; ParaFactor Board telepito (Inno Setup 6). A release.ps1 forditja a release zip kicsomagolt tartalmabol:
;   ISCC /DAppVersion=26.11.30002 /DSourceDir=<kicsomagolt zip> /DOutputDir=<cel mappa> core\installer\board.iss
; A program a Program Files-ba kerul (rendszergazda jog kell; "csak nekem" valasztasaval a %LOCALAPPDATA%\Programs-ba,
; jog nelkul, a frissites ugyanazt a modot hasznalja), csak olvashato. Az irhato resz (.venv, plugins,
; beallitasok) a felhasznalo %LOCALAPPDATA%\ParaFactor Board mappajaba kerul: ezt az "installed" jelzofajl jelzi
; az inditonak es a launchernek (core\plugins.py data_root). A Python es a .venv az elso inditaskor kerul fel.
; A keret frissitoje is ezt a telepitot futtatja csendben (core\updater.py run_installer), utana ujraindul a program.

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
#define AppGuid "{A3D9E5F2-7B1C-4F60-8E2A-5C4B9D10E7F3}"
; 26.11.30003 (per user, into what is now the data folder) had another AppId, so it is not a "previous install"
#ifndef OldAppGuid
  #define OldAppGuid "{6F2B8C1E-4D3A-4E7B-9A51-2C8D7E0F3B64}"
#endif

[Setup]
AppId={{#AppGuid}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=Parafactor-Board
AppPublisherURL=https://github.com/Parafactor-Board
; file metadata of the setup exe: SignPath requires the product name and the same product version in every signed file
VersionInfoVersion={#AppVersion}
VersionInfoProductName={#AppName}
VersionInfoProductVersion={#AppVersion}
VersionInfoProductTextVersion={#AppVersion}
VersionInfoDescription={#AppName} Setup
VersionInfoCompany=Parafactor-Board
DefaultDirName={autopf}\{#AppName}
DisableProgramGroupPage=yes
DisableDirPage=auto
PrivilegesRequired=admin
PrivilegesRequiredOverridesAllowed=dialog commandline
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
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

[CustomMessages]
hu.DeleteUserData=Törlöd a felhasználói adatokat is (Python környezet, telepített játékok, játékadatok, beállítások)?%n%n%1
en.DeleteUserData=Also delete the user data (Python environment, installed games, game data, settings)?%n%n%1
de.DeleteUserData=Auch die Benutzerdaten löschen (Python-Umgebung, installierte Spiele, Spieldaten, Einstellungen)?%n%n%1
fr.DeleteUserData=Supprimer aussi les données utilisateur (environnement Python, jeux installés, données de jeu, réglages) ?%n%n%1
es.DeleteUserData=¿Borrar también los datos de usuario (entorno de Python, juegos instalados, datos de juego, ajustes)?%n%n%1
it.DeleteUserData=Eliminare anche i dati utente (ambiente Python, giochi installati, dati di gioco, impostazioni)?%n%n%1
pl.DeleteUserData=Usunąć też dane użytkownika (środowisko Python, zainstalowane gry, dane gier, ustawienia)?%n%n%1

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[InstallDelete]
; an update must not leave removed files behind; nothing writable lives in {app}
Type: filesandordirs; Name: "{app}\core"

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Excludes: "\release.ps1,\github.ps1,\.gitignore,\.github"; Flags: recursesubdirs createallsubdirs ignoreversion

[INI]
Filename: "{app}\installed"; Section: "ParaFactor Board"; Key: "version"; String: "{#AppVersion}"

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"; WorkingDir: "{app}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent
; the updater runs the installer with /SILENT: start the program again, as the user, not as admin
Filename: "{app}\{#AppExe}"; Flags: nowait runasoriginaluser; Check: WizardSilent

[UninstallDelete]
Type: files; Name: "{app}\installed"
Type: filesandordirs; Name: "{app}\core"

[Code]
const
  OldUninstallKey = 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{#OldAppGuid}_is1';

{ Its uninstaller removes the old program files from the data folder and keeps plugins\ (the user's games). }
procedure RemoveOldPerUserInstall();
var
  Cmd: String;
  Code: Integer;
begin
  if RegQueryStringValue(HKCU, OldUninstallKey, 'UninstallString', Cmd) then
    Exec(RemoveQuotes(Cmd), '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART', '', SW_HIDE, ewWaitUntilTerminated, Code);
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssInstall then
    RemoveOldPerUserInstall();
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  Data: String;
begin
  if CurUninstallStep <> usPostUninstall then
    Exit;
  Data := ExpandConstant('{localappdata}\{#AppName}');
  if not UninstallSilent and DirExists(Data) and
     (MsgBox(FmtMessage(CustomMessage('DeleteUserData'), [Data]), mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES) then
    DelTree(Data, True, True, True);
end;

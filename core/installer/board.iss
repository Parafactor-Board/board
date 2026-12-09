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
hu.InstallingVCRedist=Microsoft Visual C++ futtatókörnyezet letöltése és telepítése...
en.InstallingVCRedist=Downloading and installing the Microsoft Visual C++ runtime...
de.InstallingVCRedist=Microsoft Visual C++ Runtime wird heruntergeladen und installiert...
fr.InstallingVCRedist=Téléchargement et installation du runtime Microsoft Visual C++...
es.InstallingVCRedist=Descargando e instalando el runtime de Microsoft Visual C++...
it.InstallingVCRedist=Download e installazione del runtime Microsoft Visual C++...
pl.InstallingVCRedist=Pobieranie i instalowanie środowiska Microsoft Visual C++...
hu.VCRedistFailed=A Microsoft Visual C++ futtatókörnyezet nem települt (%1). Egyes játékadat-eszközök nélküle nem indulnak; kézzel: https://aka.ms/vs/17/release/vc_redist.x64.exe
en.VCRedistFailed=The Microsoft Visual C++ runtime was not installed (%1). Some game data tools do not start without it; manually: https://aka.ms/vs/17/release/vc_redist.x64.exe
de.VCRedistFailed=Die Microsoft Visual C++ Runtime wurde nicht installiert (%1). Manche Spieldaten-Werkzeuge starten ohne sie nicht; manuell: https://aka.ms/vs/17/release/vc_redist.x64.exe
fr.VCRedistFailed=Le runtime Microsoft Visual C++ n'a pas été installé (%1). Certains outils de données de jeu ne démarrent pas sans lui ; manuellement : https://aka.ms/vs/17/release/vc_redist.x64.exe
es.VCRedistFailed=No se instaló el runtime de Microsoft Visual C++ (%1). Algunas herramientas de datos de juego no arrancan sin él; manualmente: https://aka.ms/vs/17/release/vc_redist.x64.exe
it.VCRedistFailed=Il runtime Microsoft Visual C++ non è stato installato (%1). Alcuni strumenti dei dati di gioco non partono senza; manualmente: https://aka.ms/vs/17/release/vc_redist.x64.exe
pl.VCRedistFailed=Środowisko Microsoft Visual C++ nie zostało zainstalowane (%1). Niektóre narzędzia danych gier bez niego nie działają; ręcznie: https://aka.ms/vs/17/release/vc_redist.x64.exe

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
  VCRedistKey = 'SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64';
  VCRedistUrl = 'https://aka.ms/vs/17/release/vc_redist.x64.exe';

{ Python brings only VCRUNTIME140; native packages of the plugins (e.g. UnityPy's astc_encoder) also need MSVCP140,
  the rest of the Visual C++ runtime, which a fresh Windows does not have. }
function VCRedistInstalled(): Boolean;
var
  Installed: Cardinal;
begin
  Result := RegQueryDWordValue(HKLM64, VCRedistKey, 'Installed', Installed) and (Installed = 1);
end;

{ Downloaded only when missing; a failure is reported but does not stop the install. vc_redist asks for admin
  rights itself when this is a per-user install. 1638: a newer one is there, 3010: needs a restart. }
procedure InstallVCRedist();
var
  Code: Integer;
begin
  if VCRedistInstalled() then
    Exit;
  WizardForm.StatusLabel.Caption := CustomMessage('InstallingVCRedist');
  try
    DownloadTemporaryFile(VCRedistUrl, 'vc_redist.x64.exe', '', nil);
    if not ShellExec('', ExpandConstant('{tmp}\vc_redist.x64.exe'), '/install /quiet /norestart', '', SW_HIDE,
                     ewWaitUntilTerminated, Code) or not ((Code = 0) or (Code = 1638) or (Code = 3010)) then
      SuppressibleMsgBox(FmtMessage(CustomMessage('VCRedistFailed'), [IntToStr(Code)]), mbError, MB_OK, IDOK);
  except
    SuppressibleMsgBox(FmtMessage(CustomMessage('VCRedistFailed'), [GetExceptionMessage]), mbError, MB_OK, IDOK);
  end;
end;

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
    RemoveOldPerUserInstall()
  else if CurStep = ssPostInstall then
    InstallVCRedist();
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

#ifndef AppVersion
  #error Pass /DAppVersion=x.y.z (or use scripts/build.py --installer)
#endif
#include "..\build\engine-packages.iss"

[Setup]
AppId={{B63BB232-9707-4C14-97CE-1821F755B725}
AppName=Muta
AppVersion={#AppVersion}
AppPublisher=WoollySheep
AppPublisherURL=https://github.com/Lamerone-net/Muta-Converter
DefaultDirName={code:DefaultDestination}
DisableDirPage=no
UsePreviousAppDir=no
UsePreviousTasks=no
UsePreviousPrivileges=no
UsePreviousGroup=no
DefaultGroupName=Muta
PrivilegesRequired=admin
PrivilegesRequiredOverridesAllowed=commandline
Uninstallable=not IsPortable
CreateUninstallRegKey=not IsPortable
DisableProgramGroupPage=yes
OutputDir=..\dist\installer
OutputBaseFilename=Muta-{#AppVersion}-Setup
Compression=lzma2/fast
SolidCompression=yes
ArchiveExtraction=full
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayIcon={app}\Muta.exe
SetupIconFile=..\assets\branding\icon.ico
CloseApplications=yes
CloseApplicationsFilter=Muta.exe,muta-cli.exe
RestartApplications=no
SetupLogging=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "french"; MessagesFile: "compiler:Languages\French.isl"
Name: "german"; MessagesFile: "compiler:Languages\German.isl"
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"
Name: "italian"; MessagesFile: "compiler:Languages\Italian.isl"

[CustomMessages]
english.DesktopIcon=Create a desktop shortcut
french.DesktopIcon=Créer un raccourci sur le bureau
german.DesktopIcon=Desktop-Verknüpfung erstellen
spanish.DesktopIcon=Crear un acceso directo en el escritorio
italian.DesktopIcon=Crea un collegamento sul desktop

english.LaunchMuta=Open Muta
english.ModeTitle=Installation type
english.ModeDescription=Choose how to use Muta.
english.Installed=Install on this computer
english.Portable=Portable: keep Muta and its settings in the selected folder (for example a USB drive)
english.PortableHint=Choose an empty folder for Muta. Portable mode does not add shortcuts or a context menu.
english.ModeConflict=This folder contains a different installation type. Choose another folder.
english.ElevationError=Administrator permission is required for installation on this computer.
english.EjectHint=Close Muta before using Windows Safely Remove Hardware. Other applications may also keep the drive busy.
italian.LaunchMuta=Apri Muta
italian.ModeTitle=Tipo di installazione
italian.ModeDescription=Scegli come utilizzare Muta.
italian.Installed=Installa su questo computer
italian.Portable=Portable: conserva Muta e le preferenze nella cartella scelta (ad esempio una chiavetta USB)
italian.PortableHint=Scegli una cartella vuota per Muta. La modalità portable non aggiunge collegamenti o menu contestuali.
italian.ModeConflict=Questa cartella contiene un tipo di installazione diverso. Scegli un’altra cartella.
italian.ElevationError=Per installare su questo computer serve l’autorizzazione amministratore.
italian.EjectHint=Chiudi Muta prima di usare la rimozione sicura di Windows. Anche altre applicazioni possono tenere occupata la chiavetta.
french.LaunchMuta=Ouvrir Muta
french.ModeTitle=Type d’installation
french.ModeDescription=Choisissez comment utiliser Muta.
french.Installed=Installer sur cet ordinateur
french.Portable=Portable : conserver Muta et ses préférences dans le dossier choisi (par exemple une clé USB)
french.PortableHint=Choisissez un dossier vide pour Muta. Le mode portable n’ajoute ni raccourcis ni menu contextuel.
french.ModeConflict=Ce dossier contient un autre type d’installation. Choisissez un autre dossier.
french.ElevationError=L’installation sur cet ordinateur nécessite une autorisation administrateur.
french.EjectHint=Fermez Muta avant de retirer le périphérique en toute sécurité dans Windows. D’autres applications peuvent aussi utiliser le lecteur.
german.LaunchMuta=Muta öffnen
german.ModeTitle=Installationsart
german.ModeDescription=Wählen Sie, wie Sie Muta verwenden möchten.
german.Installed=Auf diesem Computer installieren
german.Portable=Portabel: Muta und Einstellungen im gewählten Ordner speichern (z. B. auf einem USB-Stick)
german.PortableHint=Wählen Sie einen leeren Ordner für Muta. Der portable Modus erstellt keine Verknüpfungen oder Kontextmenüs.
german.ModeConflict=Dieser Ordner enthält eine andere Installationsart. Wählen Sie einen anderen Ordner.
german.ElevationError=Die Installation auf diesem Computer erfordert Administratorrechte.
german.EjectHint=Schließen Sie Muta, bevor Sie Hardware in Windows sicher entfernen. Auch andere Anwendungen können das Laufwerk verwenden.
spanish.LaunchMuta=Abrir Muta
spanish.ModeTitle=Tipo de instalación
spanish.ModeDescription=Elige cómo utilizar Muta.
spanish.Installed=Instalar en este equipo
spanish.Portable=Portable: guardar Muta y sus preferencias en la carpeta elegida (por ejemplo una memoria USB)
spanish.PortableHint=Elige una carpeta vacía para Muta. El modo portable no añade accesos directos ni menús contextuales.
spanish.ModeConflict=Esta carpeta contiene otro tipo de instalación. Elige otra carpeta.
spanish.ElevationError=La instalación en este equipo requiere permiso de administrador.
spanish.EjectHint=Cierra Muta antes de quitar el dispositivo de forma segura en Windows. Otras aplicaciones también pueden mantener ocupada la unidad.
#include "engine-messages.iss"

[Tasks]
Name: "desktopicon"; Description: "{cm:DesktopIcon}"; Flags: unchecked; Check: not IsPortable

[Files]
Source: "..\dist\Muta\*"; DestDir: "{app}"; Excludes: "\engines\*,\engines.ini,\portable.ini,\data\*"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{tmp}\{#Engine0File}"; DestDir: "{app}\engines"; ExternalSize: {#Engine0Size}; Hash: "{#Engine0Hash}"; Flags: external extractarchive recursesubdirs ignoreversion; Check: NeedEngineDownload(0)
Source: "{tmp}\{#Engine1File}"; DestDir: "{app}\engines"; ExternalSize: {#Engine1Size}; Hash: "{#Engine1Hash}"; Flags: external extractarchive recursesubdirs ignoreversion; Check: NeedEngineDownload(1)
Source: "{tmp}\{#Engine2File}"; DestDir: "{app}\engines"; ExternalSize: {#Engine2Size}; Hash: "{#Engine2Hash}"; Flags: external extractarchive recursesubdirs ignoreversion; Check: NeedEngineDownload(2)
Source: "portable.ini"; DestDir: "{app}"; Flags: ignoreversion; Check: IsPortable

[Icons]
Name: "{group}\Muta"; Filename: "{app}\Muta.exe"; Parameters: "--preferences"; Check: not IsPortable
Name: "{autodesktop}\Muta"; Filename: "{app}\Muta.exe"; Parameters: "--preferences"; Tasks: desktopicon; Check: not IsPortable

[InstallDelete]
Type: files; Check: not IsPortable; Name: "{autodesktop}\Muta Converter.lnk"
Type: files; Check: not IsPortable; Name: "{autoprograms}\Muta Converter\Muta Converter.lnk"
Type: dirifempty; Check: not IsPortable; Name: "{autoprograms}\Muta Converter"

[Run]
Filename: "{app}\Muta.exe"; Parameters: "configure --language {language}"; BeforeInstall: SaveEnginePaths; Flags: runhidden waituntilterminated runasoriginaluser
Filename: "{app}\Muta.exe"; Parameters: "shell install"; Check: not IsPortable; Flags: runhidden waituntilterminated runasoriginaluser
Filename: "{app}\Muta.exe"; Parameters: "autostart disable"; Check: not IsPortable; Flags: runhidden waituntilterminated runasoriginaluser
Filename: "{app}\Muta.exe"; Parameters: "--preferences"; Description: "{cm:LaunchMuta}"; Flags: nowait postinstall skipifsilent runasoriginaluser

[UninstallRun]
Filename: "{app}\Muta.exe"; Parameters: "uninstall-integration"; Flags: runhidden waituntilterminated skipifdoesntexist; RunOnceId: "RemoveMutaIntegration"

[Code]
var
  ModePage: TInputOptionWizardPage;

function IsPortable: Boolean;
begin
  if Assigned(ModePage) then
    Result := ModePage.SelectedValueIndex = 1
  else
    Result := CompareText(ExpandConstant('{param:MODE|installed}'), 'portable') = 0;
end;

#include "engine-code.iss"

function DefaultDestination(Param: String): String;
var
  Previous: String;
begin
  Result := ExpandConstant('{sd}\Programs\Muta');
  if IsPortable then
    Result := ExpandConstant('{src}\Muta')
  else if RegQueryStringValue(HKLM64,
    'Software\Microsoft\Windows\CurrentVersion\Uninstall\{B63BB232-9707-4C14-97CE-1821F755B725}_is1',
    'Inno Setup: App Path', Previous) then
    Result := Previous;
end;

procedure InitializeWizard;
begin
  ModePage := CreateInputOptionPage(wpWelcome, CustomMessage('ModeTitle'),
    CustomMessage('ModeDescription'), CustomMessage('PortableHint'), True, False);
  ModePage.Add(CustomMessage('Installed'));
  ModePage.Add(CustomMessage('Portable'));
  if CompareText(ExpandConstant('{param:MODE|installed}'), 'portable') = 0 then
    ModePage.SelectedValueIndex := 1
  else
    ModePage.SelectedValueIndex := 0;
  InitializeEngines;
end;

function NextButtonClick(CurPageID: Integer): Boolean;
begin
  Result := True;
  if CurPageID = ModePage.ID then begin
    if ExpandConstant('{param:DIR|}') <> '' then
      WizardForm.DirEdit.Text := ExpandConstant('{param:DIR|}')
    else
      WizardForm.DirEdit.Text := DefaultDestination('');
  end;
  if CurPageID = wpSelectDir then RefreshEngines;
  if CurPageID = wpReady then Result := DownloadEngines;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := '';
  if not IsPortable and not IsAdminInstallMode then
    Result := CustomMessage('ElevationError')
  else if (IsPortable and FileExists(ExpandConstant('{app}\unins000.exe'))) or
    (not IsPortable and FileExists(ExpandConstant('{app}\portable.ini'))) then
    Result := CustomMessage('ModeConflict');
  if Result = '' then begin
    if not EnginesScanned then RefreshEngines;
    if not DownloadEngines then Result := CustomMessage('DownloadFailed');
  end;
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  if CurPageID = EnginePage.ID then begin RefreshEngines; EnginesDownloaded := False; end;
  if (CurPageID = wpFinished) and IsPortable then
    WizardForm.FinishedLabel.Caption := WizardForm.FinishedLabel.Caption + #13#10 + #13#10 + CustomMessage('EjectHint');
end;

[UninstallDelete]
Type: files; Name: "{app}\engines.ini"

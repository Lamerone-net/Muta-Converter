var
  EnginePage: TInputOptionWizardPage;
  EngineDownloadPage: TDownloadWizardPage;
  EnginePaths: array[0..2] of String;
  EnginesScanned, EnginesDownloaded: Boolean;
  ScannedDestination: String;
  ScannedPortable: Boolean;

function EngineName(Index: Integer): String;
begin
  case Index of
    0: Result := 'LibreOffice';
    1: Result := 'FFmpeg';
    2: Result := '7-Zip';
  end;
end;

function EngineKey(Index: Integer): String;
begin
  case Index of
    0: Result := 'libreoffice';
    1: Result := 'ffmpeg';
    2: Result := 'sevenzip';
  end;
end;

function EngineFile(Index: Integer): String;
begin
  case Index of
    0: Result := '{#Engine0File}';
    1: Result := '{#Engine1File}';
    2: Result := '{#Engine2File}';
  end;
end;

function EngineHash(Index: Integer): String;
begin
  case Index of
    0: Result := '{#Engine0Hash}';
    1: Result := '{#Engine1Hash}';
    2: Result := '{#Engine2Hash}';
  end;
end;

function EngineMiB(Index: Integer): String;
begin
  case Index of
    0: Result := '{#Engine0DownloadMiB}';
    1: Result := '{#Engine1DownloadMiB}';
    2: Result := '{#Engine2DownloadMiB}';
  end;
end;

function PrivateEngine(Index: Integer): String;
begin
  case Index of
    0: Result := ExpandConstant('{app}\engines\libreoffice\program\soffice.com');
    1: Result := ExpandConstant('{app}\engines\ffmpeg\bin\ffmpeg.exe');
    2: Result := ExpandConstant('{app}\engines\7zip\7z.exe');
  end;
  if not FileExists(Result) then Result := '';
end;

function ValidEngine(Path: String): Boolean;
var Source: String;
begin
  Result := (Path <> '') and FileExists(Path);
  if Result and (CompareText(ExtractFileName(Path), 'soffice.exe') = 0) then begin
    Source := GetIniString('Version', 'ProductSource', '', ExtractFilePath(Path) + 'version.ini');
    if Pos('AOO', Source) = 1 then
      Result := FileExists(ExtractFilePath(Path) + 'python.exe') and
        FileExists(ExtractFilePath(Path) + 'uno.py');
  end;
end;

function AppPath(Root: Integer; Command: String): String;
begin
  Result := '';
  RegQueryStringValue(Root, 'Software\Microsoft\Windows\CurrentVersion\App Paths\' + Command, '', Result);
  Result := RemoveQuotes(Result);
  if not ValidEngine(Result) then Result := '';
end;

function HostEngine(Index: Integer): String;
var Command, Candidate, Base: String;
  View: Integer;
begin
  case Index of
    0: Command := 'soffice.exe';
    1: Command := 'ffmpeg.exe';
    2: Command := '7z.exe';
  end;
  Result := FileSearch(Command, GetEnv('PATH'));
  if ValidEngine(Result) then exit;
  Result := AppPath(HKCU64, Command);
  if Result <> '' then exit;
  Result := AppPath(HKLM64, Command);
  if Result <> '' then exit;
  Result := AppPath(HKCU32, Command);
  if Result <> '' then exit;
  Result := AppPath(HKLM32, Command);
  if Result <> '' then exit;
  for View := 0 to 1 do begin
    if View = 0 then Base := ExpandConstant('{pf64}') else Base := ExpandConstant('{pf32}');
    case Index of
      0: Candidate := Base + '\LibreOffice\program\soffice.exe';
      1: Candidate := Base + '\ffmpeg\bin\ffmpeg.exe';
      2: Candidate := Base + '\7-Zip\7z.exe';
    end;
    if ValidEngine(Candidate) then begin Result := Candidate; exit; end;
  end;
  if Index = 0 then begin
    Candidate := ExpandConstant('{pf32}\OpenOffice 4\program\soffice.exe');
    if ValidEngine(Candidate) then begin Result := Candidate; exit; end;
    Candidate := ExpandConstant('{pf64}\OpenOffice 4\program\soffice.exe');
    if ValidEngine(Candidate) then begin Result := Candidate; exit; end;
  end;
  if Index = 1 then begin
    Candidate := ExpandConstant('{sd}\ffmpeg\bin\ffmpeg.exe');
    if ValidEngine(Candidate) then begin Result := Candidate; exit; end;
  end;
  if Index = 2 then begin
    if RegQueryStringValue(HKLM64, 'Software\7-Zip', 'Path', Base) then begin
      Candidate := AddBackslash(Base) + '7z.exe';
      if ValidEngine(Candidate) then begin Result := Candidate; exit; end;
    end;
    if RegQueryStringValue(HKLM32, 'Software\7-Zip', 'Path', Base) then begin
      Candidate := AddBackslash(Base) + '7z.exe';
      if ValidEngine(Candidate) then begin Result := Candidate; exit; end;
    end;
  end;
  Result := '';
end;

procedure RefreshEngines;
var Index: Integer; Status, DetectedName, OfficeSource: String;
begin
  if EnginesScanned and (ScannedDestination = ExpandConstant('{app}')) and
     (ScannedPortable = IsPortable) then exit;
  EnginesScanned := True;
  EnginesDownloaded := False;
  ScannedDestination := ExpandConstant('{app}');
  ScannedPortable := IsPortable;
  for Index := 0 to 2 do begin
    EnginePaths[Index] := '';
    if not IsPortable then EnginePaths[Index] := HostEngine(Index);
    if EnginePaths[Index] = '' then EnginePaths[Index] := PrivateEngine(Index);
    if EnginePaths[Index] = '' then Status := CustomMessage('EngineMissing')
    else begin
      DetectedName := EngineName(Index);
      OfficeSource := GetIniString('Version', 'ProductSource', '', ExtractFilePath(EnginePaths[Index]) + 'version.ini');
      if (Index = 0) and ((Pos('AOO', OfficeSource) = 1) or
        (Pos('openoffice', Lowercase(EnginePaths[Index])) > 0)) then DetectedName := 'OpenOffice';
      Status := FmtMessage(CustomMessage('EngineAvailable'), [DetectedName]) + #13#10 + EnginePaths[Index];
    end;
    EnginePage.CheckListBox.ItemCaption[Index] := FmtMessage(CustomMessage('EngineDownloadChoice'), [EngineName(Index), EngineMiB(Index)]) + #13#10 + Status;
    EnginePage.Values[Index] := EnginePaths[Index] = '';
    if not IsPortable and (CompareText(ExpandConstant('{param:ENGINES|auto}'), 'none') = 0) then
      EnginePage.Values[Index] := False;
    EnginePage.CheckListBox.ItemEnabled[Index] := not IsPortable;
  end;
end;

function NeedEngineDownload(Index: Integer): Boolean;
begin
  Result := EnginesScanned and EnginePage.Values[Index];
end;

procedure InitializeEngines;
begin
  EnginePage := CreateInputOptionPage(wpSelectDir, CustomMessage('EnginesTitle'),
    CustomMessage('EnginesDescription'), CustomMessage('EnginesHint'), False, False);
  EnginePage.Add('LibreOffice');
  EnginePage.Add('FFmpeg');
  EnginePage.Add('7-Zip');
  EnginePage.CheckListBox.MinItemHeight := ScaleY(60);
  EngineDownloadPage := CreateDownloadPage(SetupMessage(msgWizardPreparing), CustomMessage('DownloadingEngines'), nil);
  EngineDownloadPage.ShowBaseNameInsteadOfUrl := True;
end;

function DownloadEngines: Boolean;
var Index: Integer; LocalFile, TempFile: String; NeedsNetwork: Boolean;
begin
  Result := False;
  if EnginesDownloaded then begin Result := True; exit; end;
  if not EnginesScanned then RefreshEngines;
  EngineDownloadPage.Clear;
  NeedsNetwork := False;
  try
    for Index := 0 to 2 do if NeedEngineDownload(Index) then begin
      TempFile := ExpandConstant('{tmp}\') + EngineFile(Index);
      LocalFile := ExpandConstant('{src}\') + EngineFile(Index);
      if FileExists(LocalFile) then begin
        if CompareText(GetSHA256OfFile(LocalFile), EngineHash(Index)) <> 0 then
          RaiseException(CustomMessage('EngineHashError') + ' ' + EngineFile(Index));
        if not CopyFile(LocalFile, TempFile, False) then
          RaiseException(CustomMessage('DownloadFailed'));
      end else begin
        NeedsNetwork := True;
        EngineDownloadPage.Add('https://github.com/Lamerone-net/Muta-Converter/releases/download/v{#AppVersion}/' + EngineFile(Index),
          EngineFile(Index), EngineHash(Index));
      end;
    end;
    if NeedsNetwork then begin
      if WizardSilent and (ExpandConstant('{param:DOWNLOADENGINES|0}') <> '1') then
        RaiseException(CustomMessage('SilentDownloadConsent'));
      EngineDownloadPage.Show;
      try EngineDownloadPage.Download;
      finally EngineDownloadPage.Hide; end;
    end;
    EnginesDownloaded := True;
    Result := True;
  except
    if not EngineDownloadPage.AbortedByUser then
      SuppressibleMsgBox(GetExceptionMessage, mbCriticalError, MB_OK, IDOK);
  end;
end;

procedure SaveEnginePaths;
var Index: Integer; Destination, Value: String; Lines: TArrayOfString;
begin
  // Called immediately before configure/menu registration, never after [Run].
  if IsPortable then exit;
  Destination := ExpandConstant('{app}\engines.ini');
  SetArrayLength(Lines, 4);
  Lines[0] := '[Engines]';
  for Index := 0 to 2 do begin
    Value := EnginePaths[Index];
    if NeedEngineDownload(Index) then Value := '';
    if Value = PrivateEngine(Index) then Value := '';
    Lines[Index + 1] := EngineKey(Index) + '=' + Value;
  end;
  if not SaveStringsToUTF8File(Destination, Lines, False) then
    RaiseException(CustomMessage('DownloadFailed'));
end;

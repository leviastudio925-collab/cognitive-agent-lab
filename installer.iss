#ifndef EngineDir
  #define EngineDir GetEnv("LOCALAPPDATA") + "\Programs\Ollama"
#endif
#ifndef VoiceDir
  #define VoiceDir GetEnv("LOCALAPPDATA") + "\CognitiveAgentLab\models\whisper-small"
#endif

#ifndef KokoroDir
  #define KokoroDir GetEnv("LOCALAPPDATA") + "\CognitiveAgentLab\models\kokoro-int8-multi-lang-v1_0"
#endif

#ifndef StreamAsrDir
  #define StreamAsrDir GetEnv("LOCALAPPDATA") + "\CognitiveAgentLab\models\zipformer-zh-en"
#endif

#ifdef Lite
  #define ProductId "CognitiveAgentLab.Lite"
  #define ProductTitle "Cognitive Agent Lab Lite"
  #define AppFolder "CognitiveAgentLabLite"
  #define PackageTitle "CognitiveAgentLab-0.5.3-Lite-Setup"
#else
  #define ProductId "CognitiveAgentLab.Local"
  #define ProductTitle "Cognitive Agent Lab"
  #define AppFolder "CognitiveAgentLab"
  #define PackageTitle "CognitiveAgentLab-0.5.3-Setup"
#endif

[Setup]
AppId={#ProductId}
AppName={#ProductTitle}
AppVersion=0.5.3
DefaultDirName={localappdata}\Programs\{#AppFolder}
DisableDirPage=no
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
OutputDir=release
OutputBaseFilename={#PackageTitle}
Compression=lzma2/fast
SolidCompression=no
UninstallDisplayIcon={app}\CognitiveAgentLab.exe
CloseApplications=yes

[Files]
Source: "licenses\*.txt"; DestDir: "{app}\licenses"; Flags: ignoreversion
#ifdef Lite
Source: "dist\CognitiveAgentLab\*"; DestDir: "{app}"; Excludes: "*.onnx,*.bin,*.gguf,*.safetensors,*.pt,*.pth,*.tflite"; Flags: ignoreversion recursesubdirs createallsubdirs
#else
Source: "dist\CognitiveAgentLab\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

Source: "{#EngineDir}\ollama.exe"; DestDir: "{app}\engine"; Flags: ignoreversion
Source: "{#EngineDir}\lib\ollama\*"; DestDir: "{app}\engine\lib\ollama"; Flags: ignoreversion
Source: "{#EngineDir}\lib\ollama\cuda_v13\*"; DestDir: "{app}\engine\lib\ollama\cuda_v13"; Flags: ignoreversion recursesubdirs
Source: "{#KokoroDir}\*"; DestDir: "{app}\voices\kokoro-int8-multi-lang-v1_0"; Flags: ignoreversion
Source: "{#StreamAsrDir}\tokens.txt"; DestDir: "{app}\models\zipformer-zh-en"; Flags: ignoreversion
Source: "{#StreamAsrDir}\encoder-epoch-99-avg-1.int8.onnx"; DestDir: "{app}\models\zipformer-zh-en"; Flags: ignoreversion
Source: "{#StreamAsrDir}\decoder-epoch-99-avg-1.int8.onnx"; DestDir: "{app}\models\zipformer-zh-en"; Flags: ignoreversion
Source: "{#StreamAsrDir}\joiner-epoch-99-avg-1.int8.onnx"; DestDir: "{app}\models\zipformer-zh-en"; Flags: ignoreversion
Source: "{#VoiceDir}\model.bin"; DestDir: "{localappdata}\CognitiveAgentLab\models\whisper-small"; Flags: onlyifdoesntexist uninsneveruninstall
Source: "{#VoiceDir}\config.json"; DestDir: "{localappdata}\CognitiveAgentLab\models\whisper-small"; Flags: onlyifdoesntexist uninsneveruninstall
Source: "{#VoiceDir}\tokenizer.json"; DestDir: "{localappdata}\CognitiveAgentLab\models\whisper-small"; Flags: onlyifdoesntexist uninsneveruninstall
Source: "{#VoiceDir}\vocabulary.txt"; DestDir: "{localappdata}\CognitiveAgentLab\models\whisper-small"; Flags: onlyifdoesntexist uninsneveruninstall
Source: "prepare_voice.ps1"; DestDir: "{app}"; Flags: ignoreversion
#endif
Source: "{code:ChosenIcon}"; DestDir: "{app}"; DestName: "desktop-shortcut.ico"; Flags: external ignoreversion; Tasks: desktopicon; Check: CopyCustomIcon

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"; Flags: unchecked

[Icons]
Name: "{userprograms}\{#ProductTitle}"; Filename: "{app}\CognitiveAgentLab.exe"
Name: "{userdesktop}\{#ProductTitle}"; Filename: "{app}\CognitiveAgentLab.exe"; IconFilename: "{code:ShortcutIcon}"; Tasks: desktopicon

[InstallDelete]
Type: files; Name: "{userdesktop}\{#ProductTitle}.lnk"; Tasks: not desktopicon; Check: IsLabShortcut

[Run]
Filename: "{app}\CognitiveAgentLab.exe"; Description: "Open Cognitive Agent Lab"; Flags: postinstall nowait skipifsilent

[Code]
var
  IconPage: TInputFileWizardPage;

procedure InitializeWizard;
begin
  IconPage := CreateInputFilePage(wpSelectTasks, '桌面图标', '选择桌面快捷方式的图标',
    '留空可使用程序默认图标，也可以选择本机的 .ico 文件。');
  IconPage.Add('图标文件（可选）', 'Windows 图标 (*.ico)|*.ico', '.ico');
  if FileExists(GetPreviousData('DesktopIconFile', '')) then
    IconPage.Values[0] := GetPreviousData('DesktopIconFile', '');
end;

function ShouldSkipPage(PageID: Integer): Boolean;
begin
  Result := (PageID = IconPage.ID) and not WizardIsTaskSelected('desktopicon');
end;

function ChosenIcon(Param: String): String;
begin
  Result := Trim(IconPage.Values[0]);
end;

function NextButtonClick(CurPageID: Integer): Boolean;
var
  IconPath: String;
begin
  Result := True;
  if CurPageID <> IconPage.ID then Exit;
  IconPath := ChosenIcon('');
  if IconPath = '' then Exit;
  Result := FileExists(IconPath) and (CompareText(ExtractFileExt(IconPath), '.ico') = 0);
  if not Result then MsgBox('请选择存在的 .ico 文件，或清空以使用默认图标。', mbError, MB_OK);
end;

function CopyCustomIcon: Boolean;
begin
  Result := (ChosenIcon('') <> '') and
    (CompareText(ChosenIcon(''), ExpandConstant('{app}\desktop-shortcut.ico')) <> 0);
end;

function ShortcutIcon(Param: String): String;
begin
  if ChosenIcon('') <> '' then Result := ExpandConstant('{app}\desktop-shortcut.ico')
  else Result := ExpandConstant('{app}\CognitiveAgentLab.exe');
end;

procedure RegisterPreviousData(PreviousDataKey: Integer);
begin
  SetPreviousData(PreviousDataKey, 'InstalledExecutable', ExpandConstant('{app}\CognitiveAgentLab.exe'));
  if WizardIsTaskSelected('desktopicon') and (ChosenIcon('') <> '') then
    SetPreviousData(PreviousDataKey, 'DesktopIconFile', ShortcutIcon(''))
  else SetPreviousData(PreviousDataKey, 'DesktopIconFile', '');
end;

function IsLabShortcut: Boolean;
var
  LinkPath, Target: String;
  Shell, Link: Variant;
begin
  Result := False;
  LinkPath := ExpandConstant('{userdesktop}\{#ProductTitle}.lnk');
  if not FileExists(LinkPath) then Exit;
  try
    Shell := CreateOleObject('WScript.Shell');
    Link := Shell.CreateShortcut(LinkPath);
    Target := Link.TargetPath;
    Result := (Target <> '') and
      ((CompareText(Target, ExpandConstant('{app}\CognitiveAgentLab.exe')) = 0) or
       (CompareText(Target, GetPreviousData('InstalledExecutable', '')) = 0));
  except
    Log('Could not verify the desktop shortcut target.');
  end;
end;

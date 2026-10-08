#ifndef BioGuardProjectRoot
#define BioGuardProjectRoot SourcePath + "\..\.."
#endif

; AD BioGuard — Inno Setup installer
; Inno Setup 6+ kerak

#define MyAppName      "AD BioGuard"
#ifndef MyAppVersion
#define MyAppVersion Trim(FileRead(FileOpen(BioGuardProjectRoot + "\releases\windows\VERSION")))
#endif
#define MyAppPublisher "AD Systems"
#define MyAppExeName   "BioGuard.exe"
#define MyBuildDir     BioGuardProjectRoot + "\dist\BioGuard"

[Setup]
AppId={{A1B2C3D4-E5F6-7890-ABCD-EF1234567890}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\AD BioGuard
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=admin
OutputDir={#BioGuardProjectRoot}\installer_output
OutputBaseFilename=BioGuard_Setup_v{#MyAppVersion}
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
MinVersion=10.0
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
CloseApplications=yes
CloseApplicationsFilter=BioGuard.exe

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"

[Tasks]
Name: "desktopicon"; Description: "Desktop shortcut yaratish"; Flags: checkedonce

[Files]
Source: "{#MyBuildDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}";       Filename: "{app}\{#MyAppExeName}"
Name: "{group}\Uninstall BioGuard"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Registry]
Root: HKLM; Subkey: "SOFTWARE\Microsoft\Windows\CurrentVersion\Run"; \
  ValueType: string; ValueName: "ADBioGuard"; \
  ValueData: """{app}\{#MyAppExeName}"""; Flags: uninsdeletevalue

Root: HKCU; Subkey: "SOFTWARE\Microsoft\Windows\CurrentVersion\Run"; \
  ValueType: string; ValueName: "ADBioGuard"; \
  ValueData: """{app}\{#MyAppExeName}"""; Flags: uninsdeletevalue

Root: HKLM; Subkey: "SOFTWARE\AD BioGuard"; \
  ValueType: string; ValueName: "InstallPath"; \
  ValueData: "{app}"; Flags: uninsdeletekey

[Run]
Filename: "{app}\{#MyAppExeName}"; \
  Description: "AD BioGuard ni hozir ishga tushirish"; \
  Flags: nowait postinstall skipifsilent runascurrentuser

[UninstallRun]
Filename: "taskkill"; Parameters: "/f /im {#MyAppExeName}"; Flags: runhidden

[Code]

// ── Yordamchi: registry dan qiymat olish ─────────────────────────
function GetRegistryValue(const SubKey, ValueName: string): string;
begin
  if not RegQueryStringValue(HKEY_LOCAL_MACHINE, SubKey, ValueName, Result) then
    Result := '';
end;

// ── Device UUID va Windows License ───────────────────────────────
function GetDeviceUUID(): string;
begin
  Result := GetRegistryValue(
    'SOFTWARE\Microsoft\Cryptography', 'MachineGuid');
end;

function GetWindowsLicense(): string;
begin
  Result := GetRegistryValue(
    'SOFTWARE\Microsoft\Windows NT\CurrentVersion', 'ProductId');
end;

// ── Serverga HTTP POST so'rov ─────────────────────────────────────
// WinHTTP orqali server bilan muloqot
function HttpPost(const Url, JsonBody: string; out ResponseText: string): Integer;
var
  WinHttp: Variant;
begin
  Result := 0;
  ResponseText := '';
  try
    WinHttp := CreateOleObject('WinHttp.WinHttpRequest.5.1');
    WinHttp.Open('POST', Url, False);
    WinHttp.SetRequestHeader('Content-Type', 'application/json');
    WinHttp.SetTimeouts(10000, 10000, 15000, 15000);
    WinHttp.Send(JsonBody);
    Result := WinHttp.Status;
    ResponseText := WinHttp.ResponseText;
  except
    Result := 0;
    ResponseText := 'Connection error';
  end;
end;

// ── 1-QADAM: PC serverda ro'yxatdami? ────────────────────────────
function CheckPCRegistered(const UUID, License: string): Boolean;
var
  Url, JsonBody, Response: string;
  StatusCode: Integer;
begin
  Result := False;
  Url := 'https://sibilantly-penanceless-young.ngrok-free.dev/api/agent/check-pc/';
  JsonBody := '{"device_uuid":"' + UUID + '","windows_license":"' + License + '"}';

  StatusCode := HttpPost(Url, JsonBody, Response);

  if StatusCode = 200 then
    Result := True
  else if StatusCode = 0 then
  begin
    // Server bilan bog'lanib bo'lmadi
    MsgBox(
      'Server bilan bog''lanib bo''lmadi.' + #13#10 +
      'Internet aloqasini tekshiring va qayta urinib ko''ring.' + #13#10#13#10 +
      'URL: ' + Url,
      mbError, MB_OK);
  end
  else
  begin
    // 403, 404 — PC ro'yxatda yo'q
    MsgBox(
      'Bu PC serverda ro''yxatdan o''tmagan!' + #13#10#13#10 +
      'O''rnatishdan oldin IT administrator serverga' + #13#10 +
      'quyidagi ma''lumotlarni kiritishi kerak:' + #13#10#13#10 +
      'Device UUID: ' + UUID + #13#10 +
      'Windows License: ' + License + #13#10#13#10 +
      'Muammo hal bo''lgandan so''ng qayta o''rnating.',
      mbError, MB_OK);
  end;
end;

// ── 2-QADAM: Activation Code tekshirish ──────────────────────────
var
  ActivationCodePage: TInputQueryWizardPage;

procedure InitializeWizard();
begin
  ActivationCodePage := CreateInputQueryPage(
    wpWelcome,
    'Aktivatsiya',
    'Activation Code kiriting',
    'IT administrator tomonidan berilgan bir martalik kodni kiriting:');
  ActivationCodePage.Add('Activation Code:', False);
end;

function ValidateActivationCode(
  const UUID, License, Code: string): Boolean;
var
  Url, JsonBody, Response: string;
  StatusCode: Integer;
begin
  Result := False;
  Url := 'https://sibilantly-penanceless-young.ngrok-free.dev/api/agent/validate-code/';
  JsonBody := '{"device_uuid":"' + UUID +
              '","windows_license":"' + License +
              '","activation_code":"' + Code + '"}';

  StatusCode := HttpPost(Url, JsonBody, Response);

  if StatusCode = 200 then
    Result := True
  else if StatusCode = 400 then
    MsgBox('Activation Code noto''g''ri yoki muddati tugagan!' + #13#10 +
           'IT administratordan yangi kod so''rang.', mbError, MB_OK)
  else if StatusCode = 409 then
    MsgBox('Bu Activation Code allaqachon ishlatilgan!' + #13#10 +
           'Bir martalik kod qayta ishlatib bo''lmaydi.', mbError, MB_OK)
  else
    MsgBox('Server xatosi (' + IntToStr(StatusCode) + '). Qayta urinib ko''ring.',
           mbError, MB_OK);
end;

// ── Wizard sahifalarini boshqarish ────────────────────────────────
function NextButtonClick(CurPageID: Integer): Boolean;
var
  UUID, License, Code: string;
begin
  Result := True;

  // Birinchi "Next" bosilganda — PC ro'yxatini tekshir
  if CurPageID = wpWelcome then
  begin
    UUID    := GetDeviceUUID();
    License := GetWindowsLicense();

    if UUID = '' then
    begin
      MsgBox('Device UUID aniqlanmadi. IT administratorga murojaat qiling.',
             mbError, MB_OK);
      Result := False;
      Exit;
    end;

    if not CheckPCRegistered(UUID, License) then
    begin
      Result := False;
      Exit;
    end;
  end;

  // Activation Code sahifasida — kodni tekshir
  if CurPageID = ActivationCodePage.ID then
  begin
    Code := Trim(ActivationCodePage.Values[0]);
    if Code = '' then
    begin
      MsgBox('Activation Code bo''sh bo''lishi mumkin emas!', mbError, MB_OK);
      Result := False;
      Exit;
    end;

    UUID    := GetDeviceUUID();
    License := GetWindowsLicense();

    if not ValidateActivationCode(UUID, License, Code) then
    begin
      Result := False;
      Exit;
    end;
  end;
end;

// ── O'rnatishdan keyin ────────────────────────────────────────────
procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
  begin
    ForceDirectories(ExpandConstant('{app}\.webview_data'));
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usPostUninstall then
  begin
    // Webview cache
    DelTree(ExpandConstant('{app}\.webview_data'), True, True, True);
    DelTree(ExpandConstant('{localappdata}\AD BioGuard'), True, True, True);
    // APPDATA\ADBioGuard — sertifikat, parollar, uuid, peers — HAMMASI o'chiriladi
    // Qayta o'rnatilganda yangidan aktivatsiya va admin parol so'raladi
    DelTree(ExpandConstant('{userappdata}\ADBioGuard'), True, True, True);
  end;
end;

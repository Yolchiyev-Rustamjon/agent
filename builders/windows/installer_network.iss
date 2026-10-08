// Asynchronous pre-install checks. Never block the wizard while waiting.
// Inno Setup 6 hosts 32-bit Pascal Script, even for x64 application packages.
function SetTimer(hWnd, nIDEvent, uElapse: Longword; lpTimerFunc: Longword): Longword;
  external 'SetTimer@user32.dll stdcall';
function KillTimer(hWnd, nIDEvent: Longword): Bool;
  external 'KillTimer@user32.dll stdcall';
function GetTickCount(): DWORD;
  external 'GetTickCount@kernel32.dll stdcall';

var
  ActivationCodePage: TInputQueryWizardPage;
  PendingRequest: Variant;
  RequestTimer: Longword;
  RequestStarted: DWORD;
  RequestBusy, Polling, PCRegistered: Boolean;
  RequestPage: Integer;
  PendingCode, ApprovedCode: string;
  NetworkStatus: TNewStaticText;

procedure SetNetworkStatus(const Text: string);
begin
  NetworkStatus.Caption := Text;
end;

procedure StopPendingRequest();
begin
  RequestBusy := False;
  if RequestTimer <> 0 then
  begin
    KillTimer(0, RequestTimer);
    RequestTimer := 0;
  end;
  try
    if not VarIsEmpty(PendingRequest) then
      PendingRequest.Abort();
  except
    // Cancellation must remain possible even if WinHTTP already failed.
  end;
  PendingRequest := Unassigned;
  WizardForm.NextButton.Enabled := True;
  WizardForm.BackButton.Enabled := WizardForm.CurPageID <> wpWelcome;
  ActivationCodePage.Edits[0].Enabled := True;
end;

procedure PollRequest(Arg1, Arg2, Arg3, Arg4: Longword);
var
  Complete: Boolean;
  Status: Integer;
  Elapsed: DWORD;
begin
  if (not RequestBusy) or Polling then
    Exit;
  Polling := True;
  try
    try
      Elapsed := Arg4 - RequestStarted;
      Complete := PendingRequest.WaitForResponse(0);
      if not Complete then
      begin
        if Elapsed >= 30000 then
        begin
          StopPendingRequest();
          SetNetworkStatus('Server javob bermadi. Qayta urining yoki Cancel bilan yoping.');
        end;
        Exit;
      end;
      Status := PendingRequest.Status;
      StopPendingRequest();
      if Status = 200 then
      begin
        if RequestPage = wpWelcome then
          PCRegistered := True
        else
          ApprovedCode := PendingCode;
        SetNetworkStatus('Tekshiruv muvaffaqiyatli. Davom etish uchun Next tugmasini bosing.');
      end
      else if (Status = 400) and (RequestPage = ActivationCodePage.ID) then
        SetNetworkStatus('Activation Code noto''g''ri yoki muddati tugagan. Qayta urining yoki Cancel bilan yoping.')
      else if (Status = 409) and (RequestPage = ActivationCodePage.ID) then
        SetNetworkStatus('Activation Code ishlatilgan. Yangi kod kiriting yoki Cancel bilan yoping.')
      else
        SetNetworkStatus('Server tekshiruvni rad etdi (' + IntToStr(Status) + '). Qayta urining yoki Cancel bilan yoping.');
    except
      StopPendingRequest();
      SetNetworkStatus('Server bilan bog''lanib bo''lmadi. Qayta urining yoki Cancel bilan yoping.');
    end;
  finally
    Polling := False;
  end;
end;

procedure BeginRequest(const Url, JsonBody: string; PageID: Integer);
begin
  RequestPage := PageID;
  RequestStarted := GetTickCount();
  RequestBusy := True;
  WizardForm.NextButton.Enabled := False;
  WizardForm.BackButton.Enabled := False;
  ActivationCodePage.Edits[0].Enabled := False;
  WizardForm.CancelButton.Visible := True;
  WizardForm.CancelButton.Enabled := True;
  SetNetworkStatus('Server tekshirilmoqda... Cancel bilan bekor qilish mumkin.');
  try
    PendingRequest := CreateOleObject('WinHttp.WinHttpRequest.5.1');
    PendingRequest.Open('POST', Url, True);
    PendingRequest.SetRequestHeader('Content-Type', 'application/json');
    PendingRequest.SetRequestHeader('ngrok-skip-browser-warning', 'true');
    PendingRequest.SetTimeouts(5000, 5000, 10000, 10000);
    PendingRequest.Send(JsonBody);
    RequestTimer := SetTimer(0, 0, 250, CreateCallback(@PollRequest));
    if RequestTimer = 0 then
      RaiseException('Cannot create request timer');
  except
    StopPendingRequest();
    SetNetworkStatus('So''rov yuborilmadi. Qayta urining yoki Cancel bilan yoping.');
  end;
end;

procedure InitializeWizard();
begin
  PendingRequest := Unassigned;
  ActivationCodePage := CreateInputQueryPage(wpWelcome, 'Aktivatsiya',
    'Activation Code kiriting', 'IT administrator bergan bir martalik kodni kiriting:');
  ActivationCodePage.Add('Activation Code:', False);
  NetworkStatus := TNewStaticText.Create(WizardForm);
  NetworkStatus.Parent := WizardForm;
  NetworkStatus.Left := WizardForm.Bevel.Left + ScaleX(12);
  NetworkStatus.Top := WizardForm.Bevel.Top - ScaleY(42);
  NetworkStatus.Width := WizardForm.ClientWidth - ScaleX(24);
  NetworkStatus.Height := ScaleY(38);
  NetworkStatus.AutoSize := False;
  NetworkStatus.WordWrap := True;
  WizardForm.CancelButton.Visible := True;
  WizardForm.CancelButton.Enabled := True;
end;

function NextButtonClick(CurPageID: Integer): Boolean;
var
  UUID, License, Code, Url, JsonBody: string;
begin
  Result := False;
  if RequestBusy then
    Exit;
  if CurPageID = wpWelcome then
  begin
    if PCRegistered then
    begin
      Result := True;
      Exit;
    end;
    UUID := GetDeviceUUID();
    License := GetWindowsLicense();
    if UUID = '' then
    begin
      SetNetworkStatus('Device UUID aniqlanmadi. Cancel bilan yoping va IT administratorga murojaat qiling.');
      Exit;
    end;
    Url := 'https://sibilantly-penanceless-young.ngrok-free.dev/api/agent/check-pc/';
    JsonBody := '{"device_uuid":"' + UUID + '","windows_license":"' + License + '"}';
    BeginRequest(Url, JsonBody, CurPageID);
    Exit;
  end;
  if CurPageID = ActivationCodePage.ID then
  begin
    Code := Trim(ActivationCodePage.Values[0]);
    if Code = '' then
    begin
      SetNetworkStatus('Activation Code kiriting yoki Cancel bilan yoping.');
      Exit;
    end;
    if Code = ApprovedCode then
    begin
      Result := True;
      Exit;
    end;
    PendingCode := Code;
    UUID := GetDeviceUUID();
    License := GetWindowsLicense();
    Url := 'https://sibilantly-penanceless-young.ngrok-free.dev/api/agent/validate-code/';
    JsonBody := '{"device_uuid":"' + UUID + '","windows_license":"' + License +
      '","activation_code":"' + Code + '"}';
    BeginRequest(Url, JsonBody, CurPageID);
    Exit;
  end;
  Result := True;
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  NetworkStatus.Visible := (CurPageID = wpWelcome) or (CurPageID = ActivationCodePage.ID);
  SetNetworkStatus('');
end;

procedure CancelButtonClick(CurPageID: Integer; var Cancel, Confirm: Boolean);
begin
  if (CurPageID = wpWelcome) or (CurPageID = ActivationCodePage.ID) then
  begin
    StopPendingRequest();
    Cancel := True;
    Confirm := False;
  end;
end;

procedure DeinitializeSetup();
begin
  // Wizard may never have been created (e.g. user cancelled at the startup prompt).
  if RequestBusy or (RequestTimer <> 0) then
    StopPendingRequest();
end;

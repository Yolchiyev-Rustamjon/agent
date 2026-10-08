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
AllowCancelDuringInstall=yes
DisableWelcomePage=no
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
Filename: "{app}\{#MyAppExeName}"; Parameters: "--installer-activation"; \
  StatusMsg: "Org token orqali aktivatsiya..."; Flags: skipifsilent runasoriginaluser
Filename: "{app}\{#MyAppExeName}"; \
  Description: "AD BioGuard ni hozir ishga tushirish"; \
  Flags: nowait postinstall skipifsilent runasoriginaluser

[UninstallRun]
Filename: "taskkill"; Parameters: "/f /im {#MyAppExeName}"; Flags: runhidden

[Code]

// runasoriginaluser preserves the original desktop identity through UAC.
// Start Setup from the unelevated desktop; already elevated Setup cannot recover
// the original user. In that case defer enrollment and launch from the desktop.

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

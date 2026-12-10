; Inno Setup 脚本：验证码助手 安装包
;
; 设计原则（针对杀毒软件误报）：
;   1) 默认装到用户目录 %LOCALAPPDATA%\Programs，不碰 Program Files
;   2) 自启用 HKCU（当前用户），不写 HKLM
;   3) 不注册任何 COM/服务/驱动
;   这样安装过程不修改"系统运行的重要文件"，360/Defender 的拦截会少很多。
;
; 编译：ISCC.exe installer.iss
;   指定版本：ISCC.exe /DAppVersion=1.2.4 installer.iss
;   （当前只出 x64 一版；产物在 dist_installer\ 里）

#define AppName "验证码助手"
#define AppNameEn "CodeHelper"
#define AppPublisher "Stian-X"
#define AppExeName "CodeHelper.exe"
#define Arch "x64"

; 版本号由 CI 从 tag 注入（/DAppVersion=x.y.z）。
; 没传的时候用这个占位值，避免又出现「文件名 1.2.3、内部写着 1.2.0」的漂移。
#ifndef AppVersion
  #define AppVersion "0.0.0-dev"
#endif

[Setup]
AppId={{B7F3C1A2-9D4E-4A8B-9C6D-2E5F8A1B3C7D}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppPublisher}
; 默认装用户目录：无需管理员、不碰系统目录
DefaultDirName={localappdata}\Programs\{#AppNameEn}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
OutputBaseFilename=CodeHelper-Setup-{#AppVersion}-{#Arch}
; 输出到仓库内的 dist_installer\ —— CI 里就是从这个相对路径取产物
OutputDir=dist_installer
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode={#Arch}compatible
ArchitecturesAllowed={#Arch}compatible
UninstallDisplayIcon={app}\{#AppExeName}
SetupIconFile=app_icon.ico
LicenseFile=LICENSE
; 不需要管理员权限（默认）
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog

[Languages]
Name: "chinesesimp"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "autostart"; Description: "开机时自动在后台启动（推荐）"; GroupDescription: "附加任务:"; Flags: checkedonce
Name: "desktopicon"; Description: "创建桌面快捷方式"; GroupDescription: "附加任务:"; Flags: unchecked
; 经典版 Outlook：三选一（exclusive 让它们变成单选，默认"不需要"）
Name: "olnone"; Description: "不需要（我已经装了经典版 Outlook）"; \
    GroupDescription: "经典版 Outlook（读邮件必需，三选一）:"; Flags: exclusive
Name: "installoutlook"; Description: "用内置安装包自动安装（约需联网下载 1GB）"; \
    GroupDescription: "经典版 Outlook（读邮件必需，三选一）:"; Flags: exclusive unchecked
Name: "outlooklink"; Description: "我不装，只给我微软官方下载地址"; \
    GroupDescription: "经典版 Outlook（读邮件必需，三选一）:"; Flags: exclusive unchecked

[Files]
Source: "dist\CodeHelper\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
; 说明文档照常装进去，但不再在完成页给"查看"勾选框
Source: "说明.md"; DestDir: "{app}"; Flags: ignoreversion
; 第三方组件声明（PySide6 的 LGPL 要求分发二进制时附上许可说明）
Source: "THIRD-PARTY-NOTICES.md"; DestDir: "{app}"; Flags: ignoreversion
; 微软官方引导器再放一份到根目录，方便安装脚本和程序都能找到
Source: "dist\CodeHelper\_internal\OutlookClassicSetup.exe"; DestDir: "{app}"; \
    Flags: ignoreversion skipifsourcedoesntexist

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExeName}"
Name: "{group}\卸载 {#AppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExeName}"; Tasks: desktopicon

; 自启写当前用户（HKCU），不动 HKLM
[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; \
    ValueType: string; ValueName: "{#AppNameEn}"; ValueData: """{app}\{#AppExeName}"""; \
    Flags: uninsdeletevalue; Tasks: autostart

[Run]
Filename: "{app}\{#AppExeName}"; Description: "立即启动 {#AppName}"; \
    Flags: nowait postinstall skipifsilent

; 选了「用内置安装包自动安装」→ 直接跑微软官方引导器
; 引导器是可选的（构建时可能下载不下来），没有就跳过，
; 用户可以之后从程序里选「自己去官网下载」
Filename: "{app}\OutlookClassicSetup.exe"; \
    Description: "安装经典版 Outlook（约需联网下载 1GB）"; \
    Parameters: ""; Flags: waituntilterminated; Tasks: installoutlook; \
    Check: FileExists(ExpandConstant('{app}\OutlookClassicSetup.exe'))

; 选了「只给我官方地址」→ 安装完成后打开微软官方下载页
Filename: "https://support.microsoft.com/zh-cn/outlook/install-or-reinstall-classic-outlook-on-a-windows-pc"; \
    Description: "打开微软官方的经典版 Outlook 下载页"; \
    Flags: shellexec nowait postinstall; Tasks: outlooklink

; 卸载前先掐掉正在运行的程序。
; 不杀的话，CodeHelper.exe 还占着文件，卸载器删不掉 {app} 目录，
; 而且进程本身会继续在后台跑 —— 这就是"卸载了还在后台"的原因。
; 只杀本程序自己的进程，不动用户自己开着的 Outlook。
[UninstallRun]
Filename: "{sys}\taskkill.exe"; Parameters: "/F /IM {#AppExeName}"; \
    Flags: runhidden; RunOnceId: "StopCodeHelper"

[UninstallDelete]
Type: filesandordirs; Name: "{app}"
Type: filesandordirs; Name: "{app}\logs"
; 开机启动文件夹里的快捷方式（程序内"开机自启"开关创建的）
Type: files; Name: "{userappdata}\Microsoft\Windows\Start Menu\Programs\Startup\Outlook验证码助手.lnk"
; 记录"本程序拉起来的 Outlook"那个 pid 的文件
Type: files; Name: "{userappdata}\OutlookCodeHelper\outlook_owned.pid"

[Code]
{ 关掉「本程序自己拉起来的」那个 Outlook 进程。
  程序被强杀时来不及自己收尾，OUTLOOK.EXE 会一直挂着，
  Office 就会提示「文件正在使用」—— 这个函数在卸载时兜底清理。 }
function KillOwnedOutlook(): Boolean;
var
  PidFile: String;
  Cmd: String;
  RC: Integer;
begin
  Result := False;
  PidFile := ExpandConstant('{userappdata}\OutlookCodeHelper\outlook_owned.pid');
  if not FileExists(PidFile) then Exit;

  { pid 文件里就一个数字。用 PowerShell 读出来并结束那个进程，
    只关「本程序自己拉起来的」那一个，用户自己开着的 Outlook 不受影响。 }
  Cmd := '$p = Get-Content -LiteralPath ''' + PidFile + ''' -ErrorAction SilentlyContinue; '
      + 'if ($p) { Stop-Process -Id $p -Force -ErrorAction SilentlyContinue }';
  Exec(ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe'),
       '-NoProfile -NonInteractive -ExecutionPolicy Bypass -Command "' + Cmd + '"',
       '', SW_HIDE, ewWaitUntilTerminated, RC);
  Result := (RC = 0);
end;

{ 卸载时顺便清掉用户数据里的自启快捷方式 }
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  Lnk: String;
begin
  if CurUninstallStep = usPostUninstall then
  begin
    Lnk := ExpandConstant('{userappdata}\Microsoft\Windows\Start Menu\Programs\Startup\Outlook验证码助手.lnk');
    if FileExists(Lnk) then DeleteFile(Lnk);
    { 自启注册表项也兜底清一次，不管当初装的时候有没有勾那个任务 }
    RegDeleteValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', '{#AppNameEn}');
  end;
end;

function InitializeUninstall: Boolean;
var
  Res: Integer;
begin
  { 顺序很重要：先结束本程序（否则它可能又把 Outlook 拉起来），
    再关掉「本程序拉起来的」那个 Outlook，
    否则 Office 卸载经典版 Outlook 时会提示文件被占用 }
  Exec(ExpandConstant('{sys}\taskkill.exe'),
       '/F /IM {#AppExeName}', '', SW_HIDE, ewWaitUntilTerminated, Res);
  Sleep(1500);
  KillOwnedOutlook;
  Result := True;
end;

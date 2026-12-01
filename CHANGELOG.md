# 更新日志

本文件记录每个版本的变化。

格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)，
版本号遵循 [语义化版本](https://semver.org/lang/zh-CN/)。

---

## [未发布]

### 计划中

- 支持 ARM64（目前只出 x64）

---

## [1.2.4] - 2026-12-01

### 修复

- **卡片「来源」一栏永远是空的**：Outlook 客户端模式下从来没填过发件人，
  现在补上 `SenderName`（读不到时退回 `SenderEmailAddress`）
- **多账户时显示的账户名不对**：原来固定取第一个账户，现在取收件箱实际所属的那个
- **安装包内部版本号跟文件名对不上**：`installer.iss` 的版本号改成由 CI 从 tag 注入
  （`/DAppVersion=x.y.z`），不会再出现"文件名 1.2.3、属性里写着 1.2.0"

### 其它

- 安装包的 `AppPublisher` 统一成 `Stian-X`，跟仓库作者对上
- Release 正文改成完整的下载说明（怎么装、杀软误报怎么办、隐私边界、校验值）
- Release 附带 `SHA256SUMS.txt`，下载后可核对完整性
- CI 拆成两个 workflow：push 到 main 只验证构建，打 tag 才发 Release
- Inno Setup 安装包走 actions/cache 缓存，构建更快、少一个失败点

---

## [1.2.3] - 2026-12-01

### 修复

- **CI 完全构建不出来**（v1.1.1 ~ v1.2.2 全部失败在这上面）：
  - choco 的包名是 `inno-setup` 不是 `innosetup`，后者根本不存在
  - 官方站 `files.jrsoftware.org/is/7/innosetup-7.1.1.exe` 是 404，
    正确的地址在 GitHub Releases 上（文件名必须带 `-x64`）

---

## [1.2.2] - 2026-12-01

### 修复

- **脚本 print 中文会直接崩**：GitHub Actions 的 Windows runner 控制台编码是 cp1252，
  不是 UTF-8，`print("中文")` 抛 `UnicodeEncodeError` 把脚本整个打断。
  `clean_sysdll.py` / `fetch_outlook_setup.py` / `setup_oauth.py` / `setup_autostart.py`
  启动时统一把 stdout/stderr 改成 UTF-8 + 容错。
  （这个坑本地中文系统永远复现不出来）
- `clean_sysdll.py` 删不掉的 DLL 不再中断流程（这步只是优化，不是必须）

---

## [1.2.1] - 2026-12-01

### 修复

- 同步脚本 `make_release_dir.py` 会把 `.git` 一起删掉，导致每次同步后
  新 commit 变成没有父节点的根节点，推送被 Git 判为非快进而拒绝。
  现在只同步文件，保留 `.git`。

---

## [1.2.0] - 2026-12-01

### 新增

- **免安装绿色版**：Releases 里同时提供 zip，解压即用，不需要装
- README 补上杀软误报和代码签名的说明（这是最常见的"装不上"原因）
- 应用内的「使用说明」里也加了杀软误报的处理办法
- SECURITY.md：完整说明读什么 / 存什么 / 往哪传 / 改什么注册表
- 仓库配套：`.gitattributes`、`CONTRIBUTING.md`、Issue 模板、28 个验证码识别单元测试

### 修复

- `--check` 自检遇到邮件主题里有 GBK 编不了的字符（韩文、emoji）会崩，
  现在控制台强制 UTF-8，编不出来的用 `?` 代替

---

## [1.1.1] - 2026-11-30

### 修复

- **卸载后程序还在后台跑**：Inno Setup 的卸载流程不杀正在运行的进程。
  补了 `[UninstallRun]`，卸载时先结束 `CodeHelper.exe`。
- **卸载后 Outlook 提示被占用**：程序用 COM 自动化拉起的 `OUTLOOK.EXE` 没人管，
  一直占着 Office 的文件。现在程序会记下「自己拉起的那个 Outlook」的 pid，
  正常退出时主动关掉它，被强杀时由卸载器按 pid 精确结束。
- **打包版收不到任何邮件，但没有任何报错**：PyInstaller 不会打包 pywin32 的
  `win32timezone.py`（它只在 `win32/lib/` 目录里），读 `MailItem.ReceivedTime`
  时抛 `No module named 'win32timezone'`，而异常被 `except: continue` 吞掉了。
  修法：spec 里显式加进 `datas`；同时把逐封邮件的异常收集起来，
  一封都没读出来但确实报错了就抛出来，不再静默失败。

### 其它

- 卸载时顺带清掉「启动」文件夹里的快捷方式和 HKCU 自启项
- 配置文件改成 `config.example.json`，程序首次运行时复制一份到 `%APPDATA%`，
  仓库里不再有会被用户改动的配置文件

---

## [1.1.0] - 2026-11-30

### 新增

- 首次启动的欢迎页：检测环境、一键 UAC 授权、征求开机自启同意
- 应用内的「使用说明」窗口
- 托盘菜单：历史记录 / 立即检查 / 暂停接收 / 开机自启 / 使用说明 / 修复读取授权
- 通知卡片右上角加 `×`，关掉但不复制
- 自动检查经典版 Outlook 有没有装，没装就问要不要装（内置安装包 / 官方下载地址二选一）

### 修复

- 杀软误报：打包后删掉 50 个 Windows 自带系统 DLL
- 安装包不再写 `Program Files`，自启改写「启动」文件夹，避开「修改系统运行的重要文件」告警

---

## [1.0.0] - 2026-11-29

### 新增

- 第一个能用的版本：托盘常驻、读经典版 Outlook 收件箱、识别验证码、弹卡片、点一下复制
- 验证码识别（关键词优先 + 拆分数字 + 独立六位兜底，排除网址/订单号/年份等干扰）
- 历史记录窗口
- `--check` 命令行自检、`--demo` 演示模式

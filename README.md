# Outlook 验证码助手

[![构建](https://github.com/Stian-X/outlook-code-helper/actions/workflows/build.yml/badge.svg)](https://github.com/Stian-X/outlook-code-helper/actions/workflows/build.yml)
[![最新版本](https://img.shields.io/github/v/release/Stian-X/outlook-code-helper)](https://github.com/Stian-X/outlook-code-helper/releases/latest)
[![许可](https://img.shields.io/github/license/Stian-X/outlook-code-helper)](LICENSE)

收到带验证码的邮件时，屏幕右下角弹一张卡片，**点一下卡片，验证码就复制到剪贴板**。

给那些"验证码发到邮箱、却要在手机上开邮箱找"的人用的。

> ⚠️ **这个程序会读你的邮件正文，还会修改一组 Outlook 注册表策略键。**
> 这是它的工作前提，不含糊其辞地说在前面。
> 读什么、存什么、往哪传、改了什么、怎么还原，全写在 [SECURITY.md](SECURITY.md) 里。

![界面示意](docs/screenshot.png)

---

## 它做什么

- 后台常驻托盘，每隔几秒扫一次收件箱
- 邮件里出现 4/6/7/8 位数字（也认 `123-456`、`123 456` 写法）就弹卡片
- 卡片显示：来源 / 验证码 / 邮件主题 / 时间
- 点卡片任意位置 → 复制到剪贴板 → 变绿显示「已复制」→ 自动消失
- 点右上角 `×` 关掉不复制；不动它 15 秒也自动消失
- 卡片**置顶但不抢焦点**，不会打断全屏游戏
- 托盘右键可以看历史记录（点任意一行也能复制）

---

## 快速开始

### 下载

去 [**Releases**](../../releases/latest) 下最新版。那里有两个文件：

| 文件 | 适合谁 |
|---|---|
| `CodeHelper-Setup-<版本>-x64.exe` | **推荐**。双击安装，一路下一步 |
| `CodeHelper-<版本>-x64-portable.zip` | 不想安装。解压到任意目录，双击 `CodeHelper.exe` |

Release 页面上附了 `SHA256SUMS.txt`，下载后可以核对完整性：

```powershell
Get-FileHash .\CodeHelper-Setup-<版本>-x64.exe -Algorithm SHA256
```

**只从 Releases 页面下载**，第三方站点分发的不保证是原版。

### 安装时的那个"经典版 Outlook"选项

装的时候会问一次，三选一：

| 选项 | 说明 |
|---|---|
| 不需要（我已经装了经典版 Outlook） | 默认 |
| 用内置安装包自动安装 | 会联网下载约 1GB 的微软官方版 |
| 我不装，只给我微软官方下载地址 | 打开微软官网页面 |

### 免安装版说明

绿色版不写注册表、不装服务，开机自启要自己手动设置：
托盘右键 → 开机自启，会在「Windows 启动」文件夹里放一个快捷方式。

### 从源码跑

```bash
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
python main.py
```

第一次运行会弹欢迎页，里面能检测环境、一键授权、勾选开机自启。

---

## 前提条件

**必须用「经典版 Outlook」**（开始菜单里搜 `Outlook`，选没有"（新）"字样的那个）。

新版 Outlook（文件菜单只有"账户信息 / 另存为 / 设置"那个）没有 COM 接口，程序读不了它。

程序会在检测不到经典版 Outlook 时主动问你要不要装。

---

## 关于权限：它改了什么，为什么

微软给 Outlook 加了一层**「程序化访问」保护**：脚本一读邮件正文就弹
`有一个程序正试图访问存储在 Outlook 中的电子邮件地址信息`，每读一封弹一次，
能把程序卡死。

要正常工作必须关掉它。程序会**自动完成**这一步（你点一下 UAC 的"是"就行）：

```
HKEY_CURRENT_USER\Software\Policies\Microsoft\Office\16.0\Outlook\Security
    AdminSecurityMode                  = 3
    PromptOOMAddressInformationAccess  = 2
    PromptOOMAddressBookAccess         = 2
    PromptOOMSend                      = 2
    PromptOOMMeetingTaskRequestResponse= 2
    PromptOOMSaveAs                    = 2
    PromptOOMCustomAction              = 2
    PromptOOMFormulaAccess             = 2
```

（`2` = 自动批准；`0` = 自动拒绝；`1` = 弹窗询问。这是微软自己的策略项，
不是本程序私造的后门。）

**想还原**：删掉上面那个 `Security` 子键，重启 Outlook。

程序会先试普通权限路径（`HKCU\Software\Microsoft\Office\16.0\Outlook\Security`
的 `ObjectModelGuard=2`），只有普通权限写不进去时才提权。

---

## 隐私与安全

这个程序**必须能读你的邮件正文**，这是它的全部工作前提。请注意：

| 项 | 说明 |
|---|---|
| 读什么 | 只读**收件箱**（`GetDefaultFolder(6)`），不读其它文件夹 |
| 存什么 | 验证码本身、邮件主题、时间、EntryID，存在 `%APPDATA%\OutlookCodeHelper\` |
| 往哪传 | **不往外传**。没有服务器、没有遥测、没有网络请求 |
| 日志 | `%APPDATA%\OutlookCodeHelper\logs\app.log`，只记本地日志 |
| 改注册表 | 只有上面那组 Outlook 策略键，且由用户点 UAC 主动触发 |
| 装哪 | `%LOCALAPPDATA%\Programs\CodeHelper`（不写 `Program Files`） |
| 自启 | 只在 Windows「启动」文件夹放一个 `.lnk`，**不写注册表 Run 项** |

`tokens.json`（如果用了 OAuth 路线）含你的授权凭据，**不要外发**。

本程序未做代码签名，杀毒软件可能报未知发布者 —— 见下面的风险清单。

完整的边界说明见 [SECURITY.md](SECURITY.md)。

---

## 支持的系统

| 架构 | 状态 |
|---|---|
| **x64** | ✅ 当前只提供这一版。Windows 10 / 11 64 位 |

ARM64 暂不提供（需要 `windows-11-arm` runner 才能构建）；x86 不支持
（PySide6 没有 32 位 wheel，Outlook 本身也早已不提供 32 位）。

---

## 风险清单（装之前请读）

### 1. 杀毒软件会误报 —— 先看这条

**第一次装大概率被杀软拦一下，这不是你的错觉，是打包方式决定的。**

本程序用 PyInstaller 打包。PyInstaller 有个特性：会把一批 Windows 自带的
系统 DLL（`api-ms-win-*`、`ext-ms-win-*`、`ucrtbase.dll`、`vcruntime140.dll` 等）
一起塞进包里，运行时再去"修正"它们。

360 / 腾讯管家 / Defender 扫到这种行为就会报：
- **「修改关键程序 DLL 文件」**
- **「修改系统运行的重要文件」**
- **「程序行为异常」** / **「未知发布者」**

**已经做的处理**：

- 打包后跑 `clean_sysdll.py`，把 50 个系统 DLL 全部删掉
  （Windows 10/11 本来就有这些 DLL，删掉不影响运行）
- 安装目录用 `%LOCALAPPDATA%\Programs\CodeHelper`，**不碰 `Program Files`**
- 自启只在 Windows「启动」文件夹放一个 `.lnk`，**不写 `HKLM\...\Run`**
- 安装包权限 `lowest`，**不申请管理员**

**还有可能报**，因为 PyInstaller 的产物特征就是那样。解法：

| 杀毒软件 | 怎么加信任 |
|---|---|
| 360 / 腾讯管家 | 信任区 → 添加信任 → 选安装包 + 安装目录 |
| Windows Defender | `Set-MpPreference -ExclusionPath "C:\Users\<你>\AppData\Local\Programs\CodeHelper"`（管理员 PowerShell） |
| 其它 | 一般都有「信任白名单 / 排除项」，把安装目录加进去 |

**更彻底的办法是做代码签名**，见下一条。

### 2. 未做代码签名 → Windows SmartScreen 会拦

没做代码签名时，双击安装包会弹蓝色的
「Windows 已保护你的电脑，Microsoft Defender SmartScreen 阻止了无法识别的应用启动」。

点「更多信息 → 仍要运行」就行。

**做代码签名能彻底解决**，但成本不低：

- 买 OV / EV 代码签名证书，约 **2000–4000 元/年**
- **个人身份签不了**，必须以公司名义申请
- 每年续费，证书有有效期，过期后签名失效

短期内建议按上一条加信任区。

### 3. 只支持经典版 Outlook

新版 Outlook 没有 COM 接口。如果你的机器上只有新版 Outlook，
要么自己装经典版，要么走 OAuth 路线（见下面的"其他收信方式"）。

### 4. 首次运行会经历一次同步等待

程序第一次连上 Outlook 要等它把本地缓存同步完（约 30 秒，视邮件量）。
这期间收不到新邮件，属正常。

### 5. 验证码识别有边界

- ✅ 支持 4 / 6 / 7 / 8 位纯数字，`123-456`、`123 456` 写法
- ❌ 不支持字母验证码（如 `4KF2Z`）
- ❌ 不支持验证码做成图片的邮件
- 会主动排除：网址里的数字（备案号）、订单号、运单号、年份、电话号码

误判的概率取决于你的邮件格式。如果某家网站的发信格式经常认错，
提 issue 贴一下邮件样本（**记得把里面的真实验证码和个人信息涂掉**）。

### 6. 需要管理员权限（一次 UAC）

授权那一步要写 `HKCU\Software\Policies\Microsoft\Office\16.0\Outlook\Security`，
**普通权限写不进去**，必须提权。这是微软策略目录本身的保护，改不掉。

程序会先试不需要管理员的普通路径，只有普通权限写不进去时才弹 UAC。
你也可以自己在「信任中心 → 程序化访问」里手动关掉，那样连 UAC 都不用。

**不授权的后果**：每次读邮件都弹一次「有一个程序正试图访问…」，程序会被卡住。

### 7. 不做 IMAP 兜底

OAuth（IMAP）那条路线代码是有的，但需要 Azure 租户（个人微软账号没有租户，
建租户要付费账号或学校邮箱），默认不开。默认走 Outlook 客户端。

---

## 其它收信方式（可选，需自备 Azure 租户）

不想装经典版 Outlook，可以走微软 OAuth + IMAP：

1. 拿一个 Azure 租户
   - 学校邮箱：<https://azure.microsoft.com/free/students>（免费，不要信用卡）
   - 双币信用卡：<https://azure.microsoft.com/free>
2. 在 Azure 门户注册应用，把「支持设备代码流」打开
3. 拿到客户端 ID，跑 `python setup_oauth.py` 走一次设备码授权
4. `tokens.json` 写好后程序自动切到 IMAP 收信，不再依赖 Outlook 客户端

---

## 从源码打包

```bash
pip install -r requirements.txt -r requirements-dev.txt -i https://pypi.tuna.tsinghua.edu.cn/simple

# 先下载微软官方引导器（第三方二进制，不进 git 仓库）
python fetch_outlook_setup.py

python -m PyInstaller --noconfirm CodeHelper.spec
python clean_sysdll.py

# 装 Inno Setup 7，然后编安装包（版本号通过 /D 传入，别写死在 .iss 里）
"C:\Program Files\Inno Setup 7\ISCC.exe" /DAppVersion=1.2.4 installer.iss

# 绿色版 zip
python -c "import zipfile,os; z=zipfile.ZipFile('CodeHelper-x64-portable.zip','w',zipfile.ZIP_DEFLATED); [z.write(os.path.join(r,f), os.path.relpath(os.path.join(r,f),'dist/CodeHelper')) for r,d,fs in os.walk('dist/CodeHelper') for f in fs]; z.close()"
```

产物在 `dist_installer/`：
- `CodeHelper-Setup-<版本>-x64.exe` —— 安装包
- 绿色版 zip 按上面那行命令生成在仓库根目录

> **版本号只有一个来源：git tag。**
> `installer.iss` 里是 `#ifndef AppVersion` 的占位写法，
> CI 编译时用 `/DAppVersion=<tag>` 注进去，本地不传就是 `0.0.0-dev`。
> 这样不会再出现「文件名 1.2.3、属性里写着 1.2.0」的漂移。

> `CodeHelper.spec` 里 `win32timezone.py` 必须显式加进 `datas`。
> 它只存在于 pywin32 的 `win32/lib/` 目录，PyInstaller 自带的 pywin32 hook 不会打包它；
> 漏了的话读 `MailItem.ReceivedTime` 时会抛 `No module named 'win32timezone'`，
> 表现是**程序在跑但永远收不到邮件、且没有任何报错**。

---

## 文件结构

```
main.py                  程序入口（--check 自检 / --demo 演示 / --apply-permission 提权写授权）
app/
  welcome.py             首次启动欢迎页（检测 + 一键授权 + 自启询问）
  permission.py          通过 UAC 提权写 Outlook 授权
  help.py                应用内「使用说明」窗口
  autostart.py           开机自启（启动文件夹快捷方式）
  parser.py              验证码识别规则
  sources.py             两个收信引擎（Outlook 客户端 / IMAP）
  popup.py               弹窗卡片
  history.py             历史记录窗口
  worker.py              后台轮询线程
  icon.py                程序图标
  oauth.py               微软设备码登录
  config.py              配置与状态读写
tests/
  test_parser.py         验证码识别的单元测试
installer.iss            Inno Setup 打包脚本
CodeHelper.spec          PyInstaller 配置
clean_sysdll.py          打包后删系统 DLL（防杀软误报）
fetch_outlook_setup.py   下载微软官方 Outlook 引导器
config.example.json      默认配置样例（程序首次运行会复制一份到 %APPDATA%）
```

---

## 参与贡献

看 [CONTRIBUTING.md](CONTRIBUTING.md)。跑测试：

```bash
pip install -r requirements-dev.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
python -m pytest -q
```

问题反馈用 [Issue 模板](.github/ISSUE_TEMPLATE)，能省掉很多来回。

---

## 许可

本程序 **MIT 许可**，见 [LICENSE](LICENSE)。

打包的第三方组件（PySide6 / Qt、pywin32、Python）各自的许可条款，
以及本程序如何满足 PySide6 的 LGPL-3.0 要求，见
[THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md)。

简单说：Qt 的 DLL 以独立文件形式放在安装目录的 `_internal\PySide6\` 下，
用户可以替换成自己编译的兼容版本 —— 这是 LGPL 允许闭源软件使用 Qt 的前提。

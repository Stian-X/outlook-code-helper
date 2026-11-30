# 安全说明

本文件说明这个程序**能碰什么、碰了什么、为什么不碰别的东西**。

这个程序会读你的邮件正文，并且会修改一组注册表策略键 —— 这两件事都需要说清楚。

---

## 一、它读什么

| 项 | 范围 |
|---|---|
| 邮件文件夹 | **只有收件箱**（MAPI `GetDefaultFolder(6)`） |
| 读取的字段 | 主题、收件时间、正文（`Body`，失败时退回 `HTMLBody`）、EntryID |
| 读取范围 | 只看「上次检查之后」的新邮件，保留 60 秒重叠窗口（靠 EntryID 去重，不会重复弹） |
| 不读 | 已发送、垃圾邮件、归档、其它任何文件夹 |

**正文内容不会被存下来**。程序只把从正文里提取出的**验证码数字**、邮件主题、时间、EntryID 存到本地。

---

## 二、它存什么，存哪

全部在 `%APPDATA%\OutlookCodeHelper\`：

| 文件 | 内容 | 敏感性 |
|---|---|---|
| `config.json` | 用户设置 | 无 |
| `state.json` | 上次看到哪封邮件（EntryID 列表 + 时间戳） | 低（EntryID 不含正文） |
| `history.json` | 验证码、邮件主题、时间 | **中**（验证码是一次性的，但主题可能含个人信息） |
| `tokens.json` | OAuth 授权凭据 | **高**（仅在你自己配置了 OAuth 路线时才有） |
| `logs/app.log` | 运行日志 | 低 |
| `outlook_owned.pid` | 本程序拉起的 Outlook 进程号 | 无 |

**这些文件全部是本地的，不上传。**

---

## 三、它往哪传

** nowhere.** 没有服务器，没有遥测，没有崩溃上报，没有任何出站网络请求。

唯一的例外是**你自己**选择安装经典版 Outlook 时，程序会启动微软官方的引导器
（`OutlookClassicSetup.exe`），那时候是微软的安装程序在联网下载 —— 那是微软的行为，不是本程序的行为。

OAuth 路线（可选，默认关闭）会连 `login.microsoftonline.com` 和
`outlook.office365.com`，这两个都是微软自己的域名，用来拿 token 和收邮件。

---

## 四、它改注册表什么

**只有一组键，而且必须用户点 UAC 确认才会写。**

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

**这是干什么用的**：微软给 Outlook 加了一层「程序化访问」保护，脚本一读邮件正文就弹
`有一个程序正试图访问存储在 Outlook 中的电子邮件地址信息`。不关掉它，程序读一封就被卡死一次。

**这是不是后门**：不是。这是微软**官方提供的策略项**，用在企业环境里批量给 Outlook
配自动化权限。值 `2` 表示「自动批准」（`0` = 自动拒绝，`1` = 弹窗询问）。
本程序只是替你填了这几个值，没有注册任何 COM 组件、服务、驱动或计划任务。

**怎么还原**：删掉上面那个 `Security` 子键，重启 Outlook。

程序会**先试**不需要管理员权限的普通路径
（`HKCU\Software\Microsoft\Office\16.0\Outlook\Security` 的 `ObjectModelGuard=2`），
只有普通权限写不进去时才会提权弹 UAC。

---

## 五、它装在哪、怎么自启

| 项 | 位置 | 原因 |
|---|---|---|
| 安装目录 | `%LOCALAPPDATA%\Programs\CodeHelper` | 不写 `Program Files`，避免触发杀软「修改系统运行的重要文件」 |
| 注册表写入 | 只有上面那组 Outlook 策略键 | 不写别的 |
| 自启方式 | Windows「启动」文件夹里放一个 `.lnk` | **不写 `HKLM`/`HKCU` 的 Run 项**，用户可以直接删掉那个快捷方式 |
| 卸载 | 删目录、删快捷方式、结束进程 | 卸载时还会关掉本程序自己拉起来的 Outlook，避免 Office 报「文件被占用」 |

---

## 六、已知的信任问题

### 未做代码签名

所以：

- Windows SmartScreen 会弹「Windows 已保护你的电脑」，要手动点「更多信息 → 仍要运行」
- 杀毒软件可能报未知发布者

这是 PyInstaller 打包产物的通病，不是本程序有意为之。

### 杀软会误报（大概率会碰上）

PyInstaller 会把一批 Windows 自带的系统 DLL（`api-ms-win-*`、`ext-ms-win-*`、
`ucrtbase.dll`、`vcruntime140.dll` 等）一起打包，运行时再去"修正"它们。
杀软扫到这种行为就会报「修改关键程序 DLL 文件」或「修改系统运行的重要文件」。

**已经做的处理**：

- 打包后跑 `clean_sysdll.py`，把 50 个系统 DLL 全部删掉
  （Windows 10/11 本来就有，删掉不影响运行）
- 安装目录用 `%LOCALAPPDATA%\Programs`，不写 `Program Files`
- 自启只写「启动」文件夹里的 `.lnk`，不写 `HKLM\...\Run`
- 安装包权限 `lowest`，不申请管理员

**仍然可能报**，因为 PyInstaller 的产物特征就是那样。加白名单即可：

| 杀毒软件 | 怎么加信任 |
|---|---|
| 360 / 腾讯管家 | 信任区 → 添加信任 → 选安装包 + 安装目录 |
| Windows Defender | `Set-MpPreference -ExclusionPath "C:\Users\<你>\AppData\Local\Programs\CodeHelper"` |
| 其它 | 一般都有「信任白名单 / 排除项」 |

**要彻底解决只能做代码签名**：OV / EV 证书约 2000–4000 元/年，
个人身份签不了（必须公司），每年续费。

**建议**：从 [Releases](../../releases) 下载，不要从第三方站点下载。

---

## 七、报告安全问题

发现安全问题请开一个 issue，或私下联系维护者。**请不要在公开 issue 里贴出：**

- 你的邮箱地址
- 真实的验证码
- 完整的邮件原文（含正文）
- `tokens.json` 的内容

贴日志时只贴 `app.log` 里不含正文的部分。

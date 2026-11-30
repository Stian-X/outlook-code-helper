# 参与贡献

## 提 issue

先搜一下有没有重复的。用错模板的会被直接关掉：

| 我想…… | 用哪个模板 |
|---|---|
| 装不上 / 跑不起来 | `bug_report.yml` |
| 某个网站的验证码认不出来 | `code_not_recognized.yml` |
| 想要个功能 | `feature_request.yml` |
| 其它 | `question.yml` |

**提 bug 请一定贴日志**：`%APPDATA%\OutlookCodeHelper\logs\app.log`。

---

## 跑起来

```bash
git clone <仓库地址>
cd <仓库名>
pip install -r requirements.txt -r requirements-dev.txt -i https://pypi.tuna.tsinghua.edu.cn/simple

python main.py            # 正常启动（托盘常驻）
python main.py --demo     # 弹几张示例卡片，看外观
python main.py --check    # 命令行检查一次收信是否正常
```

改完 `app/parser.py` 之类的地方，跑一下测试：

```bash
python -m pytest -q
```

---

## 代码约定

- **注释一律用中文**
- 数字不用千分位（写 `18498`，不写 `18,498`）
- 新逻辑尽量写成能单测的纯函数（`app/parser.py` 是好例子）
- 不要引入新的运行时依赖；确实需要的话，先在 issue 里说一声

---

## 打包

```bash
python fetch_outlook_setup.py              # 下微软引导器
python -m PyInstaller --noconfirm CodeHelper.spec
python clean_sysdll.py                      # 删系统 DLL，防杀软误报
"C:\Program Files\Inno Setup 7\ISCC.exe" installer.iss
```

产物在 `dist_installer/`。

### 两个别踩的坑

1. **`win32timezone.py` 必须显式进 `datas`**（`CodeHelper.spec` 里已经加了）。
   它只存在于 pywin32 的 `win32/lib/` 目录，PyInstaller 自带的 pywin32 hook 不会打包它。
   漏了的话读 `MailItem.ReceivedTime` 时会抛 `No module named 'win32timezone'`，
   表现是**程序在跑但永远收不到邮件，而且日志里什么错都没有**。

2. **打完包一定要跑 `clean_sysdll.py`**。PyInstaller 会把一批 Windows 自带的
   系统 DLL（`api-ms-win-*` 等）塞进包里，杀毒软件会因此报「修改关键程序 DLL 文件」。

3. **本仓库的构建产物一定会被杀软误报**，这是 PyInstaller 的通病，不是你的代码有问题。
   本机开发时记得把你的安装目录加进杀软白名单：
   - 360 / 腾讯管家：信任区 → 添加信任
   - Defender（管理员 PowerShell）：
     ```powershell
     Set-MpPreference -ExclusionPath "C:\Users\<你>\AppData\Local\Programs\CodeHelper"
     ```
   详情见 [SECURITY.md](SECURITY.md) 第六节。

---

## 提交

- 一个 commit 只干一件事
- commit message 用中文或英文都行，说清楚「改了什么、为什么」
- 改了 `app/parser.py` 请同时补测试用例

---

## 许可

提交的代码以 MIT 许可入库（见 [LICENSE](LICENSE)）。

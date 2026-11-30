# -*- coding: utf-8 -*-
"""PyInstaller 打包配置：Windows，文件夹版（LGPL 合规）

针对杀毒软件误报的关键处理：
PyInstaller 会把一批 Windows 自带的系统 DLL（api-ms-win-*、ext-ms-win-*）
一起打包，运行时再去"修正"它们，杀毒软件就会报「修改关键程序 DLL 文件」。
这些 DLL 在 Windows 10/11 上本来就存在，必须排除掉。

注意：
- .spec 文件是被 exec 执行的，没有 __file__；用 PyInstaller 注入的 SPECPATH 定位项目根目录。
- 本机路径一律动态推导，保证在 GitHub Actions 上也能构建。
"""

import os
import sys

# PyInstaller 注入的变量：spec 文件所在目录
BASE = os.path.abspath(globals().get("SPECPATH", os.getcwd()))
APP_NAME = "CodeHelper"

HIDDEN = [
    "win32com.client",
    "win32com.shell.shell",
    "pythoncom",
    "pywintypes",
    "win32api",
    "win32event",
    "win32process",
    # 关键：读 MailItem.ReceivedTime 时 pywin32 会动态 import 它，
    # 漏了会导致每条邮件读取失败（表现为"收不到验证码"）
    "win32timezone",
]

EXCLUDE = [
    "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineQuick",
    "PySide6.QtWebChannel", "PySide6.QtWebSockets",
    "PySide6.Qt3DCore", "PySide6.Qt3DRender", "PySide6.Qt3DInput",
    "PySide6.Qt3DLogic", "PySide6.Qt3DAnimation", "PySide6.Qt3DExtras",
    "PySide6.QtMultimedia", "PySide6.QtMultimediaWidgets",
    "PySide6.QtBluetooth", "PySide6.QtNfc", "PySide6.QtPositioning",
    "PySide6.QtSerialPort", "PySide6.QtSensors", "PySide6.QtSql",
    "PySide6.QtTest", "PySide6.QtDesigner", "PySide6.QtHelp",
    "PySide6.QtCharts", "PySide6.QtDataVisualization", "PySide6.QtQuick",
    "PySide6.QtQuick3D", "PySide6.QtPdf", "PySide6.QtPdfWidgets",
    "matplotlib", "numpy", "PIL", "scipy", "pandas",
    "tkinter", "test", "unittest",
]

# ---- 关键：排除 Windows 自带的系统 DLL，避免杀软报「修改关键程序 DLL」 ----
SYSTEM_DLL_EXCLUDES = [
    ("api-ms-win-*", "*.dll"),
    ("ext-ms-win-*", "*.dll"),
    ("ucrtbase.dll", "*.dll"),
    ("vcruntime140.dll", "*.dll"),
    ("vcruntime140_1.dll", "*.dll"),
    ("msvcp140.dll", "*.dll"),
    ("msvcp140_1.dll", "*.dll"),
    ("msvcp140_2.dll", "*.dll"),
    ("concrt140.dll", "*.dll"),
]


def _find_pYWIN32_LIB():
    """win32timezone.py 只存在于 pywin32 的 win32/lib 目录里。

    PyInstaller 的 pywin32 hook 不会打包它。读 Outlook 的 ReceivedTime 时会被
    动态 import，漏了会导致「程序在跑但永远收不到邮件」。
    """
    try:
        import site
        for p in site.getsitepackages():
            cand = os.path.join(p, "win32", "lib")
            if os.path.isfile(os.path.join(cand, "win32timezone.py")):
                return cand
    except Exception:
        pass
    # 兜底：直接在 sys.path 里搜
    for p in sys.path:
        cand = os.path.join(p, "win32", "lib")
        if os.path.isfile(os.path.join(cand, "win32timezone.py")):
            return cand
    return ""


PYWIN32_LIB = _find_pYWIN32_LIB()

DATAS = [
    # 仓库里放的是 config.example.json；程序首次运行会复制一份到 %APPDATA%
    (os.path.join(BASE, "config.example.json"), "."),
    (os.path.join(BASE, "app_icon.ico"), "."),
]
if os.path.isfile(os.path.join(BASE, "OutlookClassicSetup.exe")):
    # 微软官方经典版 Outlook 引导器（约 7MB），程序在用户同意时才用它安装
    DATAS.append((os.path.join(BASE, "OutlookClassicSetup.exe"), "."))
if PYWIN32_LIB and os.path.isfile(os.path.join(PYWIN32_LIB, "win32timezone.py")):
    DATAS.append((os.path.join(PYWIN32_LIB, "win32timezone.py"), "."))

PATHEX = [BASE]
if PYWIN32_LIB:
    PATHEX.append(PYWIN32_LIB)

a = Analysis(
    [os.path.join(BASE, "main.py")],
    pathex=PATHEX,
    binaries=[],
    datas=DATAS,
    hiddenimports=HIDDEN,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=EXCLUDE,
    noarchive=False,
    optimize=0,
    system_dll_excludes=SYSTEM_DLL_EXCLUDES,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=APP_NAME,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    icon=os.path.join(BASE, "app_icon.ico"),
    version=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name=APP_NAME,
)

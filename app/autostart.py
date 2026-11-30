# -*- coding: utf-8 -*-
"""开机自启的公共实现。

做法：在 Windows「启动」文件夹里放一个 .lnk，指向本程序。
- 源码运行：指向 pythonw.exe + main.py
- 打包成 exe：直接指向 exe 自己
"""

import os
import sys

from .config import RES_DIR, FROZEN

LNK_NAME = "Outlook验证码助手.lnk"

_PYW_CANDIDATES = [
    # 源码运行时找不到 pythonw.exe 时，用户可以在这里填自己的路径
    # （打包成 exe 后用不到这一段）
    r"",
]


def startup_dir() -> str:
    return os.path.join(os.environ["APPDATA"],
                        r"Microsoft\Windows\Start Menu\Programs\Startup")


def lnk_path() -> str:
    return os.path.join(startup_dir(), LNK_NAME)


def is_enabled() -> bool:
    return os.path.isfile(lnk_path())


def _pythonw() -> str:
    if sys.executable.lower().endswith("pythonw.exe"):
        return sys.executable
    guess = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    if os.path.isfile(guess):
        return guess
    for p in _PYW_CANDIDATES:
        if p and os.path.isfile(p):
            return p
    return "pythonw.exe"


def _target():
    """返回 (可执行文件, 参数)"""
    if FROZEN:
        return sys.executable, ""
    return _pythonw(), '"%s"' % os.path.join(RES_DIR, "main.py")


def enable() -> bool:
    """开启自启，成功返回 True"""
    try:
        import win32com.client
        os.makedirs(startup_dir(), exist_ok=True)
        target, args = _target()
        shell = win32com.client.Dispatch("WScript.Shell")
        sc = shell.CreateShortCut(lnk_path())
        sc.TargetPath = target
        sc.Arguments = args
        sc.WorkingDirectory = os.path.dirname(target)
        sc.Description = "Outlook 验证码助手"
        icon = os.path.join(RES_DIR, "app_icon.ico")
        sc.IconLocation = (icon if os.path.isfile(icon) else target) + ",0"
        sc.Save()
        return True
    except Exception:
        return False


def disable() -> bool:
    try:
        p = lnk_path()
        if os.path.isfile(p):
            os.remove(p)
        return True
    except Exception:
        return False


def set_enabled(want: bool) -> bool:
    return enable() if want else disable()

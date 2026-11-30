# -*- coding: utf-8 -*-
"""检测 Outlook 的「程序化访问」安全提示框是否正弹着。

我们的读取调用一旦撞上这个框就会一直卡住，所以每次读邮件前先花 1 毫秒探一下，
发现弹着就直接跳过这一轮并提示用户，避免程序假死。
"""

import ctypes
from ctypes import wintypes

_u = ctypes.windll.user32
_PB = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)


def _text(h) -> str:
    n = _u.GetWindowTextLengthW(h)
    buf = ctypes.create_unicode_buffer(n + 1)
    _u.GetWindowTextW(h, buf, n + 1)
    return buf.value


def _cls(h) -> str:
    buf = ctypes.create_unicode_buffer(256)
    _u.GetClassNameW(h, buf, 256)
    return buf.value


def outlook_prompt_showing() -> bool:
    """Outlook 是否正弹着安全提示框"""
    found = []

    def cb(h, _):
        if _u.IsWindowVisible(h) and _cls(h) == "#32770" and _text(h) == "Microsoft Outlook":
            found.append(h)
            return False
        return True

    _u.EnumWindows(_PB(cb), 0)
    return bool(found)

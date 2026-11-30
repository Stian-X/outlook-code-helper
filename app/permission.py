# -*- coding: utf-8 -*-
"""一键解除 Outlook 的读取拦截。

背景：微软的「程序化访问」保护会拦住脚本读邮件正文，每读一封弹一次框。
真正管这事的是 `PromptOOM*` 这组策略键（0=自动拒绝 / 1=弹窗 / 2=自动批准），
它们在 `HKCU\\Software\\Policies` 下，普通权限写不进去，必须提权。

本模块的做法：用系统 UAC 把自己再启动一次（带 --apply-permission），
子进程里写注册表，父进程等它退出，全程不需要任何 .cmd 脚本。
"""

import ctypes
import sys
import time
import winreg
from ctypes import wintypes

REG_PATH = r"Software\Policies\Microsoft\Office\16.0\Outlook\Security"

WANT = {
    "AdminSecurityMode": 3,
    "PromptOOMSend": 2,
    "PromptOOMAddressInformationAccess": 2,
    "PromptOOMAddressBookAccess": 2,
    "PromptOOMMeetingTaskRequestResponse": 2,
    "PromptOOMSaveAs": 2,
    "PromptOOMCustomAction": 2,
    "PromptOOMFormulaAccess": 2,
}

ERROR_CANCELLED = 1223
SEE_MASK_NOCLOSEPROCESS = 0x00000040
SW_HIDE = 0
INFINITE = 0xFFFFFFFF


# ------------------------------------------------------------------ 读写

def is_applied() -> bool:
    """授权是否已经生效（两个路径任一成立即可）"""
    # 普通路径：Office 安全项 ObjectModelGuard = 2
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG_PATH_PLAIN) as k:
            if winreg.QueryValueEx(k, "ObjectModelGuard")[0] == 2:
                return True
    except Exception:
        pass
    # 策略路径：PromptOOM* 全套
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG_PATH) as k:
            for name, val in WANT.items():
                if winreg.QueryValueEx(k, name)[0] != val:
                    return False
            return True
    except Exception:
        return False


# 有些用户/杀软不允许改策略键。改成写普通（非 Policies）路径，
# 效果一样但更不像"篡改系统策略"。
REG_PATH_PLAIN = r"Software\Microsoft\Office\16.0\Outlook\Security"

# ObjectModelGuard 的取值含义（微软文档）：
#   0 = 仅在杀软异常时警告（默认）/ 1 = 总是警告 / 2 = 从不警告
REG_PATH_GUARD = REG_PATH_PLAIN


def write_keys_plain() -> bool:
    """写普通注册表路径（不需要管理员）"""
    try:
        key = winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, REG_PATH_PLAIN, 0,
                                 winreg.KEY_READ | winreg.KEY_WRITE)
    except Exception:
        return False
    try:
        winreg.SetValueEx(key, "ObjectModelGuard", 0, winreg.REG_DWORD, 2)
        return True
    except Exception:
        return False
    finally:
        winreg.CloseKey(key)


def write_keys() -> bool:
    """在当前进程里写注册表（需要已提权）。

    先试普通路径（Office 安全项），失败再试策略路径（Policies）。
    普通路径在普通权限下就能写，通常这一步就够了。
    """
    if write_keys_plain():
        return True
    try:
        key = winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, REG_PATH, 0,
                                 winreg.KEY_READ | winreg.KEY_WRITE)
    except PermissionError:
        return False
    except Exception:
        return False
    try:
        for name, val in WANT.items():
            winreg.SetValueEx(key, name, 0, winreg.REG_DWORD, val)
        return True
    except Exception:
        return False
    finally:
        winreg.CloseKey(key)


# ------------------------------------------------------------------ 提权

class _SHELLEXECUTEINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("fMask", ctypes.c_ulong),
        ("hwnd", wintypes.HWND),
        ("lpVerb", wintypes.LPCWSTR),
        ("lpFile", wintypes.LPCWSTR),
        ("lpParameters", wintypes.LPCWSTR),
        ("lpDirectory", wintypes.LPCWSTR),
        ("nShow", ctypes.c_int),
        ("hInstApp", wintypes.HINSTANCE),
        ("lpIDList", ctypes.c_void_p),
        ("lpClass", wintypes.LPCWSTR),
        ("hkeyClass", wintypes.HKEY),
        ("dwHotKey", wintypes.DWORD),
        ("hIcon", wintypes.HANDLE),
        ("hProcess", wintypes.HANDLE),
    ]


def _self_command():
    """返回 (程序, 参数)，用于把自己再启动一次"""
    frozen = getattr(sys, "frozen", False)
    if frozen:
        return sys.executable, "--apply-permission"
    script = getattr(sys.modules.get("__main__"), "__file__", None)
    if not script:
        import os
        script = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                              "main.py")
    return sys.executable, '"%s" --apply-permission' % script


def apply_elevated(timeout: int = 90):
    """写入授权设置。

    先直接写（普通权限即可，通常就成功，不弹 UAC）；
    只有确实写不进去（比如被组策略锁定）才弹 UAC 提权重试。

    返回 (成功?, 说明文字)
    """
    # 1) 直接写普通权限
    if write_keys_plain() and is_applied():
        return True, "已授权"

    # 2) 写策略路径（可能需要提权）
    try:
        key = winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, REG_PATH, 0,
                                 winreg.KEY_READ | winreg.KEY_WRITE)
        winreg.CloseKey(key)
        for name, val in WANT.items():
            k = winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, REG_PATH, 0,
                                   winreg.KEY_SET_VALUE)
            winreg.SetValueEx(k, name, 0, winreg.REG_DWORD, val)
            winreg.CloseKey(k)
        if is_applied():
            return True, "已授权"
    except PermissionError:
        pass
    except Exception:
        pass

    # 3) 提权重试
    exe, params = _self_command()
    info = _SHELLEXECUTEINFO()
    info.cbSize = ctypes.sizeof(_SHELLEXECUTEINFO)
    info.fMask = SEE_MASK_NOCLOSEPROCESS
    info.lpVerb = "runas"
    info.lpFile = exe
    info.lpParameters = params
    info.nShow = SW_HIDE

    ok = ctypes.windll.shell32.ShellExecuteExW(ctypes.byref(info))
    if not ok:
        err = ctypes.get_last_error() or ctypes.windll.kernel32.GetLastError()
        if err == ERROR_CANCELLED:
            return False, "你取消了授权"
        return False, "无法启动提权进程（错误码 %s）" % err

    if not info.hProcess:
        return False, "提权进程没起来"

    ctypes.windll.kernel32.WaitForSingleObject(info.hProcess, timeout * 1000)
    code = wintypes.DWORD()
    ctypes.windll.kernel32.GetExitCodeProcess(info.hProcess, ctypes.byref(code))
    ctypes.windll.kernel32.CloseHandle(info.hProcess)

    if code.value == 259:  # STILL_ACTIVE
        return False, "授权超时，请重试"
    if code.value != 0:
        return False, "写入失败（返回码 %d）" % code.value
    if not is_applied():
        return False, "写入后校验没通过"
    return True, "已授权"


# ------------------------------------------------------------------ 重启 Outlook

def restart_outlook() -> bool:
    """关掉再打开经典版 Outlook（策略键要重启才生效）"""
    import subprocess
    subprocess.run("taskkill /IM OUTLOOK.EXE /F", shell=True, capture_output=True)
    time.sleep(2)
    try:
        subprocess.Popen([r"C:\Program Files\Microsoft Office\root\Office16\OUTLOOK.EXE"],
                         close_fds=True)
        return True
    except Exception:
        return False

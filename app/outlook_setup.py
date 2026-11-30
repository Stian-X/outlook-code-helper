# -*- coding: utf-8 -*-
"""检测并引导安装「经典版 Outlook」。

为什么需要经典版：
- 新版 Outlook（olk.exe，Microsoft Store 版）没有 COM 接口，脚本读不到邮件；
- 经典版 Outlook（OUTLOOK.EXE）才有 COM 对象模型。

微软官方提供 Click-to-Run 引导器（7 MB 左右），它会自己下载并安装完整包。
下载地址随系统语言不同，这里按语言给几个常见项。
"""

import os
import subprocess
import sys
import tempfile

# 经典版 Outlook 的可执行文件（几个常见安装位置）
OUTLOOK_PATHS = [
    r"C:\Program Files\Microsoft Office\root\Office16\OUTLOOK.EXE",
    r"C:\Program Files (x86)\Microsoft Office\root\Office16\OUTLOOK.EXE",
    r"C:\Program Files\Microsoft Office\Office16\OUTLOOK.EXE",
    r"C:\Program Files (x86)\Microsoft Office\Office16\OUTLOOK.EXE",
]

# 微软官方「安装或重新安装经典版 Outlook」页面（用户自己去下）
OFFICIAL_PAGE = ("https://support.microsoft.com/zh-cn/outlook/"
                 "install-or-reinstall-classic-outlook-on-a-windows-pc")

# 微软官方 C2R 引导器地址（按语言）
C2R_URLS = {
    "zh-cn": ("https://c2rsetup.officeapps.live.com/c2r/download.aspx"
              "?ProductreleaseID=OutlookRetail&language=zh-cn&platform=def&version=O16GA"),
    "zh-tw": ("https://c2rsetup.officeapps.live.com/c2r/download.aspx"
              "?ProductreleaseID=OutlookRetail&language=zh-tw&platform=def&version=O16GA"),
    "en-us": ("https://c2rsetup.officeapps.live.com/c2r/download.aspx"
              "?ProductreleaseID=OutlookRetail&language=en-us&platform=def&version=O16GA"),
}


def outlook_path() -> str:
    """找到经典版 Outlook 的可执行文件；找不到返回空串"""
    for p in OUTLOOK_PATHS:
        if os.path.isfile(p):
            return p
    # 兜底：在 Office 目录下搜
    for root in (r"C:\Program Files\Microsoft Office",
                 r"C:\Program Files (x86)\Microsoft Office"):
        if not os.path.isdir(root):
            continue
        for dirpath, _dirs, files in os.walk(root):
            if "OUTLOOK.EXE" in files:
                return os.path.join(dirpath, "OUTLOOK.EXE")
    return ""


def is_classic_outlook_installed() -> bool:
    return bool(outlook_path())


def system_language() -> str:
    """按系统语言挑一个引导器地址"""
    try:
        import ctypes
        windll = ctypes.windll.kernel32
        # 0x0804 = zh-CN, 0x0404 = zh-TW, 0x0409 = en-US
        lang = windll.GetUserDefaultUILanguage() & 0xFFFF
        if lang == 0x0804:
            return "zh-cn"
        if lang == 0x0404:
            return "zh-tw"
        if lang == 0x0409:
            return "en-us"
    except Exception:
        pass
    return "en-us"


def _find_local_installer() -> str:
    """找随程序分发的微软引导器。

    打包后它可能在 _internal 里（开发模式），也可能被安装脚本放在程序根目录。
    """
    from .config import RES_DIR
    candidates = [
        os.path.join(RES_DIR, "OutlookClassicSetup.exe"),
    ]
    # 程序根目录（exe 所在目录或其上一级）
    base = RES_DIR
    for _ in range(3):
        candidates.append(os.path.join(base, "OutlookClassicSetup.exe"))
        base = os.path.dirname(base)
    for c in candidates:
        if os.path.isfile(c):
            return c
    return ""


def download_installer(dest_dir: str = None, progress=None) -> str:
    """拿到微软官方引导器。

    优先用随程序一起分发的本地副本（离线可用）；
    没有就联网下载一份到临时目录。
    progress: 可选的回调 progress(downloaded, total)
    """
    import urllib.request

    # 1) 随程序分发的本地副本
    local = _find_local_installer()
    if local:
        return local

    # 2) 联网下载
    url = C2R_URLS[system_language()]
    if dest_dir is None:
        dest_dir = os.path.join(tempfile.gettempdir(), "CodeHelper")
    os.makedirs(dest_dir, exist_ok=True)
    dest = os.path.join(dest_dir, "OutlookClassicSetup.exe")

    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        total = int(r.headers.get("Content-Length", 0))
        got = 0
        with open(dest, "wb") as f:
            while True:
                buf = r.read(256 * 1024)
                if not buf:
                    break
                f.write(buf)
                got += len(buf)
                if progress:
                    progress(got, total)
    return dest


def run_installer(path: str) -> int:
    """运行引导器，静默安装 Outlook"""
    try:
        p = subprocess.Popen([path], close_fds=True)
        return p.pid
    except Exception:
        return 0


def install_outlook(progress=None):
    """一步到位：下载 + 启动安装。返回 (安装器路径, 进程pid) 或 (None, 0)。"""
    path = download_installer(progress=progress)
    pid = run_installer(path)
    return path, pid

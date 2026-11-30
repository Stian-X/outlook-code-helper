# -*- coding: utf-8 -*-
"""经典版 Outlook 的检测与安装。

为什么不把 Outlook 打包进安装包：
- 体积会从 35MB 涨到 1GB+
- Office 属于微软的软件，不宜由第三方重新分发
所以改成：程序检测到没有经典版 Outlook 时，问用户要不要装，
用户同意后从微软官方地址下载并静默安装。
"""

import os
import subprocess
import sys
import tempfile
import urllib.request

# 微软官方「安装经典版 Outlook」页面提供的下载入口（按语言区分）
# 用 fwlink 而不是硬编码直链：微软改了 CDN 地址也不会失效
FWLINK = "https://go.microsoft.com/fwlink/?linkid=2276500&clcid=%s"

CLCID_ZH_CN = "0x804"
CLCID_EN_US = "0x409"

# 经典版 Outlook 的可执行文件（新版是 olk.exe，没有 COM 接口）
OUTLOOK_PATHS = [
    r"C:\Program Files\Microsoft Office\root\Office16\OUTLOOK.EXE",
    r"C:\Program Files (x86)\Microsoft Office\root\Office16\OUTLOOK.EXE",
    r"C:\Program Files\Microsoft Office\Office16\OUTLOOK.EXE",
    r"C:\Program Files (x86)\Microsoft Office\Office16\OUTLOOK.EXE",
]


def is_installed() -> bool:
    """经典版 Outlook 是否已安装"""
    return any(os.path.isfile(p) for p in OUTLOOK_PATHS)


def find_outlook() -> str:
    for p in OUTLOOK_PATHS:
        if os.path.isfile(p):
            return p
    return ""


def has_new_outlook_only() -> bool:
    """只有新版 Outlook（olk.exe），没有经典版"""
    if is_installed():
        return False
    for root in (r"C:\Program Files\Microsoft Office\root\Office16",
                 r"C:\Program Files (x86)\Microsoft Office\root\Office16"):
        for dirpath, _dirs, files in os.walk(root):
            for f in files:
                if f.lower() == "olk.exe":
                    return True
    return False


def download_url(clcid: str = CLCID_ZH_CN) -> str:
    """解析微软 fwlink 到真实下载地址"""
    u = FWLINK % clcid
    req = urllib.request.Request(u, method="HEAD", headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.geturl(), int(r.headers.get("Content-Length", 0))


def download(url: str, dest: str, progress=None):
    """下载到 dest。progress(done_bytes, total_bytes) 会被回调。"""
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    done = 0
    with urllib.request.urlopen(req, timeout=60) as r:
        total = int(r.headers.get("Content-Length", 0))
        with open(dest, "wb") as f:
            while True:
                chunk = r.read(256 * 1024)
                if not chunk:
                    break
                f.write(chunk)
                done += len(chunk)
                if progress:
                    progress(done, total)
    return dest


def run_installer(exe_path: str) -> int:
    """静默安装经典版 Outlook"""
    # 微软的安装器支持这些开关；/q 静默、norestart 不重启
    cmd = [exe_path, "/q", "norestart"]
    try:
        p = subprocess.Popen(cmd)
        return p.wait()
    except Exception:
        return -1


def install_office(outlook_only: bool = True, progress=None, log=None):
    """完整流程：下载 -> 安装。返回 (成功?, 说明)"""
    clcid = CLCID_ZH_CN
    try:
        url, total = download_url(clcid)
    except Exception as e:
        return False, "获取下载地址失败：%s" % e

    if log:
        log("下载地址：%s (%.0f MB)" % (url, total / 1024 ** 2))

    tmpdir = tempfile.mkdtemp(prefix="outlook_dl_")
    exe_path = os.path.join(tmpdir, "OutlookSetup.exe")
    try:
        download(url, exe_path, progress)
    except Exception as e:
        return False, "下载失败：%s" % e

    if log:
        log("下载完成，开始安装（可能需要几分钟）...")
    rc = run_installer(exe_path)
    try:
        os.remove(exe_path)
        os.rmdir(tmpdir)
    except Exception:
        pass

    if is_installed():
        return True, "经典版 Outlook 安装完成"
    if rc == 0:
        return True, "安装程序已执行，请稍候并在开始菜单查找 Outlook"
    return False, "安装程序返回码 %d" % rc

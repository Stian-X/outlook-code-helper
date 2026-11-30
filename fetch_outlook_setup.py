# -*- coding: utf-8 -*-
"""下载微软官方经典版 Outlook 引导器（约 7MB）。

这是个第三方二进制（微软自己的 C2R 引导器），不适合进 git 仓库，
所以打包前用这个脚本先下到项目根目录。

用法：
    python fetch_outlook_setup.py
    python fetch_outlook_setup.py en-us     # 换语言
"""

import os
import sys
import urllib.request


def _fix_stdout():
    """控制台默认编码在很多机器上不是 UTF-8（CI 是 cp1252，中文系统是 GBK），
    print 中文会抛 UnicodeEncodeError 把脚本整个打断。统一改成 UTF-8 + 容错。"""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


_fix_stdout()

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "OutlookClassicSetup.exe")

# 微软官方 C2R 引导器地址
URLS = {
    "zh-cn": "https://c2rsetup.officeapps.live.com/c2r/download.aspx"
             "?ProductreleaseID=OutlookRetail&language=zh-cn&platform=def&version=O16GA",
    "zh-tw": "https://c2rsetup.officeapps.live.com/c2r/download.aspx"
             "?ProductreleaseID=OutlookRetail&language=zh-tw&platform=def&version=O16GA",
    "en-us": "https://c2rsetup.officeapps.live.com/c2r/download.aspx"
             "?ProductreleaseID=OutlookRetail&language=en-us&platform=def&version=O16GA",
}

OFFICIAL_PAGE = ("https://support.microsoft.com/zh-cn/outlook/"
                 "install-or-reinstall-classic-outlook-on-a-windows-pc")


def main():
    lang = sys.argv[1] if len(sys.argv) > 1 else "zh-cn"
    url = URLS.get(lang)
    if not url:
        print("语言只支持：%s" % "、".join(URLS))
        return 1

    if os.path.isfile(OUT) and os.path.getsize(OUT) > 1_000_000:
        print("已经下过了：%s（%.1f MB）" % (OUT, os.path.getsize(OUT) / 1024 ** 2))
        return 0

    print("正在下载微软官方经典版 Outlook 引导器（%s）…" % lang)
    print("地址：%s" % url)
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=120) as r, \
                open(OUT, "wb") as f:
            total = 0
            while True:
                chunk = r.read(256 * 1024)
                if not chunk:
                    break
                f.write(chunk)
                total += len(chunk)
                print("  已下载 %.1f MB" % (total / 1024 ** 2), end="\r")
    except Exception as e:
        print("\n下载失败：%s" % e)
        print("可以自己去微软官网下载：%s" % OFFICIAL_PAGE)
        return 1

    print("\n下载完成：%s（%.1f MB）" % (OUT, os.path.getsize(OUT) / 1024 ** 2))
    return 0


if __name__ == "__main__":
    sys.exit(main())

# -*- coding: utf-8 -*-
"""开机自启的命令行开关（逻辑在 app/autostart.py 里，和程序内共用同一套）。

用法：
    python setup_autostart.py status
    python setup_autostart.py enable
    python setup_autostart.py disable
"""

import os
import sys

# 控制台默认编码在很多机器上不是 UTF-8（CI 是 cp1252，中文系统是 GBK），
# print 中文会抛 UnicodeEncodeError 把脚本整个打断。统一改成 UTF-8 + 容错。
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from app import autostart


def show_status():
    print("当前状态：%s" % ("已开启" if autostart.is_enabled() else "未开启"))
    if autostart.is_enabled():
        print("  快捷方式  %s" % autostart.lnk_path())


def main():
    arg = sys.argv[1].lower() if len(sys.argv) > 1 else ""
    if arg in ("enable", "1"):
        print("已开启开机自启" if autostart.enable() else "开启失败（写入被拒绝）")
        show_status()
        return 0
    if arg in ("disable", "2"):
        print("已关闭开机自启" if autostart.disable() else "关闭失败")
        show_status()
        return 0
    if arg == "status":
        show_status()
        return 0

    show_status()
    print("\n  1 = 开启\n  2 = 关闭\n  0 = 什么都不做")
    try:
        c = input("\n输入数字后回车：").strip()
    except (EOFError, KeyboardInterrupt):
        return 0
    if c == "1":
        autostart.enable()
    elif c == "2":
        autostart.disable()
    else:
        print("已跳过")
    print()
    show_status()
    return 0


if __name__ == "__main__":
    sys.exit(main())

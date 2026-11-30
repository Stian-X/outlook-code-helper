# -*- coding: utf-8 -*-
"""打包后处理：删掉 Windows 自带的系统 DLL。

PyInstaller 会把一批 api-ms-win-* / ext-ms-win-* / ucrtbase / vcruntime 等
Windows 自带的 DLL 一起打包，程序启动时再去"修正"它们，
杀毒软件（360、Defender 等）会因此报「修改关键程序 DLL 文件」。

这些 DLL 在 Windows 10/11 上本来就存在，删掉不影响运行。
"""

import glob
import os
import shutil
import sys

PATTERNS = [
    "api-ms-win-*.dll",
    "ext-ms-win-*.dll",
    "ucrtbase.dll",
    "vcruntime140.dll",
    "vcruntime140_1.dll",
    "msvcp140.dll",
    "msvcp140_1.dll",
    "msvcp140_2.dll",
    "msvcp140_atomic_wait.dll",
    "concrt140.dll",
]


def clean(root: str) -> int:
    removed = 0
    freed = 0
    for pat in PATTERNS:
        for p in glob.glob(os.path.join(root, "**", pat), recursive=True):
            try:
                freed += os.path.getsize(p)
                os.remove(p)
                removed += 1
            except Exception as e:
                print("   删不掉 %s: %s" % (os.path.basename(p), e))
    print("删除系统 DLL %d 个，释放 %.1f MB" % (removed, freed / 1024 ** 2))
    return removed


if __name__ == "__main__":
    # 目标目录：命令行参数 > 项目下的 dist\CodeHelper
    if len(sys.argv) > 1:
        target = sys.argv[1]
    else:
        base = os.path.dirname(os.path.abspath(__file__))
        target = os.path.join(base, "dist", "CodeHelper")
    if not os.path.isdir(target):
        print("目录不存在:", target)
        sys.exit(1)
    n = clean(target)
    # 顺带清掉 PyInstaller 的 warn 文件
    for w in glob.glob(os.path.join(target, "**", "*.warn"), recursive=True):
        try:
            os.remove(w)
        except Exception:
            pass
    print("完成" if n else "没有需要清理的文件")

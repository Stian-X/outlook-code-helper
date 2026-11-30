# -*- coding: utf-8 -*-
"""打包后处理：删掉 Windows 自带的系统 DLL。

PyInstaller 会把一批 api-ms-win-* / ext-ms-win-* / ucrtbase / vcruntime 等
Windows 自带的 DLL 一起打包，程序启动时再去"修正"它们，
杀毒软件（360、Defender 等）会因此报「修改关键程序 DLL 文件」。

这些 DLL 在 Windows 10/11 上本来就存在，删掉不影响运行。

注意：这步只是"优化"，不是"必须"。删不掉（文件被占用等）不该让整个构建失败，
所以脚本永远以退出码 0 结束，只在输出里说明情况。
"""

import glob
import os
import sys


def _fix_stdout():
    """控制台默认编码在很多机器上不是 UTF-8（CI 是 cp1252，中文系统是 GBK），
    print 中文会抛 UnicodeEncodeError 把脚本整个打断。统一改成 UTF-8 + 容错。"""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


_fix_stdout()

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
    """删系统 DLL，返回删掉几个。删不掉的跳过，不抛异常。"""
    removed = 0
    freed = 0
    failed = []
    for pat in PATTERNS:
        try:
            hits = glob.glob(os.path.join(root, "**", pat), recursive=True)
        except Exception as e:
            print("   扫描 %s 出错: %s" % (pat, e))
            continue
        for p in hits:
            try:
                freed += os.path.getsize(p)
                os.remove(p)
                removed += 1
            except Exception as e:
                failed.append((os.path.basename(p), str(e)))
    print("删除系统 DLL %d 个，释放 %.1f MB" % (removed, freed / 1024 ** 2))
    if failed:
        print("有 %d 个删不掉（不影响构建）：" % len(failed))
        for name, err in failed[:10]:
            print("   %s: %s" % (name, err))
    return removed


def main():
    # 目标目录：命令行参数 > 当前工作目录下的 dist\CodeHelper
    if len(sys.argv) > 1:
        target = sys.argv[1]
    else:
        target = os.path.join(os.getcwd(), "dist", "CodeHelper")
    if not os.path.isdir(target):
        print("目录不存在，跳过：%s" % target)
        print("（这一步只是删几个冗余 DLL，不影响程序能不能跑）")
        return 0
    clean(target)
    # 顺带清掉 PyInstaller 的 warn 文件
    for w in glob.glob(os.path.join(target, "**", "*.warn"), recursive=True):
        try:
            os.remove(w)
        except Exception:
            pass
    print("完成")
    return 0


if __name__ == "__main__":
    sys.exit(main())

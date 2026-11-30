# -*- coding: utf-8 -*-
"""生成 app_icon.ico（打包用）

优先用 Qt 画好的图保存成 ICO；失败则用 PIL 手工拼一个。
"""
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
OUT = os.path.join(BASE, "app_icon.ico")


def build():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    try:
        from PySide6.QtGui import QGuiApplication
        app = QGuiApplication.instance() or QGuiApplication([])
        from app.icon import make_pixmap
        pm = make_pixmap(256)
        if pm.save(OUT, "ICO"):
            return True
    except Exception as e:
        print("Qt 方式失败：%s" % e)

    # 退路：PIL 画一个
    try:
        from PIL import Image, ImageDraw
        S = 256
        im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([4, 4, S - 4, S - 4], radius=S * 0.26,
                            fill=(70, 110, 235, 255))
        d.rounded_rectangle([52, 72, S - 52, 184], radius=14, fill=(255, 255, 255, 255))
        d.line([(60, 80), (S // 2, 132), (S - 60, 80)], fill=(70, 110, 235, 255), width=10)
        d.ellipse([S - 100, S - 100, S - 62, S - 62], fill=(46, 194, 126, 255))
        d.rectangle([S - 86, S - 78, S - 76, S - 48], fill=(46, 194, 126, 255))
        im.save(OUT, format="ICO", sizes=[(16, 16), (32, 32), (48, 48),
                                           (64, 64), (128, 128), (256, 256)])
        return True
    except Exception as e:
        print("PIL 方式失败：%s" % e)
        return False


if __name__ == "__main__":
    ok = build()
    print("生成成功" if ok else "生成失败", OUT)
    sys.exit(0 if ok else 1)

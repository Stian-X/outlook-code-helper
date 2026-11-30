# -*- coding: utf-8 -*-
"""程序图标：用代码画出来，不依赖图片文件"""

from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import QColor, QIcon, QLinearGradient, QPainter, QPixmap, QPen, QFont, QBrush, QPainterPath


def make_pixmap(size: int = 64) -> QPixmap:
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)

    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, True)

    # 圆角底：蓝紫渐变
    grad = QLinearGradient(0, 0, size, size)
    grad.setColorAt(0.0, QColor("#5B8DEF"))
    grad.setColorAt(1.0, QColor("#3E5BE0"))
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(grad))
    r = size * 0.26
    p.drawRoundedRect(QRectF(1, 1, size - 2, size - 2), r, r)

    # 白色信封
    p.setBrush(QColor("#FFFFFF"))
    m = size * 0.2
    body = QRectF(m, size * 0.28, size - 2 * m, size * 0.44)
    p.drawRoundedRect(body, size * 0.06, size * 0.06)

    # 信封折线（用底色画线）
    p.setPen(QPen(QColor("#3E5BE0"), max(1.6, size * 0.045)))
    path = QPainterPath()
    path.moveTo(body.left() + size * 0.03, body.top() + size * 0.05)
    path.lineTo(body.center().x(), body.center().y() + size * 0.045)
    path.lineTo(body.right() - size * 0.03, body.top() + size * 0.05)
    p.drawPath(path)

    # 右下角小钥匙孔（表示验证码）
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#2EC27E"))
    kr = size * 0.095
    cx, cy = size * 0.74, size * 0.74
    p.drawEllipse(QPointF(cx, cy - kr * 0.4), kr, kr)
    p.drawRect(QRectF(cx - kr * 0.34, cy, kr * 0.68, kr * 1.25))

    p.end()
    return pm


def make_icon() -> QIcon:
    icon = QIcon()
    for s in (16, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(make_pixmap(s))
    return icon

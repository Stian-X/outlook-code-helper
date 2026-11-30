# -*- coding: utf-8 -*-
"""弹窗卡片：仿手机短信通知，点一下就复制验证码。

要点：
- 无边框、圆角、置顶、不抢焦点（Qt.Tool + WindowDoesNotAcceptFocus）
- 右下角堆叠，新的在最下面（靠任务栏），旧的往上顶
- 鼠标移上去暂停倒计时，移开继续
- 点击复制 -> 变绿提示“已复制” -> 1.2 秒后自动消失
"""

from PySide6.QtCore import (Qt, QTimer, QPropertyAnimation, QEasingCurve,
                            QPoint, Signal, QObject, QRect)
from PySide6.QtGui import (QColor, QFont, QGuiApplication, QFontMetrics,
                           QCursor, QPainter, QPainterPath, QPen)
from PySide6.QtWidgets import (QWidget, QFrame, QLabel, QVBoxLayout, QHBoxLayout,
                               QGraphicsDropShadowEffect, QApplication, QToolButton)

CARD_W = 372
SHADOW = 16
GAP = 10
MARGIN = 18

FONT_CN = "Microsoft YaHei UI"
FONT_CODE = "Consolas"


def _font(size, bold=False, family=FONT_CN, spacing=0.0):
    f = QFont(family, size)
    f.setBold(bold)
    if spacing:
        f.setLetterSpacing(QFont.AbsoluteSpacing, spacing)
    return f


class CodeCard(QWidget):
    """单张验证码卡片"""

    closed = Signal(object)   # 参数是卡片自己
    copied = Signal(str)      # 复制成功的验证码

    def __init__(self, mail: dict, cfg: dict):
        super().__init__(None)
        self.mail = mail
        self.cfg = cfg
        self._copied = False
        self._moving = False

        self.setWindowFlags(Qt.Tool | Qt.FramelessWindowHint |
                            Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setFixedWidth(CARD_W + SHADOW * 2)

        self._build_ui()
        self._setup_timer()

    # ---------- 界面 ----------
    def _build_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(SHADOW, SHADOW, SHADOW, SHADOW)

        self.card = QFrame(self)
        self.card.setObjectName("card")
        self.card.setStyleSheet("""
            #card {
                background: #FFFFFF;
                border: 1px solid #E7E9EE;
                border-radius: 14px;
            }
        """)
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(26)
        shadow.setColor(QColor(15, 23, 42, 60))
        shadow.setOffset(0, 6)
        self.card.setGraphicsEffect(shadow)

        outer.addWidget(self.card)

        lay = QVBoxLayout(self.card)
        lay.setContentsMargins(18, 13, 18, 13)
        lay.setSpacing(6)

        # 第一行：来源 + 时间 + 关闭
        top = QHBoxLayout()
        top.setSpacing(6)
        self.lbl_tag = QLabel("验证码")
        self.lbl_tag.setStyleSheet("color:#8A8F98; font-size:11px;")
        self.lbl_tag.setFont(_font(8))
        self.lbl_time = QLabel(self.mail.get("time_text", ""))
        self.lbl_time.setStyleSheet("color:#B0B4BC; font-size:11px;")
        self.lbl_time.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

        # 右上角的关闭按钮
        self.btn_close = QToolButton(self.card)
        self.btn_close.setText("×")
        self.btn_close.setCursor(Qt.PointingHandCursor)
        self.btn_close.setFixedSize(20, 20)
        self.btn_close.setToolTip("关闭")
        self.btn_close.setStyleSheet("""
            QToolButton {
                border: none; background: transparent;
                color: #B0B4BC; font-size: 15px; padding: 0px;
            }
            QToolButton:hover { color: #4B5058; background: #F0F2F5; border-radius: 10px; }
            QToolButton:pressed { background: #E4E7EC; border-radius: 10px; }
        """)
        self.btn_close.clicked.connect(self._dismiss_now)

        top.addWidget(self.lbl_tag)
        top.addStretch(1)
        top.addWidget(self.lbl_time)
        top.addWidget(self.btn_close)
        lay.addLayout(top)

        # 第二行：发件人 / 主题
        title = self.mail.get("sender") or self.mail.get("subject") or "新邮件"
        self.lbl_title = QLabel()
        self.lbl_title.setStyleSheet("color:#1C1C1E;")
        self.lbl_title.setFont(_font(11, bold=True))
        self.lbl_title.setText(self._elide(title, self.lbl_title, CARD_W - 40))
        lay.addWidget(self.lbl_title)

        # 验证码
        code = self.mail.get("code") or ""
        pill = QFrame()
        pill.setObjectName("pill")
        pill.setStyleSheet("#pill { background:#F2F4F8; border-radius:10px; }")
        pill_lay = QHBoxLayout(pill)
        pill_lay.setContentsMargins(14, 6, 14, 6)
        self.lbl_code = QLabel(code)
        self.lbl_code.setStyleSheet("color:#111318;")
        self.lbl_code.setFont(_font(21, bold=True, family=FONT_CODE, spacing=5))
        self.lbl_code.setAlignment(Qt.AlignCenter)
        pill_lay.addWidget(self.lbl_code)
        lay.addWidget(pill)

        # 底部：主题 + 提示
        bottom = QHBoxLayout()
        bottom.setSpacing(8)
        self.lbl_sub = QLabel()
        self.lbl_sub.setStyleSheet("color:#8A8F98; font-size:11px;")
        self.lbl_sub.setFont(_font(8))
        if self.mail.get("sender"):
            sub = self.mail.get("subject", "")
        else:
            sub = self.mail.get("account", "")
        self.lbl_sub.setText(self._elide(sub, self.lbl_sub, CARD_W - 120))
        self.lbl_hint = QLabel("点击复制")
        self.lbl_hint.setStyleSheet("color:#0A84FF; font-size:11px;")
        self.lbl_hint.setFont(_font(8))
        bottom.addWidget(self.lbl_sub)
        bottom.addStretch(1)
        bottom.addWidget(self.lbl_hint)
        lay.addLayout(bottom)

        # 子控件不接收鼠标事件，点击直接落到卡片上
        for w in (self.lbl_tag, self.lbl_time, self.lbl_title,
                  self.lbl_code, self.lbl_sub, self.lbl_hint, pill):
            w.setAttribute(Qt.WA_TransparentForMouseEvents, True)

        self.adjustSize()

    @staticmethod
    def _elide(text: str, label: QLabel, width: int) -> str:
        fm = QFontMetrics(label.font())
        return fm.elidedText(text or "", Qt.ElideRight, max(60, width))

    # ---------- 计时 ----------
    def _setup_timer(self):
        self._secs = int(self.cfg.get("auto_dismiss_sec", 15))
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.close_animated)
        self.timer.start(self._secs * 1000)

    # ---------- 交互 ----------
    def enterEvent(self, e):
        self.timer.stop()
        super().enterEvent(e)

    def leaveEvent(self, e):
        if not self.timer.isActive():
            self.timer.start(max(3, self._secs) * 1000)
        super().leaveEvent(e)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and not self._copied:
            self._copy_code()
        super().mouseReleaseEvent(e)

    def _dismiss_now(self):
        """点右上角 ×：直接关掉，不复制"""
        self.timer.stop()
        self.close_animated()

    def _copy_code(self):
        code = self.mail.get("code") or ""
        if not code:
            return
        QApplication.clipboard().setText(code)
        self._copied = True
        self.lbl_hint.setText("已复制到剪贴板")
        self.lbl_hint.setStyleSheet("color:#34C759; font-size:11px;")
        self.card.setStyleSheet("""
            #card {
                background: #FFFFFF;
                border: 1px solid #B7E8C3;
                border-radius: 14px;
            }
        """)
        self.copied.emit(code)
        self.timer.start(1200)

    # ---------- 动画 ----------
    def show_at(self, target: QPoint, animate=True):
        self.show()
        if animate:
            self.setWindowOpacity(0.0)
            self.move(target + QPoint(0, 34))
            self._slide = QPropertyAnimation(self, b"pos", self)
            self._slide.setDuration(230)
            self._slide.setStartValue(target + QPoint(0, 34))
            self._slide.setEndValue(target)
            self._slide.setEasingCurve(QEasingCurve.OutCubic)
            self._slide.start()
            self._fade = QPropertyAnimation(self, b"windowOpacity", self)
            self._fade.setDuration(180)
            self._fade.setStartValue(0.0)
            self._fade.setEndValue(1.0)
            self._fade.start()
        else:
            self.setWindowOpacity(1.0)
            self.move(target)

    def move_to(self, target: QPoint):
        """被新卡片挤上去时平滑移动"""
        if self.pos() == target:
            return
        self._slide = QPropertyAnimation(self, b"pos", self)
        self._slide.setDuration(180)
        self._slide.setStartValue(self.pos())
        self._slide.setEndValue(target)
        self._slide.setEasingCurve(QEasingCurve.OutCubic)
        self._slide.start()

    def close_animated(self):
        if self._moving:
            return
        self._moving = True
        self._fade = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade.setDuration(150)
        self._fade.setStartValue(self.windowOpacity())
        self._fade.setEndValue(0.0)
        self._fade.finished.connect(self._finish_close)
        self._fade.start()

    def _finish_close(self):
        self.closed.emit(self)
        self.hide()
        self.deleteLater()


class PopupManager(QObject):
    """管理多张卡片的堆叠与位置"""

    def __init__(self, cfg, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self.cards = []   # 索引 0 最靠下（最新）

    def _screen_rect(self) -> QRect:
        scr = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        return scr.availableGeometry()

    def show_mail(self, mail: dict):
        card = CodeCard(mail, self.cfg)
        card.closed.connect(self._on_closed)
        card.copied.connect(lambda c: None)
        self.cards.insert(0, card)
        card.show_at(self._pos_for(0))
        self._reflow(animate_from=1)
        return card

    def _pos_for(self, index: int) -> QPoint:
        r = self._screen_rect()
        y = r.bottom() - MARGIN
        for i in range(index):
            y -= self.cards[i].height() + GAP
        y -= self.cards[index].height()
        x = r.right() - MARGIN - self.cards[index].width()
        return QPoint(x, y)

    def _reflow(self, animate_from: int = 0):
        for i, c in enumerate(self.cards):
            target = self._pos_for(i)
            if i >= animate_from or i > 0:
                c.move_to(target)
            else:
                c.move(target)

    def _on_closed(self, card):
        if card in self.cards:
            self.cards.remove(card)
        self._reflow()

    def close_all(self):
        for c in list(self.cards):
            c.hide()
            c.deleteLater()
        self.cards.clear()

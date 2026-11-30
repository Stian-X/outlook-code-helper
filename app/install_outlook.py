# -*- coding: utf-8 -*-
"""「没有找到经典版 Outlook」的询问对话框 + 下载安装进度。"""

import os
import subprocess
import sys

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel,
                               QPushButton, QProgressBar, QMessageBox, QFrame)

from . import outlook_install


class _InstallThread(QThread):
    progress = Signal(int, int)      # 已下字节, 总字节
    finished_ok = Signal(str)
    failed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._log = []

    def run(self):
        try:
            ok, msg = outlook_install.install_office(
                progress=lambda d, t: self.progress.emit(d, t),
                log=lambda s: self._log.append(s))
            if ok:
                self.finished_ok.emit(msg)
            else:
                self.failed.emit(msg)
        except Exception as e:
            self.failed.emit(str(e))


class InstallOutlookDialog(QDialog):
    """问用户要不要装经典版 Outlook"""

    def __init__(self, has_new: bool = False, parent=None):
        super().__init__(parent)
        self.has_new = has_new
        self._thread = None
        self.accepted_install = False

        self.setWindowTitle("需要经典版 Outlook")
        self.setFixedSize(520, 330)
        self.setStyleSheet("""
            QDialog { background:#FFFFFF; }
            QLabel { font-family:'Microsoft YaHei UI'; }
            QLabel#title { font-size:17px; font-weight:600; color:#111318; }
            QLabel#body  { font-size:13px; color:#4B5058; }
            QLabel#note  { font-size:12px; color:#8A8F98; }
            QFrame#box   { background:#F6F7F9; border-radius:10px; }
            QProgressBar { border:none; background:#E4E7EC; border-radius:5px; height:10px; }
            QProgressBar::chunk { background:#3E5BE0; border-radius:5px; }
            QPushButton#primary {
                background:#3E5BE0; color:#FFFFFF; border:none;
                border-radius:9px; padding:10px 22px; font-size:13px;
            }
            QPushButton#primary:hover { background:#3550CC; }
            QPushButton#primary:disabled { background:#B9C0CC; }
            QPushButton#ghost {
                background:transparent; color:#6B7280; border:none;
                font-size:13px; padding:10px;
            }
            QPushButton#ghost:hover { color:#111318; }
        """)

        self._build()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 24, 28, 22)
        lay.setSpacing(0)

        t = QLabel("没有找到经典版 Outlook")
        t.setObjectName("title")
        lay.addWidget(t)
        lay.addSpacing(10)

        if self.has_new:
            body = ("检测到你装的是<b>新版 Outlook</b>（窗口像浏览器那个）。\n"
                    "本工具需要<b>经典版 Outlook</b>——只有它支持后台读取邮件。\n\n"
                    "可以现在装上经典版，两者可以共存，"
                    "装完在开始菜单里找带「传统/经典」字样的 Outlook。")
        else:
            body = ("本工具通过经典版 Outlook 读取邮件。\n\n"
                    "你的电脑上没装经典版 Outlook。要现在装吗？\n"
                    "（微软官方安装包，约 400 MB，下载需要几分钟）")
        b = QLabel(body)
        b.setObjectName("body")
        b.setWordWrap(True)
        lay.addWidget(b)
        lay.addSpacing(14)

        box = QFrame()
        box.setObjectName("box")
        bl = QVBoxLayout(box)
        bl.setContentsMargins(14, 12, 14, 12)
        bl.setSpacing(8)
        self.lbl_status = QLabel("准备就绪")
        self.lbl_status.setObjectName("note")
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setRange(0, 100)
        self.bar.setVisible(False)
        bl.addWidget(self.lbl_status)
        bl.addWidget(self.bar)
        lay.addWidget(box)
        lay.addSpacing(10)

        self.lbl_note = QLabel("也可以之后手动安装，或换用不需要 Outlook 的方案。")
        self.lbl_note.setObjectName("note")
        self.lbl_note.setWordWrap(True)
        lay.addWidget(self.lbl_note)
        lay.addStretch(1)

        foot = QHBoxLayout()
        self.btn_skip = QPushButton("暂不安装")
        self.btn_skip.setObjectName("ghost")
        self.btn_skip.clicked.connect(self._on_skip)
        self.btn_ok = QPushButton("下载并安装")
        self.btn_ok.setObjectName("primary")
        self.btn_ok.clicked.connect(self._on_install)
        foot.addWidget(self.btn_skip)
        foot.addStretch(1)
        foot.addWidget(self.btn_ok)
        lay.addLayout(foot)

    # ---------------- 逻辑 ----------------
    def _on_skip(self):
        self.accepted_install = False
        self.reject()

    def _on_install(self):
        self.btn_ok.setEnabled(False)
        self.btn_ok.setText("正在下载…")
        self.btn_skip.setEnabled(False)
        self.bar.setVisible(True)
        self.bar.setRange(0, 0)      # 不确定进度

        self._thread = _InstallThread(self)
        self._thread.progress.connect(self._on_progress)
        self._thread.finished_ok.connect(self._on_ok)
        self._thread.failed.connect(self._on_fail)
        self._thread.start()

    def _on_progress(self, done, total):
        if total > 0:
            self.bar.setRange(0, 100)
            pct = int(done * 100 / total)
            self.bar.setValue(pct)
            self.lbl_status.setText("正在下载… %.0f%%（%.0f / %.0f MB）"
                                    % (pct, done / 1024 ** 2, total / 1024 ** 2))
        else:
            self.lbl_status.setText("正在下载… %.0f MB" % (done / 1024 ** 2))

    def _on_ok(self, msg):
        self.bar.setRange(0, 100)
        self.bar.setValue(100)
        self.lbl_status.setText(msg)
        self.accepted_install = True
        QMessageBox.information(
            self, "安装完成",
            msg + "\n\n接下来请在 Outlook 里登录你的邮箱账号，"
                  "然后重新打开本工具即可。")
        self.accept()

    def _on_fail(self, msg):
        self.bar.setVisible(False)
        self.lbl_status.setText("安装失败：%s" % msg)
        self.btn_ok.setEnabled(True)
        self.btn_ok.setText("重试")
        self.btn_skip.setEnabled(True)
        self.lbl_note.setText(
            "如果安装失败，可以手动到微软官网下载：\n"
            "https://support.microsoft.com/zh-cn/outlook/install-or-reinstall-classic-outlook-on-a-windows-pc")

    def closeEvent(self, e):
        if self._thread and self._thread.isRunning():
            self._thread.terminate()
            self._thread.wait(2000)
        super().closeEvent(e)

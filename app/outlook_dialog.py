# -*- coding: utf-8 -*-
"""缺少经典版 Outlook 时的询问弹窗 + 下载安装进度。"""

import os
import subprocess
import sys

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel,
                               QPushButton, QProgressBar, QMessageBox, QFrame)

from . import outlook_setup


class _DownloadThread(QThread):
    done = Signal(bool, str)          # (成功?, 说明)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._ok = False
        self._msg = ""

    def run(self):
        try:
            path, pid = outlook_setup.install_outlook()
            self._ok = True
            self._msg = path
        except Exception as e:
            self._ok = False
            self._msg = str(e)

    def result(self):
        return self._ok, self._msg


class OutlookInstallDialog(QDialog):
    """问用户要不要装经典版 Outlook。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("需要经典版 Outlook")
        self.setFixedSize(560, 350)
        self.setObjectName("root")
        self.setStyleSheet("""
            QDialog#root { background:#FFFFFF; }
            QLabel { font-family:'Microsoft YaHei UI'; font-size:13px; color:#374151; }
            QLabel#title { font-size:19px; font-weight:600; color:#111318; }
            QLabel#muted { font-size:12px; color:#8A8F98; }
            QFrame#tip { background:#FFF8E8; border:1px solid #F5D9A0; border-radius:10px; }
            QProgressBar {
                border:1px solid #E7E9EE; border-radius:8px; height:10px;
                background:#F2F4F8; text-align:center;
            }
            QProgressBar::chunk { background:#3E5BE0; border-radius:8px; }
            QPushButton#primary {
                background:#3E5BE0; color:#FFFFFF; border:none;
                border-radius:9px; padding:10px 24px; font-size:13px;
            }
            QPushButton#primary:hover { background:#3550CC; }
            QPushButton#ghost {
                background:#FFFFFF; border:1px solid #DDE1E7; border-radius:9px;
                padding:10px 20px; font-size:13px; color:#6B7280;
            }
            QPushButton#ghost:hover { background:#F7F8FA; }
        """)

        self._dl = None
        self._build()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 24, 28, 20)
        lay.setSpacing(12)

        t = QLabel("这台电脑上没有「经典版 Outlook」")
        t.setObjectName("title")
        lay.addWidget(t)

        d = QLabel(
            "验证码助手需要读取 Outlook 收件箱里的验证码。\n\n"
            "• 新版 Outlook（Microsoft Store 那个）没有对外接口，读不到邮件；\n"
            "• 经典版 Outlook 才有，本程序会自动读取它的收件箱。")
        d.setWordWrap(True)
        lay.addWidget(d)

        tip = QFrame()
        tip.setObjectName("tip")
        tl = QVBoxLayout(tip)
        tl.setContentsMargins(13, 11, 13, 11)
        tl.setSpacing(5)
        t1 = QLabel("两种装法，选一个：")
        t1.setObjectName("muted")
        t2 = QLabel("· 一键安装 —— 用程序自带的正版安装器，自动下完装好")
        t2.setObjectName("muted")
        t3 = QLabel("· 自己去官网下载 —— 只打开微软官方页面，你自己装")
        t3.setObjectName("muted")
        t4 = QLabel("两条路装的都是同一个微软官方版本，约 1GB，需要联网。")
        t4.setObjectName("muted")
        for w in (t1, t2, t3, t4):
            tl.addWidget(w)
        lay.addWidget(tip)

        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setTextVisible(False)
        self.bar.setVisible(False)
        lay.addWidget(self.bar)

        self.lbl_status = QLabel("")
        self.lbl_status.setObjectName("muted")
        self.lbl_status.setVisible(False)
        lay.addWidget(self.lbl_status)

        lay.addStretch(1)

        foot = QHBoxLayout()
        self.btn_later = QPushButton("以后再说")
        self.btn_later.setObjectName("ghost")
        self.btn_later.clicked.connect(self.reject)
        self.btn_link = QPushButton("自己去官网下载")
        self.btn_link.setObjectName("ghost")
        self.btn_link.clicked.connect(self._open_official)
        self.btn_ok = QPushButton("一键安装（推荐）")
        self.btn_ok.setObjectName("primary")
        self.btn_ok.setDefault(True)
        self.btn_ok.clicked.connect(self._start)
        foot.addWidget(self.btn_later)
        foot.addWidget(self.btn_link)
        foot.addStretch(1)
        foot.addWidget(self.btn_ok)
        lay.addLayout(foot)

    # ------------------------------------------------------------------
    def _open_official(self):
        """打开微软官方的经典版 Outlook 下载页，用户自己装"""
        import webbrowser
        from .outlook_setup import OFFICIAL_PAGE
        try:
            webbrowser.open(OFFICIAL_PAGE)
        except Exception:
            pass
        QMessageBox.information(
            self, "去官网下载",
            "已在浏览器打开微软官方页面。\n\n"
            "在页面里选择「中文（简体）」→ 点「下载」，安装完成后"
            "回到这个程序点「重新检测」即可。")
        self.reject()

    def _start(self):
        self.btn_ok.setEnabled(False)
        self.btn_later.setEnabled(False)
        self.bar.setVisible(True)
        self.lbl_status.setVisible(True)
        self.lbl_status.setText("正在下载微软官方安装程序…")

        self._dl = _DownloadThread(self)
        self._dl.done.connect(self._on_done)
        self._dl.start()
        self.bar.setRange(0, 0)   # 不确定进度

    def _on_done(self, ok, msg):
        if ok:
            self.lbl_status.setText("安装程序已启动，正在安装 Outlook…")
            self.bar.setRange(0, 100)
            self.bar.setValue(100)
            QMessageBox.information(
                self, "正在安装",
                "微软安装程序已经启动，会在后台下载并安装经典版 Outlook。\n\n"
                "装完后本程序会自动连上；如果提示要先登录 Outlook 账号，登录一下即可。")
            self.accept()
        else:
            self.lbl_status.setText("下载失败：%s" % msg[:80])
            self.bar.setVisible(False)
            self.btn_ok.setEnabled(True)
            self.btn_later.setEnabled(True)
            self.btn_ok.setText("重试")


def check_and_offer(parent=None) -> bool:
    """检测经典版 Outlook；没有就问用户要不要装。

    返回 True 表示用户同意安装（安装已启动）。"""
    if outlook_setup.is_classic_outlook_installed():
        return False
    dlg = OutlookInstallDialog(parent)
    return dlg.exec() == QDialog.Accepted

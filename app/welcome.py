# -*- coding: utf-8 -*-
"""首次启动的欢迎页：说明它干什么、一键修好 Outlook 读取、并征得开机自启的同意。"""

from datetime import datetime, timedelta

from PySide6.QtCore import Qt, QThread, Signal, QTimer
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                               QFrame, QCheckBox, QPushButton, QMessageBox)

from . import autostart, permission, outlook_setup
from .config import CONFIG_PATH, save_json
from .help import HelpDialog
from .icon import make_pixmap
from .outlook_dialog import OutlookInstallDialog
from .sources import OutlookComSource, SourceError


class _CheckThread(QThread):
    done = Signal(bool, str)

    def run(self):
        try:
            src = OutlookComSource()
            src.fetch(datetime.now() - timedelta(minutes=3), set(), limit=1)
            who = ("：" + src._account) if getattr(src, "_account", "") else ""
            self.done.emit(True, "经典 Outlook 已连接" + who)
        except SourceError as e:
            self.done.emit(False, str(e))
        except Exception as e:
            self.done.emit(False, "检测失败：%s" % e)


class _FixThread(QThread):
    done = Signal(bool, str)

    def run(self):
        ok, msg = permission.apply_elevated()
        self.done.emit(ok, msg)


class WelcomeWindow(QWidget):
    def __init__(self, cfg, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self._checker = None
        self._fixer = None

        self.setWindowTitle("验证码助手 · 首次设置")
        self.setFixedSize(660, 610)
        self.setObjectName("root")
        self.setStyleSheet("""
            QWidget#root { background:#FFFFFF; }
            QLabel { font-family:'Microsoft YaHei UI'; }
            QLabel#title { font-size:23px; font-weight:600; color:#111318; }
            QLabel#sub   { font-size:13px; color:#6B7280; }
            QLabel#stepT { font-size:13px; color:#111318; font-weight:600; }
            QLabel#stepD { font-size:12px; color:#8A8F98; }
            QLabel#badge {
                background:#EEF2FF; color:#3E5BE0; border-radius:9px;
                font-size:12px; font-weight:600;
            }
            QFrame#status { background:#F6F7F9; border-radius:12px; }
            QLabel#stTxt { font-size:12px; color:#4B5058; }
            QCheckBox { font-size:13px; color:#111318; }
            QPushButton#primary {
                background:#3E5BE0; color:#FFFFFF; border:none;
                border-radius:9px; padding:11px 26px; font-size:13px;
            }
            QPushButton#primary:hover { background:#3550CC; }
            QPushButton#small {
                background:#3E5BE0; color:#FFFFFF; border:none;
                border-radius:8px; padding:6px 14px; font-size:12px;
            }
            QPushButton#small:hover { background:#3550CC; }
            QPushButton#ghost {
                background:transparent; color:#6B7280; border:none;
                font-size:12px; padding:6px;
            }
            QPushButton#ghost:hover { color:#111318; }
        """)

        self._build()
        self._start_check()

    # ---------------------------------------------------------------- 界面
    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(40, 30, 40, 24)
        root.setSpacing(0)

        head = QHBoxLayout()
        head.setSpacing(14)
        ic = QLabel()
        ic.setPixmap(make_pixmap(56))
        ic.setFixedSize(56, 56)
        head.addWidget(ic)
        titles = QVBoxLayout()
        titles.setSpacing(4)
        t = QLabel("验证码助手")
        t.setObjectName("title")
        s = QLabel("邮件里的验证码，自动弹到你眼前")
        s.setObjectName("sub")
        titles.addWidget(t)
        titles.addWidget(s)
        head.addLayout(titles)
        head.addStretch(1)
        root.addLayout(head)

        root.addSpacing(22)

        for num, head_txt, desc in (
            ("1", "自动收信", "每 3 秒检查一次 Outlook 收件箱，不用你开邮箱"),
            ("2", "认出验证码", "从正文里抠出 4~8 位数字，自动排除订单号、网址"),
            ("3", "弹卡片复制", "右下角浮出卡片，点一下进剪贴板，点 × 关掉"),
        ):
            row = QHBoxLayout()
            row.setSpacing(12)
            badge = QLabel(num)
            badge.setObjectName("badge")
            badge.setAlignment(Qt.AlignCenter)
            badge.setFixedSize(18, 18)
            row.addWidget(badge, 0, Qt.AlignTop)
            col = QVBoxLayout()
            col.setSpacing(2)
            a = QLabel(head_txt)
            a.setObjectName("stepT")
            b = QLabel(desc)
            b.setObjectName("stepD")
            col.addWidget(a)
            col.addWidget(b)
            row.addLayout(col, 1)
            root.addLayout(row)
            root.addSpacing(13)

        root.addSpacing(4)

        # 状态卡片：检测 + 一键授权
        card = QFrame()
        card.setObjectName("status")
        cl = QHBoxLayout(card)
        cl.setContentsMargins(14, 10, 12, 10)
        cl.setSpacing(9)
        self.dot = QLabel("●")
        self.dot.setStyleSheet("color:#B0B4BC; font-size:12px;")
        self.st_txt = QLabel("正在检测 Outlook…")
        self.st_txt.setObjectName("stTxt")
        self.btn_fix = QPushButton("授权并修复")
        self.btn_fix.setObjectName("small")
        self.btn_fix.setVisible(False)
        self.btn_fix.clicked.connect(self._do_fix)
        self.btn_install = QPushButton("安装 Outlook")
        self.btn_install.setObjectName("small")
        self.btn_install.setVisible(False)
        self.btn_install.clicked.connect(self._do_install)
        self.btn_recheck = QPushButton("重新检测")
        self.btn_recheck.setObjectName("ghost")
        self.btn_recheck.clicked.connect(self._start_check)
        cl.addWidget(self.dot)
        cl.addWidget(self.st_txt, 1)
        cl.addWidget(self.btn_install)
        cl.addWidget(self.btn_fix)
        cl.addWidget(self.btn_recheck)
        root.addWidget(card)

        root.addSpacing(18)

        # 开机自启（征求同意）
        self.chk = QCheckBox("开机时自动在后台启动")
        self.chk.setChecked(bool(self.cfg.get("_autostart", False)))
        root.addWidget(self.chk)
        hint = QLabel("开启后开机会自动在托盘运行，不弹窗、不打扰；随时可在托盘右键里关闭。")
        hint.setObjectName("stepD")
        hint.setWordWrap(True)
        hint.setContentsMargins(24, 4, 0, 0)
        root.addWidget(hint)

        root.addStretch(1)

        note = QLabel("全程在本机运行：只读你自己的 Outlook，不联网上传、不保存密码。")
        note.setObjectName("stepD")
        note.setWordWrap(True)
        root.addWidget(note)
        root.addSpacing(10)

        foot = QHBoxLayout()
        self.btn_doc = QPushButton("使用说明")
        self.btn_doc.setObjectName("ghost")
        self.btn_doc.clicked.connect(lambda: HelpDialog(self).exec())
        self.btn_ok = QPushButton("开始使用")
        self.btn_ok.setObjectName("primary")
        self.btn_ok.setDefault(True)
        self.btn_ok.clicked.connect(self._accept)
        foot.addWidget(self.btn_doc)
        foot.addStretch(1)
        foot.addWidget(self.btn_ok)
        root.addLayout(foot)

    # ---------------------------------------------------------------- 检测
    def _start_check(self):
        self.dot.setStyleSheet("color:#B0B4BC; font-size:12px;")
        self.st_txt.setText("正在检测 Outlook…")
        self.btn_recheck.setEnabled(False)
        self.btn_fix.setVisible(False)
        self._checker = _CheckThread(self)
        self._checker.done.connect(self._on_checked)
        self._checker.start()

    def _on_checked(self, ok: bool, msg: str):
        self.btn_recheck.setEnabled(True)
        if ok:
            self.dot.setStyleSheet("color:#2EC27E; font-size:12px;")
            self.st_txt.setText(msg)
            self.btn_fix.setVisible(False)
            self.btn_ok.setEnabled(True)
            return

        self.dot.setStyleSheet("color:#E5484D; font-size:12px;")
        applied = permission.is_applied()
        if not applied:
            self.st_txt.setText("还没授权读取邮件，点右边修复")
            self.btn_fix.setVisible(True)
        else:
            self.st_txt.setText(msg[:64])
            self.btn_fix.setVisible(True)
        self.btn_ok.setEnabled(True)

        # 没装经典版 Outlook -> 给出安装入口
        if not outlook_setup.is_classic_outlook_installed():
            self.btn_install.setVisible(True)
            self.st_txt.setText("没有检测到经典版 Outlook，需要先安装")

    # ---------------------------------------------------------------- 授权
    def _do_fix(self):
        self.btn_fix.setEnabled(False)
        self.btn_fix.setText("等待授权…")
        self._fixer = _FixThread(self)
        self._fixer.done.connect(self._on_fixed)
        self._fixer.start()

    def _on_fixed(self, ok: bool, msg: str):
        self.btn_fix.setEnabled(True)
        self.btn_fix.setText("授权并修复")
        if not ok:
            QMessageBox.information(self, "没有完成", msg)
            return
        r = QMessageBox.question(
            self, "授权成功",
            "已写入授权。需要重启 Outlook 才生效（会关掉当前 Outlook 窗口），现在重启吗？",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
        if r == QMessageBox.Yes:
            permission.restart_outlook()
            QTimer.singleShot(9000, self._start_check)
        else:
            self._start_check()

    # ---------------------------------------------------------------- 安装 Outlook
    def _do_install(self):
        dlg = OutlookInstallDialog(self)
        if dlg.exec() == dlg.Accepted:
            self.btn_install.setVisible(False)
            self.lbl_status_install = "安装中，装着 Outlook 期间程序会继续尝试连接"
            QTimer.singleShot(120000, self._start_check)

    # ---------------------------------------------------------------- 收尾
    def _accept(self):
        want = self.chk.isChecked()
        ok = autostart.set_enabled(want)
        self.cfg["onboarded"] = True
        self.cfg["autostart"] = bool(want and ok)
        self.cfg.pop("_autostart", None)
        try:
            save_json(CONFIG_PATH, self.cfg)
        except Exception:
            pass
        self.close()

    def closeEvent(self, e):
        # 直接关窗口也标记已引导，免得每次开机都弹
        if not self.cfg.get("onboarded"):
            self.cfg["onboarded"] = True
            self.cfg.pop("_autostart", None)
            try:
                save_json(CONFIG_PATH, self.cfg)
            except Exception:
                pass
        super().closeEvent(e)

    def showEvent(self, e):
        super().showEvent(e)
        self.raise_()
        self.activateWindow()

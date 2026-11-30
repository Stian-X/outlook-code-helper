# -*- coding: utf-8 -*-
"""历史记录窗口：所有收到的验证码留档，点一行就复制"""

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                               QTableWidget, QTableWidgetItem, QHeaderView,
                               QPushButton, QAbstractItemView, QApplication)

from .config import load_history, save_history


class HistoryWindow(QWidget):
    def __init__(self, cfg):
        super().__init__(None)
        self.cfg = cfg
        self.setWindowTitle("验证码历史记录")
        self.resize(760, 480)
        self.setStyleSheet("""
            QWidget { background:#F7F8FA; font-family:'Microsoft YaHei UI'; font-size:13px; }
            QTableWidget {
                background:#FFFFFF; border:1px solid #E7E9EE; border-radius:10px;
                gridline-color:#F0F1F4; selection-background-color:#E8F0FF;
                selection-color:#111318;
            }
            QHeaderView::section {
                background:#FBFBFC; color:#6B7280; border:none;
                border-bottom:1px solid #E7E9EE; padding:8px; font-weight:600;
            }
            QPushButton {
                background:#FFFFFF; border:1px solid #DDE1E7; border-radius:8px;
                padding:7px 14px; color:#374151;
            }
            QPushButton:hover { background:#F2F4F8; }
            QPushButton#primary { background:#3E5BE0; border:none; color:#FFFFFF; }
            QPushButton#primary:hover { background:#3550CC; }
        """)
        self._build()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(12)

        head = QHBoxLayout()
        title = QLabel("收到的验证码")
        title.setStyleSheet("font-size:17px; font-weight:600; color:#111318;")
        self.lbl_status = QLabel("")
        self.lbl_status.setStyleSheet("color:#8A8F98; font-size:12px;")
        head.addWidget(title)
        head.addSpacing(10)
        head.addWidget(self.lbl_status)
        head.addStretch(1)
        lay.addLayout(head)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["时间", "验证码", "来源", "邮件主题"])
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setShowGrid(False)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Fixed)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Fixed)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Fixed)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.table.setColumnWidth(0, 140)
        self.table.setColumnWidth(1, 110)
        self.table.setColumnWidth(2, 170)
        self.table.cellClicked.connect(self._on_click)
        lay.addWidget(self.table, 1)

        foot = QHBoxLayout()
        tip = QLabel("点任意一行即可复制验证码")
        tip.setStyleSheet("color:#8A8F98; font-size:12px;")
        self.btn_copy = QPushButton("复制选中")
        self.btn_copy.setObjectName("primary")
        self.btn_copy.clicked.connect(self._copy_selected)
        self.btn_clear = QPushButton("清空记录")
        self.btn_clear.clicked.connect(self._clear)
        foot.addWidget(tip)
        foot.addStretch(1)
        foot.addWidget(self.btn_clear)
        foot.addWidget(self.btn_copy)
        lay.addLayout(foot)

        self.reload()

    # ---------- 数据 ----------
    def reload(self):
        items = load_history()
        items = list(reversed(items))   # 新的在上
        self.table.setRowCount(len(items))
        for row, it in enumerate(items):
            t = QTableWidgetItem(it.get("time", ""))
            t.setForeground(QColor("#6B7280"))
            code = QTableWidgetItem(it.get("code", ""))
            f = QFont("Consolas", 12)
            f.setBold(True)
            code.setFont(f)
            code.setForeground(QColor("#111318"))
            src = QTableWidgetItem(it.get("sender") or it.get("account", "") or "Outlook")
            src.setForeground(QColor("#6B7280"))
            subj = QTableWidgetItem(it.get("subject", ""))
            subj.setForeground(QColor("#374151"))
            for col, w in ((0, t), (1, code), (2, src), (3, subj)):
                self.table.setItem(row, col, w)
        self.lbl_status.setText("共 %d 条" % len(items))

    def add(self, mail: dict):
        items = load_history()
        items.append({
            "time": mail["received"].strftime("%Y-%m-%d %H:%M:%S") if mail.get("received") else "",
            "code": mail.get("code") or "",
            "sender": mail.get("sender") or "",
            "account": mail.get("account") or "",
            "subject": mail.get("subject") or "",
        })
        save_history(items, int(self.cfg.get("history_limit", 300)))
        if self.isVisible():
            self.reload()

    # ---------- 交互 ----------
    def _on_click(self, row, _col):
        item = self.table.item(row, 1)
        if item and item.text():
            QApplication.clipboard().setText(item.text())
            self.lbl_status.setText("已复制 %s" % item.text())

    def _copy_selected(self):
        rows = self.table.selectionModel().selectedRows() if self.table.selectionModel() else []
        if rows:
            self._on_click(rows[0].row(), 1)

    def _clear(self):
        save_history([], int(self.cfg.get("history_limit", 300)))
        self.reload()
        self.lbl_status.setText("记录已清空")

    def showEvent(self, e):
        self.reload()
        super().showEvent(e)

    def closeEvent(self, e):
        # 关窗口不退出程序，只是隐藏
        e.ignore()
        self.hide()

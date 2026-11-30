#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Outlook 验证码助手 —— 收邮件、抠验证码、弹卡片、点一下复制。

用法：
  python main.py          正常启动（托盘常驻）
  python main.py --demo   只弹几张示例卡片，用来检查外观
  python main.py --check  只在命令行检查一次收信是否正常
"""

import os
import sys
import time
import logging
import traceback
from datetime import datetime, timedelta

BASE = os.path.dirname(os.path.abspath(__file__))
if BASE not in sys.path:
    sys.path.insert(0, BASE)

from app.config import (APP_DIR, LOG_DIR, CONFIG_PATH, load_config, _ensure_dir,
                        save_json)
from app.sources import OutlookComSource, ImapOAuthSource, SourceError, load_tokens
from app.parser import extract_code
from app.worker import MailWorker
from app import guard

LOG_PATH = os.path.join(LOG_DIR, "app.log")


def setup_log():
    _ensure_dir()
    logging.basicConfig(
        filename=LOG_PATH,
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        encoding="utf-8",
    )
    # Windows 控制台默认是 GBK，邮件主题里只要有一个韩文/emoji 字符
    # print 就会抛 UnicodeEncodeError 把程序整个打断。改成 UTF-8 +
    # 遇到编不出来的字符用 ? 代替，不让一条奇怪的主题毁掉整个自检。
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def build_source(cfg):
    """按配置和已有授权挑收信引擎"""
    tokens = load_tokens()
    mode = cfg.get("source", "auto")
    if mode == "imap" or (mode == "auto" and tokens.get("refresh_token")):
        if not tokens.get("refresh_token"):
            raise SourceError(
                "还没有完成 OAuth 授权。请先双击「配置授权.cmd」完成一次授权。",
                kind="auth")
        return ImapOAuthSource(tokens.get("client_id", ""), tokens.get("account", ""), tokens)
    return OutlookComSource()


GUARD_HELP = (
    "Outlook 正在拦截脚本读取邮件（微软的「程序化访问」保护）。\n\n"
    "二选一解决：\n"
    "1) 打开 Outlook → 文件 → 选项 → 信任中心 → 信任中心设置 → 程序化访问 → "
    "选「从不向我发出可疑活动警告」→ 确定；\n"
    "2) 或者改用 OAuth 授权：双击「配置授权.cmd」。"
)


# ------------------------------------------------------------------ 命令行模式

def run_check():
    cfg = load_config()
    try:
        src = build_source(cfg)
        mails = src.fetch(datetime.now() - timedelta(days=2), set(), limit=10)
        print("收信引擎：%s" % src.name)
        print("取到 %d 封邮件" % len(mails))
        for m in mails[:8]:
            res = extract_code(m["subject"], m["body"])
            print("  [%s] %s | 验证码=%s (%s)" % (
                m["received"].strftime("%m-%d %H:%M"),
                ("%s | %s" % (m.get("sender", ""), m["subject"]))[:70],
                res["code"], res["how"]))
        return 0
    except SourceError as e:
        print("失败：%s" % e)
        if e.kind == "guard":
            print(GUARD_HELP)
        return 1
    except Exception as e:
        print("异常：%s" % e)
        traceback.print_exc()
        return 1


# ------------------------------------------------------------------ 图形界面

def run_gui(argv):
    from PySide6.QtCore import Qt, QTimer, QObject, Slot, QThread, Signal
    from PySide6.QtWidgets import QApplication, QSystemTrayIcon, QMenu, QMessageBox
    from PySide6.QtGui import QAction, QGuiApplication

    from app.icon import make_icon
    from app.popup import PopupManager
    from app.history import HistoryWindow
    from app import autostart
    from app.welcome import WelcomeWindow

    app = QApplication(argv)
    app.setQuitOnLastWindowClosed(False)
    icon = make_icon()
    app.setWindowIcon(icon)

    cfg = load_config()

    # 单实例：已经有同名互斥体就退出，避免开两个弹两份
    try:
        import win32event
        import win32api
        _mutex = win32event.CreateMutex(None, False, "OutlookCodeHelper_SingleInstance")
        if win32api.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
            return 0
    except Exception:
        _mutex = None

    popups = PopupManager(cfg)
    history = HistoryWindow(cfg)

    if "--demo" in argv:
        demo = [
            {"sender": "Microsoft 账户团队", "subject": "你的 Microsoft 登录验证码",
             "code": "482913", "time_text": "14:32", "account": "demo@outlook.com",
             "received": None},
            {"sender": "GitHub", "subject": "[GitHub] Please verify your device",
             "code": "719304", "time_text": "14:29", "account": "", "received": None},
            {"sender": "", "subject": "Steam 客服验证", "code": "2231",
             "time_text": "14:25", "account": "demo@outlook.com", "received": None},
        ]
        for i, m in enumerate(reversed(demo)):
            QTimer.singleShot(400 + i * 700, lambda mm=m: popups.show_mail(mm))
        QTimer.singleShot(22000, app.quit)
        return app.exec()

    # ---- 托盘 ----
    tray = QSystemTrayIcon(icon, app)
    tray.setToolTip("Outlook 验证码助手")
    menu = QMenu()

    act_status = QAction("正在连接…", menu)
    act_status.setEnabled(False)
    menu.addAction(act_status)
    menu.addSeparator()

    act_hist = QAction("历史记录", menu)
    act_check = QAction("立即检查", menu)
    act_pause = QAction("暂停接收", menu)
    act_auto = QAction("开机自启", menu)
    act_auto.setCheckable(True)
    act_auto.setChecked(autostart.is_enabled())
    act_test = QAction("显示测试卡片", menu)
    act_help = QAction("使用说明", menu)
    act_fix = QAction("修复读取授权…", menu)
    act_open = QAction("打开程序目录", menu)
    act_quit = QAction("退出", menu)
    for a in (act_hist, act_check, act_pause, act_auto, act_test,
              act_help, act_fix, act_open):
        menu.addAction(a)
    menu.addSeparator()
    menu.addAction(act_quit)
    tray.setContextMenu(menu)
    tray.show()

    def show_history():
        history.show()
        history.raise_()
        history.activateWindow()

    # ---- 界面控制器：必须是主线程里的 QObject，否则弹窗会在后台线程创建而失败 ----
    class UiController(QObject):
        def __init__(self):
            super().__init__()

        @Slot(list)
        def on_found(self, mails):
            logging.info("收到 %d 封新邮件", len(mails))
            shown = 0
            for m in mails:
                logging.info("  code=%s subject=%s", m["code"], (m["subject"] or "")[:40])
                if not m["code"] and not cfg.get("show_no_code_mail"):
                    continue
                if shown >= int(cfg.get("max_popups_per_check", 3)):
                    break
                popups.show_mail(m)
                shown += 1
                if m["code"]:
                    history.add(m)
            if shown and cfg.get("play_sound"):
                try:
                    import winsound
                    winsound.MessageBeep(winsound.MB_ICONASTERISK)
                except Exception:
                    pass

        @Slot(str, str)
        def on_problem(self, msg, kind):
            logging.warning("problem[%s] %s", kind, msg)
            act_status.setText("出错：" + msg[:24])
            if kind == "not_running":
                # 开机自启时 Outlook 可能还没起来，属于正常情况，安静重试就好
                return
            tray.showMessage("Outlook 拦住了读取" if kind == "guard" else "收信出问题",
                             msg, QSystemTrayIcon.Warning, 6000)

    ctrl = UiController()

    worker_holder = {"w": None}

    def _release_source():
        """断开与 Outlook 的连接，并把本程序拉起来的 Outlook 关掉。

        经典版 Outlook 被占用时，Office 的卸载程序会直接拒绝卸载。
        """
        w = worker_holder.get("w")
        if not w:
            return
        try:
            w.release()
        except Exception:
            pass

    # 无论从哪退出（托盘"退出"、系统注销、任务管理器结束），都尽量把 Outlook 放掉
    app.aboutToQuit.connect(_release_source)

    def start_worker():
        try:
            src = build_source(cfg)
        except SourceError as e:
            act_status.setText("没配置好：" + str(e)[:20])
            tray.showMessage("还差一步", str(e), QSystemTrayIcon.Warning, 8000)
            return
        w = MailWorker(src, cfg)
        worker_holder["w"] = w
        act_status.setText("收信引擎：%s" % src.name)
        w.found.connect(ctrl.on_found, Qt.QueuedConnection)
        w.problem.connect(ctrl.on_problem, Qt.QueuedConnection)
        w.start()

        # 没有经典版 Outlook -> 问一次要不要装
        def maybe_offer_outlook():
            from app import outlook_setup
            from app.outlook_dialog import check_and_offer
            if outlook_setup.is_classic_outlook_installed():
                return
            if check_and_offer(None):
                tray.showMessage("正在安装 Outlook",
                                 "微软安装程序已启动，装好后本程序会自动连上。",
                                 QSystemTrayIcon.Information, 8000)
        QTimer.singleShot(2500, maybe_offer_outlook)

    def toggle_pause():
        w = worker_holder["w"]
        if not w:
            return
        w.paused = not w.paused
        act_pause.setText("继续接收" if w.paused else "暂停接收")
        act_status.setText("已暂停" if w.paused else "收信引擎：运行中")

    def on_quit():
        w = worker_holder["w"]
        if w:
            w.stop()
            w.wait(2000)
            # 释放 COM 并关掉本程序拉起来的 Outlook：
            # 不关的话 OUTLOOK.EXE 一直挂着，用户卸载经典版 Outlook 会报「文件被占用」
            w.release()
        tray.hide()
        app.quit()

    def open_help():
        from app.help import HelpDialog
        HelpDialog().exec()

    class FixWorker(QThread):
        done = Signal(bool, str)

        def run(self):
            from app import permission
            ok, msg = permission.apply_elevated()
            self.done.emit(ok, msg)

    _fix_holder = {}

    def do_fix():
        if _fix_holder.get("busy"):
            return
        _fix_holder["busy"] = True
        w = FixWorker()
        _fix_holder["w"] = w

        def on_done(ok, msg):
            _fix_holder["busy"] = False
            if ok:
                tray.showMessage("已授权", "需要重启 Outlook 生效，重启后会重新连接。",
                                 QSystemTrayIcon.Information, 7000)
            else:
                tray.showMessage("授权没完成", msg, QSystemTrayIcon.Warning, 7000)

        w.done.connect(on_done)
        w.start()

    act_hist.triggered.connect(show_history)
    act_open.triggered.connect(lambda: os.startfile(APP_DIR))
    act_help.triggered.connect(open_help)
    act_fix.triggered.connect(do_fix)
    act_test.triggered.connect(lambda: popups.show_mail({
        "sender": "测试发件人", "subject": "这是一张测试卡片，点一下试试复制",
        "code": "864209", "time_text": "现在", "account": "", "received": None}))
    def toggle_autostart(checked):
        if not autostart.set_enabled(checked):
            act_auto.blockSignals(True)
            act_auto.setChecked(not checked)
            act_auto.blockSignals(False)
            tray.showMessage("设置没成功",
                             "写不进去开机启动项。可以把「启动.cmd」的快捷方式手动放进启动文件夹。",
                             QSystemTrayIcon.Warning, 6000)
            return
        cfg["autostart"] = checked
        try:
            save_json(CONFIG_PATH, cfg)
        except Exception:
            pass

    act_auto.toggled.connect(toggle_autostart)
    act_check.triggered.connect(lambda: worker_holder["w"] and worker_holder["w"].check_now())
    act_pause.triggered.connect(toggle_pause)
    act_quit.triggered.connect(on_quit)
    tray.activated.connect(lambda reason: show_history()
                           if reason == QSystemTrayIcon.DoubleClick else None)

    QTimer.singleShot(0, start_worker)

    # 首次运行：弹出欢迎页，在页面上征求「开机自启」的同意
    if not cfg.get("onboarded"):
        cfg["_autostart"] = autostart.is_enabled()
        welcome = WelcomeWindow(cfg)
        welcome.setWindowIcon(icon)
        scr = QGuiApplication.primaryScreen().availableGeometry()
        welcome.move(scr.center().x() - welcome.width() // 2,
                     scr.center().y() - welcome.height() // 2)
        welcome.show()
        welcome.raise_()
        welcome.activateWindow()
        app._welcome = welcome   # 保住引用，别被回收

    # 看门狗：万一读邮件时被 Outlook 的安全提示卡住（线程会一直等），
    # 主线程这里能察觉，主动提醒用户去点「允许」，而不是默默没反应。
    _nag = {"t": 0.0}

    def watchdog():
        w = worker_holder["w"]
        if not w or w.paused:
            return
        if time.time() - w.cycle_started_at > 12 and guard.outlook_prompt_showing():
            now = time.time()
            if now - _nag["t"] > 60:
                _nag["t"] = now
                tray.showMessage("Outlook 挡住了读取",
                                 "请切到 Outlook 点一下「允许」，或按说明改用 OAuth 授权。",
                                 QSystemTrayIcon.Warning, 8000)

    wd_timer = QTimer()
    wd_timer.timeout.connect(watchdog)
    wd_timer.start(3000)

    QTimer.singleShot(1500, lambda: tray.showMessage(
        "验证码助手已启动",
        "收到带验证码的邮件会弹卡片，点一下即可复制。",
        QSystemTrayIcon.Information, 3500))

    return app.exec()


def main():
    setup_log()

    # 提权子进程：写授权后立即退出（由 app/permission.py 通过 UAC 拉起）
    if "--apply-permission" in sys.argv:
        from app import permission
        sys.exit(0 if permission.write_keys() else 1)

    logging.info("启动，参数 %s", sys.argv)
    if "--check" in sys.argv:
        return run_check()
    try:
        return run_gui(sys.argv)
    except Exception:
        logging.exception("崩溃")
        raise


if __name__ == "__main__":
    sys.exit(main())

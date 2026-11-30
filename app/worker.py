# -*- coding: utf-8 -*-
"""后台轮询线程：定时收信 -> 识别验证码 -> 通过信号交给界面"""

import time
import traceback
from datetime import datetime, timedelta

from PySide6.QtCore import QThread, Signal

from .config import load_state, save_state
from .parser import extract_code
from .sources import SourceError


class MailWorker(QThread):
    found = Signal(list)      # 解析好的邮件列表
    problem = Signal(str, str)  # (说明, 类型)
    ok = Signal()             # 一轮正常完成

    def __init__(self, source, cfg: dict, parent=None):
        super().__init__(parent)
        self.source = source
        self.cfg = cfg
        self.state = load_state()
        self._stop = False
        self.paused = False
        self._wake = False
        self._seen = set(self.state.get("seen", []))
        self._last_error = ""
        self._errored = False
        self._last_save = 0.0
        # 最近一次开始收信的时间戳：主界面用它判断线程是不是卡住了
        self.cycle_started_at = time.time()

    # ---------- 对外 ----------
    def check_now(self):
        self._wake = True

    def stop(self):
        self._stop = True

    def release(self):
        """退出前释放收信引擎。

        Outlook 客户端模式下会顺带关掉「本程序自己拉起来的」那个 Outlook 进程，
        否则 OUTLOOK.EXE 一直挂着，用户再去卸载经典版 Outlook 时会被告知文件被占用。
        """
        try:
            rel = getattr(self.source, "release", None)
            if callable(rel):
                rel()
        except Exception:
            pass
        try:
            close = getattr(self.source, "close", None)
            if callable(close):
                close()
        except Exception:
            pass

    # ---------- 时间基线 ----------
    # 每轮都往回留 60 秒的重叠：Outlook 的「接收时间」可能比实际晚几秒才落库，
    # 窗口太小会把这种信永久跳过（靠 EntryID 去重，重叠不会重复弹）。
    OVERLAP_SEC = 60

    def _baseline(self) -> datetime:
        raw = self.state.get("last_time", "")
        if raw:
            try:
                t = datetime.fromisoformat(raw)
                # 停机太久（超过 6 小时）就别补弹历史邮件了
                if datetime.now() - t > timedelta(hours=6):
                    return datetime.now() - timedelta(minutes=2)
                return t - timedelta(seconds=self.OVERLAP_SEC)
            except Exception:
                pass
        # 第一次运行：只关心从现在开始的新邮件
        return datetime.now() - timedelta(seconds=20)

    # ---------- 主循环 ----------
    def run(self):
        since = self._baseline()
        interval = max(1, int(self.cfg.get("poll_interval_sec", 3)))
        while not self._stop:
            if not self.paused:
                self.cycle_started_at = time.time()
                try:
                    raw = self.source.fetch(since, self._seen, limit=40)
                    self._handle(raw, since)
                    since = datetime.now() - timedelta(seconds=self.OVERLAP_SEC)
                    self._mark_progress()
                    if self._errored:
                        self._errored = False
                        self._last_error = ""
                    self.ok.emit()
                except SourceError as e:
                    self._report(str(e), e.kind)
                except Exception as e:
                    self._report("读取邮件出错：%s" % e, "error")
            # 分段睡眠，方便及时响应停止/立即检查
            slept = 0.0
            while slept < interval and not self._stop:
                if self._wake:
                    self._wake = False
                    break
                time.sleep(0.25)
                slept += 0.25
            self._wake = False

    def _mark_progress(self):
        """每轮检查成功都记一次「看到哪儿了」。

        以前只在发现新邮件时才记，导致程序停着期间来的邮件，
        重启后被当成「当前时刻之前」直接跳过。每 8 秒落一次盘，避免频繁写文件。
        """
        now = time.time()
        if now - self._last_save < 8:
            return
        self._last_save = now
        self.state["last_time"] = datetime.now().isoformat(timespec="seconds")
        self.state["seen"] = list(self._seen)[-400:]
        save_state(self.state)

    def _handle(self, raw: list, since: datetime):
        mails = []
        for item in raw:
            rid = item.get("id", "")
            if rid in self._seen:
                continue
            self._seen.add(rid)
            res = extract_code(item.get("subject", ""), item.get("body", ""))
            dt = item.get("received") or datetime.now()
            mails.append({
                "id": rid,
                "subject": item.get("subject", ""),
                "sender": item.get("sender", ""),
                "account": item.get("account", ""),
                "received": dt,
                "time_text": dt.strftime("%H:%M"),
                "code": res["code"],
                "confidence": res["confidence"],
                "how": res["how"],
                "snippet": (item.get("body") or "").strip()[:300],
            })
        if mails:
            # 新的在前
            mails.sort(key=lambda m: m["received"], reverse=True)
            self.found.emit(mails)
            self.state["last_time"] = datetime.now().isoformat(timespec="seconds")
            save_state(self.state)
        self.state["seen"] = list(self._seen)[-400:]
        save_state(self.state)

    def _report(self, msg: str, kind: str):
        self._errored = True
        if msg != self._last_error:
            self._last_error = msg
            self.problem.emit(msg, kind)

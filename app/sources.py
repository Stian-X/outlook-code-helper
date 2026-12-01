# -*- coding: utf-8 -*-
"""两个「收信引擎」。

- OutlookComSource：读本机 Outlook 客户端（要求 Outlook 在运行）
  注意：微软的「程序化访问」保护会拦读正文，被拦时抛 SourceError(kind="guard")
- ImapOAuthSource：直连 outlook.office365.com 收信，用 OAuth 授权
  好处：不依赖 Outlook 客户端，不会被安全弹窗拦

对外都提供 fetch(since, seen_ids) -> list[dict]
"""

import email
import imaplib
import json
import os
import re
import socket
from datetime import datetime, timedelta
from email.header import decode_header, make_header

from .config import APP_DIR
from .oauth import refresh_access_token
from .parser import html_to_text
from . import guard

TOKEN_PATH = os.path.join(APP_DIR, "tokens.json")

# 记录「本程序拉起来的那个 Outlook」的 pid。
# 卸载本程序时靠它把那个后台 Outlook 精确关掉，
# 否则 OUTLOOK.EXE 会一直挂着，Office 会提示文件被占用。
OWN_OUTLOOK_PID_PATH = os.path.join(APP_DIR, "outlook_owned.pid")


def _write_owned_pid(pid: int):
    try:
        with open(OWN_OUTLOOK_PID_PATH, "w", encoding="utf-8") as f:
            f.write(str(int(pid)))
    except Exception:
        pass


def _clear_owned_pid():
    try:
        if os.path.isfile(OWN_OUTLOOK_PID_PATH):
            os.remove(OWN_OUTLOOK_PID_PATH)
    except Exception:
        pass


class SourceError(Exception):
    def __init__(self, msg: str, kind: str = "error"):
        super().__init__(msg)
        self.kind = kind   # guard / not_running / auth / network / error


# ---------------------------------------------------------------- Outlook 客户端

class OutlookComSource:
    name = "Outlook 客户端"

    def __init__(self):
        self._app = None
        self._inbox = None
        self._account = ""
        # 本程序自己拉起来的 Outlook 进程（用户本来就开着的就不动）
        self._own_pid = 0

    # ---- Outlook 进程探测 ----

    @staticmethod
    def _outlook_pids() -> set:
        """当前所有 OUTLOOK.EXE 的 pid"""
        try:
            import win32com.client
            wmi = win32com.client.GetObject("winmgmts:")
            out = set()
            for p in wmi.ExecQuery(
                    "select ProcessId from Win32_Process where name='OUTLOOK.EXE'"):
                try:
                    out.add(int(p.ProcessId))
                except Exception:
                    pass
            return out
        except Exception:
            return set()

    def connect(self):
        import pythoncom
        import win32com.client
        pythoncom.CoInitialize()
        before = self._outlook_pids()
        try:
            self._app = win32com.client.Dispatch("Outlook.Application")
            ns = self._app.GetNamespace("MAPI")
            self._inbox = ns.GetDefaultFolder(6)  # 6 = 收件箱
        except Exception as e:
            raise SourceError("连不上 Outlook：%s" % e, kind="not_running")
        # 连接之后多出来的 Outlook 进程 = 本程序拉起来的
        after = self._outlook_pids()
        new = after - before
        self._own_pid = new.pop() if len(new) == 1 else 0
        if self._own_pid:
            _write_owned_pid(self._own_pid)
        # 账户名：用「收件箱所在的存储」的显示名，多账户时才不会张冠李戴。
        # 旧写法 Accounts.Item(1) 永远取第一个账户，跟实际收信的那个可能不是同一个。
        try:
            self._account = self._inbox.Store.DisplayName
        except Exception:
            try:
                self._account = ns.Accounts.Item(1).DisplayName
            except Exception:
                self._account = ""

    def release(self):
        """断开 COM，必要时关掉本程序自己拉起的 Outlook。

        不做这一步的话，OUTLOOK.EXE 会一直挂着，本程序也退不干净；
        用户去卸载经典版 Outlook 时，Office 会报「文件正在使用，无法卸载」。
        """
        self._inbox = None
        self._app = None
        pid, self._own_pid = self._own_pid, 0
        try:
            import gc
            gc.collect()
        except Exception:
            pass
        if pid:
            self._kill_own_outlook(pid)
        _clear_owned_pid()

    def close_outlook(self) -> bool:
        """只关掉本程序拉起来的那个 Outlook，不动用户自己开着的窗口。

        供托盘菜单「关闭 Outlook」用：用户要去卸载经典版 Outlook 时，
        先把这个点掉，Office 就不会报文件被占用。
        """
        pid = self._own_pid
        if not pid:
            # 还没记住自己的 pid，现场判断：当前只有一个 OUTLOOK.EXE 才动它
            pids = self._outlook_pids()
            if len(pids) != 1:
                return False
            pid = pids.pop()
        self._own_pid = 0
        self._inbox = None
        self._app = None
        self._kill_own_outlook(pid)
        return True

    def outlook_running(self) -> bool:
        return bool(self._outlook_pids())

    @staticmethod
    def _kill_own_outlook(pid: int):
        """关掉指定 pid 的 Outlook（只关本程序拉起来的那个）"""
        try:
            import win32gui
            import win32con
            import win32process

            def cb(h, _):
                if not win32gui.IsWindowVisible(h):
                    return True
                _, wpid = win32process.GetWindowThreadProcessId(h)
                if wpid != pid:
                    return True
                win32gui.PostMessage(h, win32con.WM_CLOSE, 0, 0)
                return True

            win32gui.EnumWindows(cb, None)
        except Exception:
            pass
        # 窗口没关掉就直接结束进程（只针对自己拉起来的那个 pid）
        try:
            import win32api
            import win32con
            h = win32api.OpenProcess(win32con.PROCESS_TERMINATE, False, pid)
            if h:
                win32api.TerminateProcess(h, 0)
                win32api.CloseHandle(h)
        except Exception:
            pass

    def fetch(self, since: datetime, seen_ids: set, limit: int = 40) -> list:
        if guard.outlook_prompt_showing():
            raise SourceError(
                "Outlook 正在显示安全提示，挡住了读取。请先到 Outlook 窗口点「允许」。",
                kind="guard")
        if self._inbox is None:
            self.connect()
        try:
            items = self._inbox.Items
            items.Sort("[ReceivedTime]", True)
            total = items.Count
        except Exception as e:
            self._inbox = None
            raise SourceError("读取收件箱失败：%s" % e)

        out = []
        errors = []
        n = min(total, limit)
        for i in range(1, n + 1):
            try:
                it = items.Item(i)
                rt = it.ReceivedTime
                dt = datetime(rt.year, rt.month, rt.day, rt.hour, rt.minute, rt.second)
                if dt < since:
                    break
                eid = it.EntryID
                if eid in seen_ids:
                    continue
                body = ""
                try:
                    body = it.Body or ""
                except Exception as e:
                    errors.append("Body: %s" % e)
                    body = ""
                if not body.strip():
                    try:
                        body = html_to_text(it.HTMLBody or "")
                    except Exception as e:
                        errors.append("HTMLBody: %s" % e)
                        body = ""
                # 发件人：卡片上「来源」那一栏就靠它。
                # 读不到就留空，不能因为这一项失败丢掉整封邮件。
                sender = ""
                try:
                    sender = it.SenderName or ""
                except Exception:
                    try:
                        sender = it.SenderEmailAddress or ""
                    except Exception:
                        sender = ""
                out.append({
                    "id": eid,
                    "subject": it.Subject or "",
                    "sender": sender,
                    "received": dt,
                    "body": body,
                    "account": self._account,
                })
            except Exception as e:
                errors.append("Item(%d): %s" % (i, e))
                continue

        # 一条都没读出来但确实报错了 -> 抛出来，别静默失败
        if not out and errors:
            self._inbox = None
            raise SourceError("读邮件出错：%s" % errors[0][:120])
        return out


# ---------------------------------------------------------------- IMAP + OAuth

def load_tokens() -> dict:
    try:
        with open(TOKEN_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_tokens(t: dict):
    with open(TOKEN_PATH, "w", encoding="utf-8") as f:
        json.dump(t, f, ensure_ascii=False, indent=2)


def _decode_header(s: str) -> str:
    try:
        return str(make_header(decode_header(s or "")))
    except Exception:
        return s or ""


def _body_text(msg) -> str:
    """从 MIME 邮件里抽纯文本"""
    if msg.is_multipart():
        plain, html = "", ""
        for part in msg.walk():
            ctype = part.get_content_type()
            if part.get("Content-Disposition", "").startswith("attachment"):
                continue
            if ctype == "text/plain" and not plain:
                plain = _part_text(part)
            elif ctype == "text/html" and not html:
                html = _part_text(part)
        return plain or html_to_text(html)
    ctype = msg.get_content_type()
    text = _part_text(msg)
    return text if ctype == "text/plain" else html_to_text(text)


def _part_text(part) -> str:
    try:
        raw = part.get_payload(decode=True) or b""
        charset = part.get_content_charset() or "utf-8"
        return raw.decode(charset, errors="replace")
    except Exception:
        return ""


class ImapOAuthSource:
    name = "Outlook 服务器（IMAP）"
    HOST = "outlook.office365.com"

    def __init__(self, client_id: str, account: str, tokens: dict):
        self.client_id = client_id
        self.account = account
        self.tokens = tokens
        self._conn = None

    # ---- token ----
    def _access_token(self) -> str:
        exp = self.tokens.get("expires_at", 0)
        if self.tokens.get("access_token") and exp - 60 > datetime.now().timestamp():
            return self.tokens["access_token"]
        rt = self.tokens.get("refresh_token")
        if not rt:
            raise SourceError("授权已失效，请重新运行「配置授权.cmd」", kind="auth")
        res = refresh_access_token(self.client_id, rt)
        if "access_token" not in res:
            raise SourceError("刷新授权失败：%s" % res.get("error_description", res), kind="auth")
        self.tokens.update(res)
        self.tokens["expires_at"] = datetime.now().timestamp() + int(res.get("expires_in", 3600))
        if res.get("refresh_token"):
            self.tokens["refresh_token"] = res["refresh_token"]
        save_tokens(self.tokens)
        return self.tokens["access_token"]

    # ---- 连接 ----
    def connect(self):
        token = self._access_token()
        try:
            conn = imaplib.IMAP4_SSL(self.HOST, 993, timeout=30)
        except (socket.error, OSError) as e:
            raise SourceError("连不上邮件服务器：%s" % e, kind="network")
        try:
            auth = "user=%s\x01auth=Bearer %s\x01\x01" % (self.account, token)
            conn.authenticate("XOAUTH2", lambda _c: auth.encode())
        except imaplib.IMAP4.error as e:
            raise SourceError("登录被拒：%s" % e, kind="auth")
        conn.select("INBOX", readonly=True)
        self._conn = conn

    def fetch(self, since: datetime, seen_ids: set, limit: int = 40) -> list:
        if self._conn is None:
            self.connect()
        try:
            return self._fetch_inner(since, seen_ids, limit)
        except (imaplib.IMAP4.error, socket.error, OSError):
            # 连接可能过期，重连一次
            self._conn = None
            self.connect()
            return self._fetch_inner(since, seen_ids, limit)

    def _fetch_inner(self, since: datetime, seen_ids: set, limit: int = 40) -> list:
        # 用 UID 搜索最近几天的邮件，再按时间过滤
        since_str = (since - timedelta(days=1)).strftime("%d-%b-%Y")
        typ, data = self._conn.uid("search", None, "SINCE", since_str)
        if typ != "OK":
            return []
        uids = [u for u in (data[0] or b"").split() if u]
        out = []
        for uid in reversed(uids[-limit:]):
            key = "imap-%s" % uid.decode()
            if key in seen_ids:
                continue
            typ, msg_data = self._conn.uid("fetch", uid, "(RFC822)")
            if typ != "OK" or not msg_data or not msg_data[0]:
                continue
            raw = msg_data[0][1]
            msg = email.message_from_bytes(raw)
            date_hdr = msg.get("Date")
            try:
                dt = email.utils.parsedate_to_datetime(date_hdr)
                if dt.tzinfo:
                    dt = dt.astimezone().replace(tzinfo=None)
            except Exception:
                dt = datetime.now()
            if dt < since:
                continue
            out.append({
                "id": key,
                "subject": _decode_header(msg.get("Subject", "")),
                "sender": _decode_header(msg.get("From", "")),
                "received": dt,
                "body": _body_text(msg),
                "account": self.account,
            })
        return out

    def close(self):
        try:
            if self._conn:
                self._conn.logout()
        except Exception:
            pass
        self._conn = None

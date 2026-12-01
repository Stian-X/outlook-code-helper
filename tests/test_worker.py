# -*- coding: utf-8 -*-
"""后台轮询线程的单元测试。

重点测两条产品承诺：
  1. 同一封邮件不会弹两次（EntryID 去重）
  2. 重启后不补弹很久以前的旧邮件（时间基线 + 6 小时熔断）
跑法：python -m pytest -q
"""

import os
import sys
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402

from app import config  # noqa: E402
from app.worker import MailWorker  # noqa: E402


class FakeSource:
    """假收信引擎：fetch 返回预先准备好的邮件，不碰网络也不碰 Outlook。"""
    name = "假引擎"

    def __init__(self, mails=None):
        self.mails = mails or []
        self.calls = []

    def fetch(self, since, seen_ids, limit=40):
        self.calls.append(since)
        return list(self.mails)


@pytest.fixture
def worker(tmp_path, monkeypatch):
    """造一个不落盘、不启线程的 worker。"""
    monkeypatch.setattr(config, "STATE_PATH", str(tmp_path / "state.json"))
    w = MailWorker(FakeSource(), dict(config.DEFAULTS))
    w.state = {"last_time": "", "seen": [], "account": ""}
    w._seen = set()
    return w


def mail(eid, code="123456", received=None, subject="验证码"):
    return {
        "id": eid,
        "subject": subject,
        "sender": "noreply@example.com",
        "received": received or datetime.now(),
        "body": "你的验证码是 %s" % code,
        "account": "test@example.com",
    }


class TestDedup:
    """同一封邮件不能弹两次"""

    def test_same_id_only_once(self, worker):
        got = []
        worker.found.connect(got.extend)

        worker._handle([mail("id-1")], datetime.now() - timedelta(minutes=5))
        worker._handle([mail("id-1")], datetime.now() - timedelta(minutes=5))

        assert len(got) == 1, "同一个 EntryID 第二次不该再弹"

    def test_different_ids_both_shown(self, worker):
        got = []
        worker.found.connect(got.extend)

        # 注意别用 111111/222222 这种，识别规则会当"重复数字"拒掉
        worker._handle([mail("id-1", "135790"), mail("id-2", "246801")],
                       datetime.now() - timedelta(minutes=5))

        assert len(got) == 2
        assert {m["code"] for m in got} == {"135790", "246801"}

    def test_seen_survives_restart(self, worker, tmp_path, monkeypatch):
        """关键：重启后读回 seen，旧邮件不能再弹。"""
        worker._handle([mail("id-old")], datetime.now() - timedelta(minutes=5))
        assert "id-old" in worker._seen

        # 模拟重启：新建一个 worker，从 state.json 读回 seen
        w2 = MailWorker(FakeSource(), dict(config.DEFAULTS))
        assert "id-old" in w2._seen, "重启后应该还记得看过的邮件"

        got = []
        w2.found.connect(got.extend)
        w2._handle([mail("id-old")], datetime.now() - timedelta(minutes=5))
        assert got == [], "重启后不该补弹已经看过的邮件"


class TestBaseline:
    """时间基线：决定从哪一刻开始找邮件"""

    def test_first_run_looks_back_only_20s(self, worker):
        """第一次运行只看最近 20 秒，避免一开机弹几十张。"""
        b = worker._baseline()
        delta = (datetime.now() - b).total_seconds()
        assert 0 <= delta < 30

    def test_uses_last_time_with_overlap(self, worker):
        last = datetime.now() - timedelta(minutes=10)
        worker.state["last_time"] = last.isoformat(timespec="seconds")

        b = worker._baseline()
        # 基线 = 上次时间 - 60 秒重叠窗口
        expected = last - timedelta(seconds=MailWorker.OVERLAP_SEC)
        assert abs((b - expected).total_seconds()) < 2

    def test_long_downtime_does_not_backfill(self, worker):
        """停机超过 6 小时就别补弹历史邮件了，只看最近 2 分钟。"""
        worker.state["last_time"] = (datetime.now() - timedelta(days=3)).isoformat()

        b = worker._baseline()
        delta = (datetime.now() - b).total_seconds()
        assert 60 < delta < 180, "停机太久应该只回看约 2 分钟"

    def test_corrupt_last_time_falls_back(self, worker):
        worker.state["last_time"] = "这不是时间"
        b = worker._baseline()
        assert b <= datetime.now()


class TestHandle:
    def test_extracts_code_and_builds_fields(self, worker):
        got = []
        worker.found.connect(got.extend)

        worker._handle([mail("id-x", "998877")], datetime.now() - timedelta(minutes=1))

        assert len(got) == 1
        m = got[0]
        assert m["code"] == "998877"
        assert m["id"] == "id-x"
        assert "time_text" in m
        assert m["sender"] == "noreply@example.com"

    def test_sorted_newest_first(self, worker):
        got = []
        worker.found.connect(got.extend)
        now = datetime.now()

        worker._handle([
            mail("old", "135791", now - timedelta(minutes=30)),
            mail("new", "246802", now - timedelta(minutes=1)),
        ], now - timedelta(hours=1))

        assert [m["id"] for m in got] == ["new", "old"]

    def test_mail_without_code_still_reported(self, worker):
        """识别不出验证码的邮件也要交给界面（由界面决定弹不弹）。"""
        got = []
        worker.found.connect(got.extend)

        worker._handle([{
            "id": "no-code", "subject": "订单已发货", "sender": "",
            "received": datetime.now(), "body": "订单号 1234567890123",
            "account": "",
        }], datetime.now() - timedelta(minutes=5))

        assert len(got) == 1
        assert got[0]["code"] is None


class TestProgress:
    def test_last_time_saved_on_empty_round(self, worker, monkeypatch):
        """没新邮件时也要记得「看到哪儿了」，否则停机期间来的信会被跳过。"""
        saved = {}
        # worker.py 是 from .config import save_state，得 patch worker 里的那个名字
        import app.worker as worker_mod
        monkeypatch.setattr(worker_mod, "save_state", lambda s: saved.update(s))

        worker._last_save = 0
        worker._mark_progress()

        assert saved.get("last_time"), "空轮次也要落一次进度"

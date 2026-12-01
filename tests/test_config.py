# -*- coding: utf-8 -*-
"""配置读写的单元测试。

重点测「重启后不重复弹旧邮件」这条核心承诺依赖的 state.json 逻辑。
跑法：python -m pytest -q
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import config  # noqa: E402


class TestSaveJson:
    def test_roundtrip(self, tmp_path):
        p = str(tmp_path / "x.json")
        config.save_json(p, {"a": 1, "中文": "值"})
        with open(p, encoding="utf-8") as f:
            assert json.load(f) == {"a": 1, "中文": "值"}

    def test_creates_no_leftover_tmp(self, tmp_path):
        p = str(tmp_path / "y.json")
        config.save_json(p, {"a": 1})
        assert not os.path.exists(p + ".tmp"), "临时文件应该已经被 os.replace 掉"

    def test_overwrites_atomically(self, tmp_path):
        p = str(tmp_path / "z.json")
        config.save_json(p, {"v": 1})
        config.save_json(p, {"v": 2})
        with open(p, encoding="utf-8") as f:
            assert json.load(f)["v"] == 2


class TestLoadConfig:
    def test_missing_file_uses_defaults(self, tmp_path, monkeypatch):
        monkeypatch.setattr(config, "CONFIG_PATH", str(tmp_path / "nope.json"))
        monkeypatch.setattr(config, "DEFAULT_CONFIG_SRC", str(tmp_path / "none.json"))
        cfg = config.load_config()
        assert cfg["poll_interval_sec"] == config.DEFAULTS["poll_interval_sec"]
        assert cfg["onboarded"] is False

    def test_existing_values_win(self, tmp_path, monkeypatch):
        p = tmp_path / "c.json"
        p.write_text(json.dumps({"poll_interval_sec": 99, "onboarded": True}),
                     encoding="utf-8")
        monkeypatch.setattr(config, "CONFIG_PATH", str(p))
        cfg = config.load_config()
        assert cfg["poll_interval_sec"] == 99
        assert cfg["onboarded"] is True
        # 没写的键仍然有默认值
        assert "auto_dismiss_sec" in cfg

    def test_corrupt_file_falls_back(self, tmp_path, monkeypatch):
        p = tmp_path / "bad.json"
        p.write_text("{ 这不是 json", encoding="utf-8")
        monkeypatch.setattr(config, "CONFIG_PATH", str(p))
        cfg = config.load_config()
        assert cfg["poll_interval_sec"] == config.DEFAULTS["poll_interval_sec"]

    def test_copies_example_on_first_run(self, tmp_path, monkeypatch):
        """仓库里只有 config.example.json，首次运行要自动复制一份出来。"""
        example = tmp_path / "config.example.json"
        example.write_text(json.dumps({"poll_interval_sec": 7}), encoding="utf-8")
        target = tmp_path / "config.json"
        monkeypatch.setattr(config, "CONFIG_PATH", str(target))
        monkeypatch.setattr(config, "DEFAULT_CONFIG_SRC", str(example))

        assert not target.exists()
        config.load_config()
        assert target.exists(), "首次运行应该把 example 复制成 config.json"
        assert json.loads(target.read_text(encoding="utf-8"))["poll_interval_sec"] == 7


class TestState:
    def test_missing_state_returns_empty(self, tmp_path, monkeypatch):
        monkeypatch.setattr(config, "STATE_PATH", str(tmp_path / "s.json"))
        st = config.load_state()
        assert st["last_time"] == ""
        assert st["seen"] == []

    def test_save_and_load(self, tmp_path, monkeypatch):
        monkeypatch.setattr(config, "STATE_PATH", str(tmp_path / "s.json"))
        config.save_state({"last_time": "2026-12-01T10:00:00",
                           "seen": ["id1", "id2"]})
        st = config.load_state()
        assert st["last_time"] == "2026-12-01T10:00:00"
        assert st["seen"] == ["id1", "id2"]

    def test_seen_is_capped_at_400(self, tmp_path, monkeypatch):
        """seen 列表无限长会越写越慢，超过 400 条要裁掉老的。"""
        monkeypatch.setattr(config, "STATE_PATH", str(tmp_path / "s.json"))
        big = ["id%d" % i for i in range(600)]
        config.save_state({"last_time": "x", "seen": big})
        st = config.load_state()
        assert len(st["seen"]) == 400
        # 保留的是最后 400 条
        assert st["seen"][0] == "id200"
        assert st["seen"][-1] == "id599"


class TestHistory:
    def test_missing_history(self, tmp_path, monkeypatch):
        monkeypatch.setattr(config, "HISTORY_PATH", str(tmp_path / "h.json"))
        assert config.load_history() == []

    def test_history_limit(self, tmp_path, monkeypatch):
        monkeypatch.setattr(config, "HISTORY_PATH", str(tmp_path / "h.json"))
        items = [{"code": str(i)} for i in range(10)]
        config.save_history(items, limit=5)
        got = config.load_history()
        assert len(got) == 5
        assert got[-1]["code"] == "9"

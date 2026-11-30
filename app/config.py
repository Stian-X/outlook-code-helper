# -*- coding: utf-8 -*-
"""配置与状态读写。

config.example.json —— 仓库里那份默认配置样例（只读，用户改它没用）
config.json          —— 用户实际在用的配置（运行时生成，不进仓库）
state.json           —— 程序自己记的「上次看到哪封」，避免重启后把旧邮件重新弹一遍
"""

import json
import os
import shutil
import sys
from datetime import datetime

# 打包成 exe 后，程序目录在 Program Files 下是只读的，
# 所以用户数据统一放到 %APPDATA%\OutlookCodeHelper。
FROZEN = getattr(sys, "frozen", False)

if FROZEN:
    APP_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")),
                           "OutlookCodeHelper")
    RES_DIR = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
else:
    APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    RES_DIR = APP_DIR

os.makedirs(APP_DIR, exist_ok=True)

CONFIG_PATH = os.path.join(APP_DIR, "config.json")
STATE_PATH = os.path.join(APP_DIR, "state.json")
HISTORY_PATH = os.path.join(APP_DIR, "history.json")
LOG_DIR = os.path.join(APP_DIR, "logs")

# 仓库里那份默认配置样例：首次运行时复制一份到用户目录
DEFAULT_CONFIG_SRC = os.path.join(RES_DIR, "config.example.json")

DEFAULTS = {
    "poll_interval_sec": 3,      # 每隔几秒查一次收件箱
    "auto_dismiss_sec": 15,      # 弹窗多久自动消失
    "max_popups_per_check": 3,   # 一次最多弹几张（防止重启后刷屏）
    "play_sound": False,         # 是否提示音
    "history_limit": 300,        # 历史记录最多存多少条
    "show_no_code_mail": False,  # 没识别出验证码的邮件要不要也弹
    "onboarded": False,          # 是否已经走过首次设置页
    "autostart": False,          # 用户是否同意开机自启
    "source": "auto",            # auto / imap
}


def _ensure_dir():
    os.makedirs(LOG_DIR, exist_ok=True)


def _copy_default_config():
    """把仓库里的 config.example.json 复制一份成用户自己的 config.json。

    这样仓库里不用放任何会被用户改动的状态文件，
    用户第一次运行后改的是 %APPDATA% 里那一份。
    """
    if os.path.isfile(CONFIG_PATH):
        return
    try:
        if os.path.isfile(DEFAULT_CONFIG_SRC):
            shutil.copy2(DEFAULT_CONFIG_SRC, CONFIG_PATH)
    except Exception:
        pass


def load_config() -> dict:
    cfg = dict(DEFAULTS)
    # 第一次运行：把仓库里的 config.example.json 复制一份成用户自己的
    _copy_default_config()
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            cfg.update(json.load(f))
    except FileNotFoundError:
        save_json(CONFIG_PATH, cfg)
    except Exception:
        pass
    return cfg


def save_json(path: str, data):
    """写 JSON 先写临时文件再替换，避免写一半断电把文件写坏。"""
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def load_state() -> dict:
    try:
        with open(STATE_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
            data.setdefault("last_time", "")
            data.setdefault("seen", [])
            data.setdefault("account", "")
            return data
    except Exception:
        return {"last_time": "", "seen": [], "account": ""}


def save_state(state: dict):
    state["seen"] = state.get("seen", [])[-400:]
    try:
        save_json(STATE_PATH, state)
    except Exception:
        pass


def load_history() -> list:
    try:
        with open(HISTORY_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def save_history(items: list, limit: int):
    try:
        save_json(HISTORY_PATH, items[-limit:])
    except Exception:
        pass


def now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

# -*- coding: utf-8 -*-
"""微软 OAuth 设备码登录（不需要密码，也不需要客户端密钥）。

流程：
1. start_device_flow() 拿到一个 9 位代码和网址；
2. 用户在浏览器打开网址输入代码、同意授权；
3. 程序轮询 poll_for_token()，拿到 access_token + refresh_token；
4. 之后用 refresh_token 静默续期（refresh_access_token）。

只依赖标准库 urllib，不引第三方包。
"""

import json
import time
import urllib.parse
import urllib.request

DEVICECODE_URL = "https://login.microsoftonline.com/consumers/oauth2/v2.0/devicecode"
TOKEN_URL = "https://login.microsoftonline.com/consumers/oauth2/v2.0/token"

# 收邮件只需要 IMAP 权限；offline_access 用来拿 refresh_token
SCOPES = "https://outlook.office.com/IMAP.AccessAsUser.All offline_access openid profile email"


def _post(url: str, data: dict) -> dict:
    body = urllib.parse.urlencode(data).encode()
    req = urllib.request.Request(url, data=body, headers={
        "Content-Type": "application/x-www-form-urlencoded",
    })
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        # 400 也会带 JSON 错误体（authorization_pending 等）
        try:
            return json.loads(e.read().decode("utf-8"))
        except Exception:
            raise


def start_device_flow(client_id: str) -> dict:
    return _post(DEVICECODE_URL, {"client_id": client_id, "scope": SCOPES})


def poll_for_token(client_id: str, device_code: str, interval: int = 5, timeout: int = 300) -> dict:
    """轮询直到用户同意；返回 token 字典"""
    deadline = time.time() + timeout
    while time.time() < deadline:
        res = _post(TOKEN_URL, {
            "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
            "client_id": client_id,
            "device_code": device_code,
        })
        if "access_token" in res:
            return res
        err = res.get("error", "")
        if err == "authorization_pending":
            time.sleep(interval)
            continue
        if err == "slow_down":
            interval += 5
            time.sleep(interval)
            continue
        raise RuntimeError("授权失败：%s %s" % (err, res.get("error_description", "")))
    raise TimeoutError("授权超时，请重新运行一次")


def refresh_access_token(client_id: str, refresh_token: str) -> dict:
    return _post(TOKEN_URL, {
        "grant_type": "refresh_token",
        "client_id": client_id,
        "refresh_token": refresh_token,
        "scope": SCOPES,
    })

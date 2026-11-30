# -*- coding: utf-8 -*-
"""一次性授权脚本：走微软设备码流程，拿到可长期使用的 refresh_token。

运行后：
1. 屏幕上会给一个 9 位代码和一个网址；
2. 浏览器打开网址、输入代码、用你的 outlook 账号登录并同意；
3. 脚本自动拿到授权并存进 tokens.json，之后主程序就能收信了。
"""

import os
import sys

# 控制台默认编码在很多机器上不是 UTF-8（CI 是 cp1252，中文系统是 GBK），
# print 中文会抛 UnicodeEncodeError 把脚本整个打断。统一改成 UTF-8 + 容错。
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

from app.oauth import start_device_flow, poll_for_token
from app.sources import load_tokens, save_tokens


def ask(prompt, default=""):
    tip = " [%s]" % default if default else ""
    v = input("%s%s： " % (prompt, tip)).strip()
    return v or default


def main():
    print("=" * 58)
    print(" Outlook 验证码助手 —— 微软授权")
    print("=" * 58)
    tokens = load_tokens()

    client_id = ask("应用(客户端) ID", tokens.get("client_id", ""))
    if not client_id:
        print("\n缺少客户端 ID。请先按「说明.md」里第 2 节在 Azure 门户注册一个应用。")
        return 1
    account = ask("邮箱地址", tokens.get("account", ""))

    print("\n正在向微软申请设备码…")
    try:
        flow = start_device_flow(client_id)
    except Exception as e:
        print("申请失败：%s" % e)
        return 1

    print()
    print("─" * 58)
    print(" 请打开网址：%s" % flow.get("verification_uri", "https://microsoft.com/devicelogin"))
    print(" 输入代码：  %s" % flow.get("user_code", ""))
    print("─" * 58)
    print("（浏览器里登录后同意，程序会自动继续，请勿关闭本窗口）\n")

    try:
        token = poll_for_token(client_id, flow["device_code"],
                               int(flow.get("interval", 5)),
                               int(flow.get("expires_in", 900)))
    except Exception as e:
        print("授权没完成：%s" % e)
        return 1

    tokens.update({
        "client_id": client_id,
        "account": account,
        "refresh_token": token.get("refresh_token", ""),
        "access_token": token.get("access_token", ""),
        "expires_at": 0,
    })
    save_tokens(tokens)
    print("\n授权成功，已保存到 tokens.json。")
    print("现在可以双击「启动.cmd」开始收验证码了。")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\n已取消")
        sys.exit(1)

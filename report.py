#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
katabump 详细续期报告
读取 app.py 的运行日志 /tmp/renew.log，解析关键信息后推送到 Telegram。
放在 workflow 层，不会被「同步上游脚本」覆盖 app.py 的逻辑影响。
"""

import os
import re
import time
import requests

LOG = "/tmp/renew.log"
ELAPSED_FILE = "/tmp/elapsed"

TOKEN = os.environ.get("TG_BOT_TOKEN") or ""
CHAT = os.environ.get("TG_CHAT_ID") or ""
RUN_URL = os.environ.get("RUN_URL") or ""
ACCOUNT = os.environ.get("KATABUMP_EMAIL") or ""
TRIGGER = os.environ.get("TRIGGER_TYPE") or "schedule"


def mask_email(email: str) -> str:
    if not email:
        return "未配置"
    if "@" not in email:
        return email[:2] + "****"
    name, domain = email.split("@", 1)
    return f"{name[:2]}****{name[-2:]}@{domain}" if len(name) > 4 else f"{name}@{domain}"


def read_text(path: str) -> str:
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()
    except Exception:
        return ""


def grab(pattern: str, text: str, default: str = "") -> str:
    m = re.search(pattern, text)
    return m.group(1).strip() if m else default


def main() -> None:
    log = read_text(LOG)
    elapsed = read_text(ELAPSED_FILE).strip()

    ip = grab(r"当前出口IP:\s*([0-9a-fA-F\.:]+)", log)
    server_url = grab(r"📄 当前页面:\s*(\S+)", log)
    alert = grab(r"📩 页面提示:\s*(.+)", log)
    title = grab(r"Title:\s*([^\)]+)\)", log)

    # 代理那一步的日志不在 /tmp/renew.log 里，用 app.py 自己打印的挂载行判断
    vpn_ok = "使用 VPNGate" in log
    proxy_ok = ("挂载代理" in log) or vpn_ok
    login_ok = "登录成功" in log
    turnstile = "Turnstile 通过" in log

    low = log.lower()
    if "has been renewed" in low or ("renewed" in low and "can't" not in low):
        icon, status = "✅", "续期成功"
    elif "can't renew" in low or "unable to renew" in low:
        icon, status = "⏳", "未到续期时间"
    elif "未找到 'see' 链接" in low:
        icon, status = "❌", "找不到服务器（可能已被删除）"
    elif not login_ok:
        icon, status = "❌", "登录失败"
    else:
        icon, status = "ℹ️", "操作已执行（未检测到明确提示）"

    next_renew = ""
    m = re.search(r"as of (\d{1,2} \w+)(?:\s*\(in (\d+)\s*day)", alert, re.I)
    if m:
        next_renew = f"{m.group(1)}（{m.group(2)} 天后）"

    sid = ""
    m = re.search(r"id=([\w\-]+)", server_url)
    if m:
        sid = m.group(1)

    now = time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(time.time() + 8 * 3600))

    lines = [
        "🇫🇷 <b>katabump 续期报告</b>",
        "",
        f"{icon} <b>{status}</b>",
        f"👤 账户：<code>{mask_email(ACCOUNT)}</code>",
        f"🌐 出口 IP：<code>{ip or '未获取'}</code>",
        f"🛡️ 代理：{'✅ VPNGate 出口' if vpn_ok else ('✅ sing-box socks5' if '挂载代理' in log else '⚠️ 未连接')}",
        f"🔑 登录：{'✅ 成功' if login_ok else '❌ 失败'}",
        f"🧩 Turnstile：{'✅ 通过' if turnstile else '⚠️ 未通过/未出现'}",
    ]
    if sid:
        lines.append(f"🖥️ 服务器 ID：<code>{sid}</code>")
    if next_renew:
        lines.append(f"📅 下次可续：{next_renew}")
    if elapsed:
        lines.append(f"⏱️ 本次耗时：{elapsed}s")
    lines.append(f"🚀 触发方式：{'手动' if TRIGGER == 'workflow_dispatch' else '定时'}")
    lines.append(f"🕐 执行时间：{now}")
    if alert:
        lines += ["", "📝 <b>页面提示</b>", f"<i>{alert[:400]}</i>"]
    if RUN_URL:
        lines += ["", f'🔗 <a href="{RUN_URL}">查看运行日志</a>']

    text = "\n".join(lines)
    print("=" * 30)
    print(text)
    print("=" * 30)

    if not TOKEN or not CHAT:
        print("ℹ️ 未配置 TG，跳过推送")
        return

    try:
        r = requests.post(
            f"https://api.telegram.org/bot{TOKEN}/sendMessage",
            json={
                "chat_id": CHAT,
                "text": text,
                "parse_mode": "HTML",
                "disable_web_page_preview": True,
            },
            timeout=15,
        )
        print("📩 详细报告发送成功" if r.status_code == 200 else f"⚠️ 发送失败: {r.text[:200]}")
    except Exception as e:
        print(f"⚠️ 发送异常: {e}")


if __name__ == "__main__":
    main()

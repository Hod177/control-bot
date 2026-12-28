#!/usr/bin/env python3
"""
Control bot — manage / inspect your stack from Telegram.

Commands (private chat with bot, or allowed group):
  /start /help  — list commands
  /ping         — bot alive
  /status       — env summary (no secrets)
  /time         — UTC time

Optional: ADMIN_IDS=123,456  (only those Telegram user ids can run commands)
"""
from __future__ import annotations

import os
import sys
import time
from datetime import datetime, timezone
from typing import Any

import requests

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
ADMIN_IDS = {
    int(x.strip())
    for x in os.getenv("ADMIN_IDS", "").split(",")
    if x.strip().isdigit()
}
STACK_NAME = os.getenv("STACK_NAME", "Hod177 bots")
OFFSET_FILE = os.getenv("OFFSET_FILE", "control_offset.txt")

API = f"https://api.telegram.org/bot{TOKEN}"


def log(m: str) -> None:
    print(f"[{datetime.now(timezone.utc).strftime('%H:%M:%S UTC')}] {m}")


def api(method: str, **params: Any) -> dict[str, Any]:
    r = requests.post(f"{API}/{method}", json=params, timeout=30)
    return r.json() if r.content else {}


def load_offset() -> int:
    try:
        return int(open(OFFSET_FILE).read().strip())
    except (OSError, ValueError):
        return 0


def save_offset(n: int) -> None:
    try:
        open(OFFSET_FILE, "w").write(str(n))
    except OSError:
        pass


def allowed(user_id: int | None) -> bool:
    if not ADMIN_IDS:
        return True
    return user_id is not None and user_id in ADMIN_IDS


def reply(chat_id: int, text: str) -> None:
    api("sendMessage", chat_id=chat_id, text=text, parse_mode="HTML")


def handle(chat_id: int, user_id: int | None, text: str) -> None:
    if not allowed(user_id):
        reply(chat_id, "⛔ Not authorized.")
        return
    cmd = (text or "").strip().split()[0].split("@")[0].lower()

    if cmd in ("/start", "/help"):
        reply(
            chat_id,
            f"<b>{STACK_NAME}</b> control\n\n"
            "/ping — alive check\n"
            "/status — config summary\n"
            "/time — UTC now\n"
            "/help — this list",
        )
    elif cmd == "/ping":
        reply(chat_id, "pong ✅")
    elif cmd == "/time":
        reply(chat_id, datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"))
    elif cmd == "/status":
        leagues = os.getenv("LEAGUE_IDS", "(not set on control bot)")
        provider = os.getenv("PROVIDER", "n/a")
        mode = os.getenv("MODE", "n/a")
        reply(
            chat_id,
            "<b>Status</b>\n"
            f"Stack: {STACK_NAME}\n"
            f"UTC: {datetime.now(timezone.utc).strftime('%H:%M:%S')}\n"
            f"PROVIDER={provider}\n"
            f"MODE={mode}\n"
            f"LEAGUE_IDS={leagues}\n"
            "Workers: check host (docker ps / systemctl)\n"
            "Secrets are never printed.",
        )
    else:
        reply(chat_id, "Unknown. Try /help")


def main() -> None:
    print("=" * 40)
    print("🎛 Control Bot")
    print("=" * 40)
    if not TOKEN:
        print("❌ TELEGRAM_BOT_TOKEN required")
        sys.exit(1)
    offset = load_offset()
    log(f"Polling from offset {offset}")
    while True:
        try:
            data = api("getUpdates", offset=offset, timeout=25)
            for upd in data.get("result") or []:
                offset = max(offset, int(upd["update_id"]) + 1)
                save_offset(offset)
                msg = upd.get("message") or upd.get("edited_message") or {}
                text = msg.get("text") or ""
                chat = (msg.get("chat") or {}).get("id")
                user = (msg.get("from") or {}).get("id")
                if chat and text.startswith("/"):
                    handle(int(chat), int(user) if user else None, text)
        except Exception as e:
            log(f"Error: {e}")
            time.sleep(3)
        time.sleep(0.5)


if __name__ == "__main__":
    main()

"""Delivery of the daily brief to Telegram or Discord.

Only sends when credentials are actually configured:
  - DISCORD_WEBHOOK_URL  -> Discord webhook POST
  - TELEGRAM_BOT_TOKEN + TELEGRAM_CHAT_ID -> Telegram sendMessage

Otherwise it runs in dry-run mode and prints the brief to stdout. No outbound
network call is made unless the operator explicitly wires credentials in .env.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Optional


def discord_webhook_url() -> Optional[str]:
    return os.environ.get("DISCORD_WEBHOOK_URL") or None


def telegram_credentials() -> Optional[tuple[str, str]]:
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID")
    if token and chat_id:
        return token, chat_id
    return None


def _post_json(url: str, payload: dict, timeout: int = 20) -> tuple[int, str]:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json", "User-Agent": "solana-pool-guard/1.0"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read().decode(errors="replace")
    except urllib.error.HTTPError as exc:
        body = exc.read().decode(errors="replace")[:300]
        return exc.code, body
    except Exception as exc:  # noqa: BLE001
        return 0, str(exc)


def send_brief(brief: str) -> tuple[bool, str]:
    """Return (ok, message). Never raises: delivery failures are reported, not fatal."""
    webhook = discord_webhook_url()
    if webhook:
        status, body = _post_json(webhook, {"content": brief[:4000]})
        if 200 <= status < 300:
            return True, f"discord webhook delivered (HTTP {status})"
        return False, f"discord webhook failed (HTTP {status}): {body}"

    creds = telegram_credentials()
    if creds:
        token, chat_id = creds
        url = f"https://api.telegram.org/bot{token}/sendMessage"
        status, body = _post_json(url, {"chat_id": chat_id, "text": brief[:4000]})
        if 200 <= status < 300:
            return True, f"telegram delivered (HTTP {status})"
        return False, f"telegram failed (HTTP {status}): {body}"

    # Dry run: no credentials configured. Print so an operator can inspect.
    print("---- DRY-RUN BRIEF (no DISCORD_WEBHOOK_URL / TELEGRAM_* configured) ----")
    print(brief)
    print("---- END DRY-RUN BRIEF ----")
    return True, "dry-run: brief printed to stdout (no credentials configured)"

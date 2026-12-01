#!/usr/bin/env python3
"""
Biotech Research Digest Agent - Stage 4: Telegram delivery.
Reads telegram_posts.json (from format.py) and posts each message to the
channel with the Telegram Bot API (free).

Configured ONLY through environment variables - the token never lives in
code and is set as a GitHub Actions secret:
  TELEGRAM_BOT_TOKEN    the bot token from BotFather
  TELEGRAM_CHANNEL_ID   the channel id, e.g. @channelname or -1001234567890

If the variables are not set, the script prints a skip notice and exits
cleanly, so the daily run never fails before Telegram is connected.

Delivery is both (Rohan's call, 2026-11-26): the text posts for quick
reading in the channel, then the full day's digest as one PDF document
that members can save, print and forward like a file.

Run:  python3 deliver_telegram.py
"""
import json
import os
import sys
import time
import urllib.parse
import urllib.request
import uuid
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).parent

# The "posted today" lock. After a digest is delivered, today's date
# (IST, the timezone the digest is dated in) is written to this file,
# and the workflow commits it back to the repo. Before posting, this
# script reads the file: if it already holds today's date, the digest
# for today is already in the channel, so the run stops here and sends
# nothing. That is what makes a second run on the same day harmless -
# a late scheduled run and a manual re-run can never post twice.
# (One honest limit: if two runs started in the very same minute, both
# could read the file before either writes it. In practice that never
# happens - there is one schedule, and the morning watchdog waits for
# a run in progress instead of starting another.)
IST = ZoneInfo("Asia/Kolkata")
MARKER = HERE / "state" / "last_posted.txt"


def today_ist() -> str:
    return datetime.now(IST).date().isoformat()


def already_posted_today() -> bool:
    try:
        return MARKER.read_text().strip() == today_ist()
    except FileNotFoundError:
        return False


def mark_posted_today() -> None:
    MARKER.parent.mkdir(parents=True, exist_ok=True)
    MARKER.write_text(today_ist() + "\n")


def send(token: str, channel: str, text: str) -> None:
    data = urllib.parse.urlencode({
        "chat_id": channel,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": "false",
    }).encode()
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/sendMessage", data=data)
    with urllib.request.urlopen(req, timeout=30) as r:
        result = json.loads(r.read())
    if not result.get("ok"):
        raise RuntimeError(f"Telegram said no: {result}")


def send_document(token: str, channel: str, path: Path, caption: str) -> None:
    """Upload a file to the channel with sendDocument (multipart, stdlib)."""
    boundary = f"----digest{uuid.uuid4().hex}"
    body = b""
    for name, value in (("chat_id", channel), ("caption", caption)):
        body += f"--{boundary}\r\n".encode()
        body += f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode()
        body += f"{value}\r\n".encode()
    body += f"--{boundary}\r\n".encode()
    body += ('Content-Disposition: form-data; name="document"; '
             f'filename="{path.name}"\r\n').encode()
    body += b"Content-Type: application/pdf\r\n\r\n"
    body += path.read_bytes()
    body += f"\r\n--{boundary}--\r\n".encode()
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/sendDocument", data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    with urllib.request.urlopen(req, timeout=60) as r:
        result = json.loads(r.read())
    if not result.get("ok"):
        raise RuntimeError(f"Telegram said no: {result}")


def main() -> None:
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    channel = os.environ.get("TELEGRAM_CHANNEL_ID", "")
    if not (token and channel):
        print("Telegram not configured yet - skipping delivery.")
        print("Set TELEGRAM_BOT_TOKEN and TELEGRAM_CHANNEL_ID to enable it.")
        return

    # Posted-today lock: one digest per day, ever.
    if already_posted_today():
        print(f"Digest for {today_ist()} was already posted - "
              "stopping here, nothing sent.")
        return

    posts = json.loads((HERE / "telegram_posts.json").read_text())
    for i, post in enumerate(posts):
        send(token, channel, post)
        print(f"  posted {i + 1}/{len(posts)}")
        time.sleep(1)  # stay well inside Telegram's rate limits

    pdf = HERE / "digest.pdf"
    if pdf.exists():
        today = posts[0].split("\n")[1] if len(posts[0].split("\n")) > 1 else ""
        send_document(token, channel, pdf,
                      f"Biotech Research Digest - {today} (full PDF)")
        print("  posted the full digest PDF")

    print(f"Done: {len(posts)} posts plus the PDF delivered to the channel")
    # Full delivery succeeded - write today's date so a later run
    # today sees it and stops. The workflow's next step commits it.
    mark_posted_today()
    print(f"  recorded {today_ist()} as posted")


if __name__ == "__main__":
    sys.exit(main())

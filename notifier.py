import os
import requests

from dotenv import load_dotenv

load_dotenv()
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")

_WARNING_SHOWN = False

def send_telegram_alert(message: str):
    """
    Sends a formatted text message via the Telegram Bot API.
    Fails silently (with a print info) if placeholders are not replaced.
    """
    global _WARNING_SHOWN
    if not TELEGRAM_BOT_TOKEN or TELEGRAM_BOT_TOKEN == "YOUR_BOT_TOKEN_HERE":
        if not _WARNING_SHOWN:
            print("  ⚠️ Telegram Warning: Bot token missing. Skipping alert (further warnings suppressed).")
            _WARNING_SHOWN = True
        return

    if not TELEGRAM_CHAT_ID or TELEGRAM_CHAT_ID == "YOUR_CHAT_ID_HERE":
        if not _WARNING_SHOWN:
            print("  ⚠️ Telegram Warning: Chat ID missing. Skipping alert (further warnings suppressed).")
            _WARNING_SHOWN = True
        return

    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": message,
        "parse_mode": "HTML"
    }

    try:
        response = requests.post(url, json=payload, timeout=5)
        response.raise_for_status()
    except requests.exceptions.RequestException as e:
        print(f"  ❌ Telegram API Error: Could not send alert ({e})")
    except Exception as e:
        print(f"  ❌ Telegram Alert Error: Unexpected error ({e})")

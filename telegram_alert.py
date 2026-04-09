import os
import requests
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")

def send_alert(message: str):
    """
    Sends a formatted text message to the configured Telegram chat.
    Fails silently (with a print) if the network is down or keys are missing,
    ensuring the main algorithm does not crash.
    """
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        print("  ⚠️ Telegram Warning: Bot token or Chat ID is missing in .env")
        return

    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": message,
        "parse_mode": "HTML"  # Allows bolding <b> etc.
    }

    try:
        response = requests.post(url, json=payload, timeout=5)
        response.raise_for_status()
    except requests.exceptions.RequestException as e:
        print(f"  ❌ Telegram API Error: Could not send alert ({e})")
    except Exception as e:
        print(f"  ❌ Telegram Alert Error: Unexpected error ({e})")


if __name__ == "__main__":
    # Test the configuration
    print("Sending test message to Telegram...")
    send_alert("🟢 <b>Quant Sniper MLOps</b>: Telegram Link Active!")
    print("Test finished. Check your Telegram app!")

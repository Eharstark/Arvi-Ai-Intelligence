import os
import requests
from dotenv import load_dotenv

load_dotenv()

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")

if not TOKEN:
    raise SystemExit("Telegram token missing from .env")

BASE = f"https://api.telegram.org/bot{TOKEN}"

try:
    response = requests.get(
        f"{BASE}/getUpdates",
        timeout=15
    )
    response.raise_for_status()
    updates = response.json()

    if not updates.get("ok"):
        raise SystemExit("Telegram API returned an error.")

    messages = updates.get("result", [])

    if not messages:
        raise SystemExit(
            "No messages found. Send /start to your bot and run again."
        )

    chat_id = messages[-1]["message"]["chat"]["id"]

    result = requests.post(
        f"{BASE}/sendMessage",
        json={
            "chat_id": chat_id,
            "text": (
                "Hello! ❤️\n\n"
                "VoiceMentor is now connected to Telegram.\n"
                "Your notification system is being tested!"
            )
        },
        timeout=15
    )

    result.raise_for_status()

    if result.json().get("ok"):
        print("SUCCESS: Telegram notification sent!")
    else:
        print("Telegram could not send the message.")

except requests.RequestException as error:
    print("Connection error:", error)

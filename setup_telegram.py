import os
import requests
from dotenv import load_dotenv

load_dotenv(override=True)

token = os.getenv("TELEGRAM_BOT_TOKEN")

if not token:
    raise SystemExit("TELEGRAM_BOT_TOKEN missing from .env")

url = f"https://api.telegram.org/bot{token}/getUpdates"

response = requests.get(url, timeout=15)
response.raise_for_status()
data = response.json()

if not data.get("ok"):
    raise SystemExit("Could not retrieve Telegram updates.")

chat_id = None

for update in reversed(data.get("result", [])):
    message = update.get("message", {})
    chat = message.get("chat", {})

    if chat.get("type") == "private":
        chat_id = chat.get("id")
        break

if chat_id is None:
    raise SystemExit("No private chat found. Send /start to your bot.")

env_path = ".env"

with open(env_path, "r") as file:
    lines = file.readlines()

lines = [
    line for line in lines
    if not line.strip().startswith("TELEGRAM_CHAT_ID=")
]

lines.append(f"TELEGRAM_CHAT_ID={chat_id}\n")

with open(env_path, "w") as file:
    file.writelines(lines)

os.chmod(env_path, 0o600)

print("SUCCESS: Telegram Chat ID saved securely in .env")

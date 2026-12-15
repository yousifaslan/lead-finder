"""Step 5: send a Telegram message after every search (like Project 2's alerts).

The bot token and chat id are secrets, so they are never written in the code. They are read from
environment variables, or from a file called .env in this folder (it is in .gitignore, so it never goes to GitHub):
    TELEGRAM_BOT_TOKEN=123456:ABC...      (from @BotFather)
    TELEGRAM_CHAT_ID=123456789            (found by: python notify.py setup)

    python notify.py setup    find your chat id after you sent the bot a message, and save it in .env
    python notify.py test     send a test message

Anyone (the teacher too) who opens https://t.me/leadfinder_COE203_bot and presses Start gets every alert.
"""
import json
import os
import sys
from urllib.parse import urlencode
from datetime import datetime
from pathlib import Path

import requests

from clean import plain   # "Çekik" sorts with C, not after Z

LOG_FILE = "data/alerts.log"
ENV_FILE = Path(".env")
SUBSCRIBERS = Path("data/subscribers.json")     # everyone who pressed Start in the bot (not on GitHub)
BOT_LINK = "https://t.me/leadfinder_COE203_bot"


def settings():
    """Read KEY=value lines from .env; environment variables win."""
    values = {}
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                key, value = line.split("=", 1)
                values[key.strip()] = value.strip().strip('"')
    values.update({key: value for key, value in os.environ.items() if key.startswith("TELEGRAM_")})
    return values.get("TELEGRAM_BOT_TOKEN"), values.get("TELEGRAM_CHAT_ID")


def send(message, file=None):
    """Print the alert, add it to the log file, and send it to Telegram if a bot is set up.
    A long message is cut into parts (Telegram allows 4,096 characters per message). `file` is sent as a document."""
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    print(f"ALERT [{stamp}]\n{message}")
    Path(LOG_FILE).parent.mkdir(exist_ok=True)
    with open(LOG_FILE, "a", encoding="utf-8") as log:
        log.write(f"[{stamp}] {message}\n\n")
    token, chat = settings()
    if not token:
        print("(Telegram not set up: add TELEGRAM_BOT_TOKEN to .env)")
        return False
    sent = 0
    for person in subscribers(token, chat):
        try:
            for part in split(message):
                answer = requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                                       data={"chat_id": person, "text": part}, timeout=20)
            if file:
                with open(file, "rb") as document:
                    requests.post(f"https://api.telegram.org/bot{token}/sendDocument",
                                  data={"chat_id": person}, files={"document": document}, timeout=60)
            sent += answer.ok
        except requests.RequestException:
            # The error text would contain the URL with the token, so we do not print it.
            print("(one Telegram message failed)")
    print(f"(Telegram: sent to {sent} people)")
    return sent > 0


def split(message, size=4000):
    """Cut a long message at line ends into parts Telegram accepts."""
    parts, current = [], ""
    for line in message.splitlines():
        if len(current) + len(line) + 1 > size:
            parts.append(current)
            current = ""
        current += line + "\n"
    return parts + [current]


def subscribers(token, own_chat):
    """Everyone who opened the bot and pressed Start gets the alerts, for example the teacher.
    Telegram keeps new messages to the bot for 24 hours; we read them and remember the chat ids."""
    saved = set(json.loads(SUBSCRIBERS.read_text())) if SUBSCRIBERS.exists() else set()
    try:
        updates = requests.get(f"https://api.telegram.org/bot{token}/getUpdates", timeout=20).json()
        saved |= {u["message"]["chat"]["id"] for u in updates.get("result", []) if "message" in u}
    except requests.RequestException:
        pass
    if own_chat:
        saved.add(int(own_chat))
    SUBSCRIBERS.parent.mkdir(exist_ok=True)
    SUBSCRIBERS.write_text(json.dumps(sorted(saved)))
    return saved


def search_message(df, place, kind):
    """The alert after one search: it is done, look at the website or the CSV file sent with it."""
    link = "http://127.0.0.1:8000/?" + urlencode({"place": place, "kind": kind})
    return (f"Your search is done: {kind} in {place}\n\n"
            f"See the businesses on the website:\n{link}\n\nor open the CSV file below.")


def search_file(df, place, kind):
    """The same businesses as a CSV file to open on the phone."""
    here = df.loc[(df["place"] == place) & (df["kind"] == kind)].sort_values("name", key=plain)
    path = Path("data") / ("".join(c if c.isalnum() else "_" for c in f"{kind}_{place}") + ".csv")
    here[["name", "category", "area", "phone", "website", "social", "rating", "address"]].to_csv(path, index=False)
    return path


def summary_message(summary, new):
    """The alert after a run from the command line: totals and new businesses."""
    lines = [f"Lead Finder: {summary['kept']:,} businesses",
             f"{summary['with_phone']:,} with a phone, {summary['with_website']:,} with a website"]
    if len(new):
        lines.append(f"\n{len(new)} NEW businesses since the last search:")
        best = new.loc[new["phone"].notna()].head(5)
        lines += ("- " + best["name"] + " (" + best["place"] + ") " + best["phone"]).tolist()
    return "\n".join(lines)


def setup():
    """After you send any message to your bot, Telegram knows your chat id. Save it in .env."""
    token, _ = settings()
    if not token:
        print("First put this line in the .env file:  TELEGRAM_BOT_TOKEN=your-token-from-BotFather")
        return
    try:
        updates = requests.get(f"https://api.telegram.org/bot{token}/getUpdates", timeout=20).json()
    except requests.RequestException:
        print("Could not reach Telegram. Check the token.")
        return
    chats = [u["message"]["chat"]["id"] for u in updates.get("result", []) if "message" in u]
    if not chats:
        print("No message found. Open your bot in Telegram, press Start, send 'hi', then run this again.")
        return
    lines = [line for line in ENV_FILE.read_text(encoding="utf-8").splitlines()
             if not line.startswith("TELEGRAM_CHAT_ID")]
    ENV_FILE.write_text("\n".join(lines + [f"TELEGRAM_CHAT_ID={chats[-1]}"]) + "\n", encoding="utf-8")
    print("Chat id saved in .env. Now run: python notify.py test")


if __name__ == "__main__":
    if sys.argv[1:] == ["setup"]:
        setup()
    elif sys.argv[1:] == ["test"]:
        print("Sent!" if send("Lead Finder is connected to Telegram.") else "Not sent.")
    else:
        print(__doc__)

import os
import json
import urllib.request
import urllib.parse
from datetime import datetime, timezone

SYMBOLS = [
    "BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT",
    "XRPUSDT", "DOGEUSDT", "ADAUSDT", "LINKUSDT"
]

API_URL = "https://www.carryroom.com/api/v1/latest"
STATE_FILE = "funding_state.json"

USER_KEY = os.environ["PUSHOVER_USER_KEY"]
APP_TOKEN = os.environ["PUSHOVER_APP_TOKEN"]


def fetch_data():
    req = urllib.request.Request(
        API_URL,
        headers={"User-Agent": "Mozilla/5.0"}
    )
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.loads(response.read().decode())


def send_alert(symbol, rate):
    payload = urllib.parse.urlencode({
        "token": APP_TOKEN,
        "user": USER_KEY,
        "title": "BINANCE FUNDING ALERT",
        "message": (
            f"{symbol}\n"
            f"Funding: {rate * 100:.5f}% / 8h\n"
            "Funding Rate dang AM!"
        ),
        "priority": 1
    }).encode()

    req = urllib.request.Request(
        "https://api.pushover.net/1/messages.json",
        data=payload
    )

    with urllib.request.urlopen(req, timeout=20) as response:
        print("Pushover:", symbol, response.status)


def main():
    try:
        with open(STATE_FILE, "r") as f:
            previous = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        previous = {}

    data = fetch_data()
    rows = data.get("rows", [])

    if not rows:
        raise RuntimeError("API khong tra ve du lieu")

    venues = sorted(set(
        str(item.get("venue", "")) for item in rows
    ))
    print("Total rows:", len(rows))
    print("Available venues:", venues)

    rates = {}

    for item in rows:
        venue = str(item.get("venue", "")).lower()
        symbol = str(item.get("symbol", "")).upper()
        rate = item.get("funding_rate_8h")

        if "binance" not in venue:
            continue

        if symbol not in SYMBOLS or rate is None:
            continue

        rates[symbol] = float(rate)

    current = previous.copy()
    found = 0

    for symbol in SYMBOLS:
        if symbol not in rates:
            print("Missing:", symbol)
            continue

        found += 1
        rate = rates[symbol]
        negative = rate < 0

        print(
            datetime.now(timezone.utc).isoformat(),
            symbol,
            f"{rate * 100:.5f}%"
        )

        if negative and previous.get(symbol) is not True:
            send_alert(symbol, rate)

        current[symbol] = negative

    if found == 0:
        raise RuntimeError(
            "Khong tim thay Binance symbols. "
            "Can kiem tra venue trong log."
        )

    with open(STATE_FILE, "w") as f:
        json.dump(current, f, indent=2)

    print("SUCCESS - Checked", found, "symbols")


if __name__ == "__main__":
    main()

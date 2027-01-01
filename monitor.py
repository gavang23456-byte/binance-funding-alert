
import os
import json
import urllib.request
import urllib.parse
from datetime import datetime, timezone

SYMBOLS = [
    "OGUSDT",
    "HOMEUSDT",
    "BABYUSDT",
    "RAREUSDT",
    "HAEDALUSDT",
    "CFGUSDT",
    "AIGENSYNUSDT",
    "VANAUSDT"
]

API_URL = "https://www.carryroom.com/api/v1/latest"
STATE_FILE = "funding_state.json"

USER_KEY = os.environ["PUSHOVER_USER_KEY"]
APP_TOKEN = os.environ["PUSHOVER_APP_TOKEN"]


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

    request = urllib.request.Request(
        "https://api.pushover.net/1/messages.json",
        data=payload
    )

    with urllib.request.urlopen(request, timeout=20) as response:
        print("Pushover:", symbol, response.status)


def fetch_data():
    request = urllib.request.Request(
        API_URL,
        headers={"User-Agent": "Mozilla/5.0"}
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode())


def main():
    try:
        with open(STATE_FILE, "r") as file:
            previous = json.load(file)
    except (FileNotFoundError, json.JSONDecodeError):
        previous = {}

    data = fetch_data()
    rows = data.get("rows", [])

    if not rows:
        raise RuntimeError("API khong tra ve du lieu")

    print("Total rows:", len(rows))

    venues = sorted(set(
        str(item.get("venue", "")) for item in rows
    ))

    print("Available venues:", venues)

    # Lay du lieu Binance
    binance_rows = [
        item for item in rows
        if item.get("venue") == "binance_perp"
    ]

    print("BINANCE TOTAL:", len(binance_rows))

    # In mau du lieu de xac dinh ten coin
    print(
        "BINANCE SAMPLE:",
        json.dumps(binance_rows[:10], ensure_ascii=False)
    )

    btc_rows = [
        item for item in binance_rows
        if "BTC" in str(item.get("symbol", "")).upper()
        or "BTC" in str(item.get("canonical", "")).upper()
    ]

    print(
        "BTC DATA:",
        json.dumps(btc_rows[:10], ensure_ascii=False)
    )

    # Tim cac cap can theo doi
    rates = {}

    for item in binance_rows:
        symbol = str(item.get("symbol", "")).upper()
        canonical = str(item.get("canonical", "")).upper()
        rate = item.get("funding_rate_8h")

        matched_symbol = None

        for target in SYMBOLS:
            base = target.replace("USDT", "")

            if symbol == target or symbol == base:
                matched_symbol = target
                break

            if canonical == base:
                matched_symbol = target
                break

        if matched_symbol and rate is not None:
            rates[matched_symbol] = float(rate)

    print("MATCHED SYMBOLS:", list(rates.keys()))
    for target in ["OG", "BABY"]:
    print(
        "CHECK", target,
        json.dumps([
            x for x in binance_rows
            if target in str(x.get("symbol", "")).upper()
            or target in str(x.get("canonical", "")).upper()
        ], ensure_ascii=False)
    )

    if not rates:
        print("Chua tim thay cap coin. Can xem BINANCE SAMPLE.")
        return

    current = previous.copy()

    for symbol, rate in rates.items():
        negative = rate < 0

        print(
            datetime.now(timezone.utc).isoformat(),
            symbol,
            f"{rate * 100:.5f}% / 8h"
        )

        if negative and previous.get(symbol) is not True:
            send_alert(symbol, rate)

        current[symbol] = negative

    with open(STATE_FILE, "w") as file:
        json.dump(current, file, indent=2)

    print("SUCCESS - Checked", len(rates), "symbols")


if __name__ == "__main__":
    main()

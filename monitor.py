import os
import json
import urllib.request
import urllib.parse
from datetime import datetime, timezone

SYMBOLS = [
    "OGUSDT", "HOMEUSDT", "BABYUSDT", "RAREUSDT",
    "HAEDALUSDT", "CFGUSDT", "AIGENSYNUSDT", "VANAUSDT"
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

    req = urllib.request.Request(
        API_URL,
        headers={"User-Agent": "Mozilla/5.0"}
    )

    with urllib.request.urlopen(req, timeout=30) as response:
        data = json.loads(response.read().decode())

    rows = data.get("rows", [])
    if not rows:
        raise RuntimeError("API khong co du lieu")

    binance_rows = [
        x for x in rows
        if x.get("venue") == "binance_perp"
        and x.get("instrument") == "perp"
        and x.get("settlement") == "usdt"
    ]

    print("BINANCE TOTAL:", len(binance_rows))

    # In cac dong OG va BABY de kiem tra
    for target in ["OG", "BABY"]:
        matches = [
            x for x in binance_rows
            if target in str(x.get("symbol", "")).upper()
            or target in str(x.get("canonical", "")).upper()
        ]
        print(
            "CHECK", target,
            json.dumps(matches, ensure_ascii=False)
        )

    rates = {}

    for item in binance_rows:
        symbol = str(item.get("symbol", "")).upper()
        canonical = str(item.get("canonical", "")).upper()
        rate = item.get("funding_rate_8h")

        for target in SYMBOLS:
            base = target.replace("USDT", "")

            if symbol == base or canonical == base:
                if rate is not None:
                    rates[target] = float(rate)
                break

    print("MATCHED SYMBOLS:", list(rates.keys()))

    current = previous.copy()

    for symbol in SYMBOLS:
        if symbol not in rates:
            print("MISSING:", symbol)
            continue

        rate = rates[symbol]
        negative = rate < 0

        print(
            datetime.now(timezone.utc).isoformat(),
            symbol,
            f"{rate * 100:.5f}% / 8h"
        )

        if negative and previous.get(symbol) is not True:
            send_alert(symbol, rate)
            current[symbol] = negative

    with open(STATE_FILE, "w") as f:
        json.dump(current, f, indent=2)

    print("SUCCESS - Checked", len(rates), "of", len(SYMBOLS), "symbols")


if __name__ == "__main__":
    main()

import os
import json
import urllib.request
import urllib.parse
from datetime import datetime, timezone

SYMBOLS = [
    "BTCUSDT",
    "ETHUSDT",
    "BNBUSDT",
    "SOLUSDT",
    "XRPUSDT",
    "DOGEUSDT",
    "ADAUSDT",
    "LINKUSDT"
]

USER_KEY = os.environ["PUSHOVER_USER_KEY"]
APP_TOKEN = os.environ["PUSHOVER_APP_TOKEN"]

STATE_FILE = "funding_state.json"
API_URL = "https://api-dev.pipai.org/fapi/v1/premiumIndex"


def send_alert(symbol, rate):
    data = urllib.parse.urlencode({
        "token": APP_TOKEN,
        "user": USER_KEY,
        "title": "BINANCE FUNDING ALERT",
        "message": (
            f"{symbol}\n"
            f"Funding: {rate * 100:.5f}%\n"
            "Funding Rate dang AM!"
        ),
        "priority": 1
    }).encode()

    req = urllib.request.Request(
        "https://api.pushover.net/1/messages.json",
        data=data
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
        headers={"User-Agent": "FundingMonitor/1.0"}
    )

    with urllib.request.urlopen(req, timeout=30) as response:
        rows = json.loads(response.read().decode())

    if isinstance(rows, dict):
        rows = [rows]

    rates = {
        item["symbol"]: float(item["lastFundingRate"])
        for item in rows
        if "symbol" in item and "lastFundingRate" in item
    }

    current = {}

    for symbol in SYMBOLS:
        if symbol not in rates:
            print("Missing:", symbol)
            continue

        rate = rates[symbol]
        negative = rate < 0
        current[symbol] = negative

        print(
            datetime.now(timezone.utc).isoformat(),
            symbol,
            rate
        )

        if negative and previous.get(symbol) is not True:
            send_alert(symbol, rate)

    with open(STATE_FILE, "w") as f:
        json.dump(current, f, indent=2)


if __name__ == "__main__":
    main()

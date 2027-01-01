import os
import json
import urllib.request
import urllib.parse
import urllib.error
from datetime import datetime, timezone

SYMBOLS = [
    "0GUSDT",
    "HOMEUSDT",
    "BABYUSDT",
    "RAREUSDT",
    "HAEDALUSDT",
    "CFGUSDT",
    "AIGENSYNUSDT",
    "VANAUSDT"
]

API_URL = "https://fapi.binance.com/fapi/v1/premiumIndex"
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
            f"Funding: {rate * 100:.5f}%\n"
            "BINANCE FUNDING RATE AM!"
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

    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.loads(response.read().decode())
    except urllib.error.HTTPError as error:
        print("BINANCE HTTP ERROR:", error.code)
        print(error.read().decode(errors="replace")[:1000])
        raise


def main():
    try:
        with open(STATE_FILE, "r") as file:
            previous = json.load(file)
    except (FileNotFoundError, json.JSONDecodeError):
        previous = {}

    data = fetch_data()

    if not isinstance(data, list):
        raise RuntimeError("Binance API response khong hop le")

    rates = {}

    for item in data:
        symbol = item.get("symbol")
        if symbol in SYMBOLS:
            rates[symbol] = float(item["lastFundingRate"])

    print("FOUND:", list(rates.keys()))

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
            f"{rate * 100:.6f}%"
        )

        if negative and previous.get(symbol) is not True:
            send_alert(symbol, rate)

        current[symbol] = negative

    if not rates:
        raise RuntimeError("Khong tim thay cap Binance nao")

    with open(STATE_FILE, "w") as file:
        json.dump(current, file, indent=2)

    print("SUCCESS - Checked", len(rates), "of", len(SYMBOLS))


if __name__ == "__main__":
    main()

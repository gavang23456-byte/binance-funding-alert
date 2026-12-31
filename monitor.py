import os
import json
import urllib.request
import urllib.parse
from datetime import datetime, timezone

SYMBOLS = [
    "BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT",
    "XRPUSDT", "DOGEUSDT", "ADAUSDT", "LINKUSDT"
]

USER_KEY = os.environ["PUSHOVER_USER_KEY"]
APP_TOKEN = os.environ["PUSHOVER_APP_TOKEN"]

STATE_FILE = "funding_state.json"

def send_alert(symbol, rate):
    data = urllib.parse.urlencode({
        "token": APP_TOKEN,
        "user": USER_KEY,
        "title": "BINANCE FUNDING AM",
        "message": f"{symbol}\nFunding: {rate * 100:.5f}%\nFunding dang am!",
        "priority": 1
    }).encode()

    req = urllib.request.Request(
        "https://api.pushover.net/1/messages.json",
        data=data
    )

    with urllib.request.urlopen(req, timeout=15) as response:
        print("Alert:", symbol, response.status)

def main():
    try:
        with open(STATE_FILE, "r") as f:
            previous = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        previous = {}

    url = "https://fapi.binance.info/fapi/v1/premiumIndex"
    req = urllib.request.Request(
        url, headers={"User-Agent": "FundingMonitor/1.0"}
    )

    with urllib.request.urlopen(req, timeout=20) as response:
        rows = json.loads(response.read().decode())

    rates = {x["symbol"]: float(x["lastFundingRate"]) for x in rows}
    current = {}

    for symbol in SYMBOLS:
        if symbol not in rates:
            continue

        rate = rates[symbol]
        negative = rate < 0
        current[symbol] = negative

        print(datetime.now(timezone.utc).isoformat(), symbol, rate)

        if negative and previous.get(symbol) is False:
            send_alert(symbol, rate)

        # Lần đầu chưa có trạng thái: nếu đang âm thì cũng báo
        if negative and symbol not in previous:
            send_alert(symbol, rate)

    with open(STATE_FILE, "w") as f:
        json.dump(current, f)

if __name__ == "__main__":
    main()

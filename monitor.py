import os
import time
import json
import urllib.request
import urllib.parse
from datetime import datetime

# 8 cặp theo dõi - có thể chỉnh sửa
SYMBOLS = [
    "BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT",
    "XRPUSDT", "DOGEUSDT", "ADAUSDT", "LINKUSDT"
]

USER_KEY = os.environ["PUSHOVER_USER_KEY"]
APP_TOKEN = os.environ["PUSHOVER_APP_TOKEN"]

last_state = {}

def send_alert(symbol, rate):
    message = (
        f"{symbol}\n"
        f"Funding Rate: {rate * 100:.5f}%\n"
        f"Funding đang chuyển sang ÂM!"
    )

    data = urllib.parse.urlencode({
        "token": APP_TOKEN,
        "user": USER_KEY,
        "title": "🚨 BINANCE FUNDING ÂM",
        "message": message,
        "priority": 2,
        "retry": 60,
        "expire": 3600
    }).encode()

    req = urllib.request.Request(
        "https://api.pushover.net/1/messages.json",
        data=data
    )

    with urllib.request.urlopen(req, timeout=15) as response:
        print("Pushover:", response.status, symbol)

def check_funding():
    url = "https://fapi.binance.com/fapi/v1/premiumIndex"

    req = urllib.request.Request(
        url, headers={"User-Agent": "FundingMonitor/1.0"}
    )

    with urllib.request.urlopen(req, timeout=20) as response:
        rows = json.loads(response.read().decode())

    rates = {x["symbol"]: float(x["lastFundingRate"]) for x in rows}

    for symbol in SYMBOLS:
        if symbol not in rates:
            continue

        rate = rates[symbol]
        negative = rate < 0

        print(
            datetime.now().isoformat(),
            symbol,
            f"{rate * 100:.5f}%"
        )

        previous = last_state.get(symbol)

        if negative and previous is not True:
            send_alert(symbol, rate)

        last_state[symbol] = negative

while True:
    try:
        check_funding()
    except Exception as e:
        print("Lỗi:", str(e))

    time.sleep(30)

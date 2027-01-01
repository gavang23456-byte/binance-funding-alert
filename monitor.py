import os
import json
import urllib.request
import urllib.parse
import urllib.error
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

API_URL = "https://www.carryroom.com/api/v1/latest"

USER_KEY = os.environ["PUSHOVER_USER_KEY"]
APP_TOKEN = os.environ["PUSHOVER_APP_TOKEN"]

STATE_FILE = "funding_state.json"


def send_alert(symbol, rate):
    data = urllib.parse.urlencode({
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
        headers={"User-Agent": "Mozilla/5.0"}
    )

    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            data = json.loads(response.read().decode())
    except urllib.error.HTTPError as e:
        print("API HTTP error:", e.code)
        print(e.read().decode(errors="replace")[:1000])
        raise

    rows = data.get("rows", [])

    if not rows:
        raise RuntimeError(
            "API khong tra ve du lieu. Hay kiem tra response."
        )

    print("Total rows:", len(rows))
print("VENUES:", sorted(set(
    str(x.get("venue")) for x in rows
)))

print("BINANCE ROWS:", [
    x for x in rows
    if "binance" in str(x.get("venue", "")).lower()
][:5])

print("BTC ROWS:", [
    x for x in rows
    if "BTC" in str(x.get("symbol", "")).upper()
][:5])
    rates = {}

    for item in rows:
        symbol = str(item.get("symbol", "")).upper()
        venue = str(item.get("venue", "")).lower()
        rate = item.get("funding_rate_8h")

        if symbol not in SYMBOLS or rate is None:
            continue

        # Chỉ lấy dữ liệu Binance
        if "binance" not in venue:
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
            "Khong tim thay coin Binance. "
            "Hay xem Sample row trong log."
        )

    with open(STATE_FILE, "w") as f:
        json.dump(current, f, indent=2)
    print("SUCCESS - Checked", found, "symbols")


if __name__ == "__main__":
    main()

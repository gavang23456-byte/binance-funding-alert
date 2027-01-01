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

STATE_FILE = "funding_state.json"

USER_KEY = os.environ["PUSHOVER_USER_KEY"]
APP_TOKEN = os.environ["PUSHOVER_APP_TOKEN"]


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

    request = urllib.request.Request(
        "https://api.pushover.net/1/messages.json",
        data=data
    )

    with urllib.request.urlopen(request, timeout=20) as response:
        print("Pushover:", symbol, response.status)


def main():
    # Load previous states
    try:
        with open(STATE_FILE, "r") as file:
            previous = json.load(file)
    except (FileNotFoundError, json.JSONDecodeError):
        previous = {}

    # Fetch market data
    request = urllib.request.Request(
        API_URL,
        headers={"User-Agent": "Mozilla/5.0"}
    )

    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            data = json.loads(response.read().decode())
    except urllib.error.HTTPError as error:
        print("API HTTP error:", error.code)
        print(error.read().decode(errors="replace")[:1000])
        raise

    rows = data.get("rows", [])

    if not rows:
        raise RuntimeError("API khong tra ve du lieu")

    print("Total rows:", len(rows))

    # Debug venue and symbol information
    venues = sorted(set(
        str(item.get("venue", "")) for item in rows
    ))

    print("Available venues:", venues)

    binance_rows = [
        item for item in rows
        if "binance" in str(item.get("venue", "")).lower()
    ]

    print("Binance rows:", len(binance_rows))

    # Extract rates
    rates = {}

    for item in binance_rows:
        symbol = str(item.get("symbol", "")).upper()
        rate = item.get("funding_rate_8h")

        if symbol in SYMBOLS and rate is not None:
            rates[symbol] = float(rate)

    # Check each symbol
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

        # Alert only when entering negative funding
        if negative and previous.get(symbol) is not True:
            send_alert(symbol, rate)

        current[symbol] = negative

    if found == 0:
raise RuntimeError(
            "Khong tim thay Binance symbols. "
            "Kiem tra Available venues trong log."
        )

    # Save states
    with open(STATE_FILE, "w") as file:
        json.dump(current, file, indent=2)

    print("SUCCESS - Checked", found, "symbols")


if __name__ == "__main__":
    main()

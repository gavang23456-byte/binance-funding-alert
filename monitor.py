import os
import json
import urllib.request
import urllib.parse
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

API_BASE = "https://api.coinalyze.net/v1"
STATE_FILE = "funding_state.json"


def api_get(endpoint, params=None):
    url = API_BASE + endpoint

    if params:
        url += "?" + urllib.parse.urlencode(params)

    request = urllib.request.Request(
        url,
        headers={"api_key": os.environ["COINALYZE_API_KEY"]}
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode())


def send_alert(symbol, rate):
    payload = urllib.parse.urlencode({
        "token": os.environ["PUSHOVER_APP_TOKEN"],
        "user": os.environ["PUSHOVER_USER_KEY"],
        "title": "BINANCE FUNDING ALERT",
        "message": symbol + "\nFunding: " + str(round(rate * 100, 6)) + "%",
        "priority": 1
    }).encode()

    request = urllib.request.Request(
        "https://api.pushover.net/1/messages.json",
        data=payload
    )

    with urllib.request.urlopen(request, timeout=20) as response:
        print("Pushover:", response.status)


def main():
    try:
        with open(STATE_FILE, "r") as file:
            previous = json.load(file)
    except (FileNotFoundError, json.JSONDecodeError):
        previous = {}

    markets = api_get("/future-markets")
    market_symbols = {}

    for market in markets:
        exchange = str(market.get("exchange", "")).lower()
        base = str(market.get("base_asset", "")).upper()
        quote = str(market.get("quote_asset", "")).upper()
        original = str(market.get("symbol_on_exchange", "")).upper()

        if "binance" not in exchange:
            continue

        if not market.get("is_perpetual"):
            continue

        for target in SYMBOLS:
            if base + quote == target and original == target:
                market_symbols[target] = market["symbol"]

    print("SUPPORTED:", market_symbols)

    if not market_symbols:
        raise RuntimeError("No matching Binance markets found")

    data = api_get(
        "/funding-rate",
        {"symbols": ",".join(market_symbols.values())}
    )

    reverse_map = {}
    for target, api_symbol in market_symbols.items():
        reverse_map[api_symbol] = target

    rates = {}
    for item in data:
        api_symbol = item.get("symbol")
        if api_symbol in reverse_map:
            rates[reverse_map[api_symbol]] = float(item["value"])

    current = previous.copy()

    for symbol in SYMBOLS:
        if symbol not in rates:
            print("NO DATA:", symbol)
            continue

        rate = rates[symbol]
        negative = rate < 0

        print(
            datetime.now(timezone.utc).isoformat(),
            symbol,
            rate
        )

        if negative and previous.get(symbol) is not True:
            send_alert(symbol, rate)

        current[symbol] = negative

    if not rates:
        raise RuntimeError("No funding rates returned")

    with open(STATE_FILE, "w") as file:
        json.dump(current, file, indent=2)

    print("SUCCESS:", len(rates), "pairs checked")


if __name__ == "__main__":
    main()

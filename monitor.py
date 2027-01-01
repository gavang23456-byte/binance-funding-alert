
import os
import json
import urllib.request
import urllib.parse
from datetime import datetime, timezone

# =====================================
# TEST MODE
# True  = Send test notifications
# False = Monitor real funding
# =====================================

TEST_ALERT = False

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


def send_alert(symbol, rate, direction, test=False):
    if test:
        message = (
            symbol + "\n"
            + "Funding trước: +0.005000%\n"
            + "Funding giả lập hiện tại: -0.001000%\n"
            + "FUNDING TURNED NEGATIVE!\n"
            + "THIS IS A TEST ALERT"
        )
    else:
        message = (
            symbol + "\n"
            + "Funding: " + str(round(rate * 100, 6)) + "%\n"
            + direction
        )

    payload = urllib.parse.urlencode({
        "token": os.environ["PUSHOVER_APP_TOKEN"],
        "user": os.environ["PUSHOVER_USER_KEY"],
        "title": "BINANCE FUNDING ALERT",
        "message": message,
        "priority": 1
    }).encode()

    request = urllib.request.Request(
        "https://api.pushover.net/1/messages.json",
        data=payload
    )

    with urllib.request.urlopen(request, timeout=20) as response:
        result = json.loads(response.read().decode())

        if result.get("status") != 1:
            raise RuntimeError("Pushover failed: " + str(result))

        print("PUSHOVER SENT:", symbol, direction)


def main():

    # =====================================
    # TEST MODE - no state file changes
    # =====================================

    if TEST_ALERT:
        print("TEST MODE ENABLED")

        send_alert(
            "0GUSDT [TEST]",
            -0.00001,
            "FUNDING TURNED NEGATIVE!",
            test=True
        )

        send_alert(
            "0GUSDT [TEST]",
            0.00001,
            "FUNDING TURNED POSITIVE!",
            test=False
        )

        print("BOTH TEST ALERTS SENT")
        return

    # =====================================
    # LOAD PREVIOUS STATE
    # =====================================

    try:
        with open(STATE_FILE, "r") as file:
            previous = json.load(file)
    except (FileNotFoundError, json.JSONDecodeError):
        previous = {}

    # =====================================
    # GET BINANCE MARKETS
    # =====================================

    markets = api_get("/future-markets")
    market_symbols = {}

    for market in markets:
        exchange = str(market.get("exchange", "")).upper()
        base = str(market.get("base_asset", "")).upper()
        quote = str(market.get("quote_asset", "")).upper()

        if exchange != "A":
            continue

        if quote != "USDT":
            continue

        if not market.get("is_perpetual"):
            continue

        target = base + quote

        if target in SYMBOLS:
            market_symbols[target] = market["symbol"]

    print("BINANCE MARKETS FOUND:")
    print(json.dumps(market_symbols, indent=2))

    if not market_symbols:
        raise RuntimeError("No Binance markets found")

    # =====================================
    # GET FUNDING RATES
    # =====================================

    data = api_get(
        "/funding-rate",
        {"symbols": ",".join(market_symbols.values())}
    )

    reverse_map = {
        api_symbol: target
        for target, api_symbol in market_symbols.items()
    }

    rates = {}

    for item in data:
        api_symbol = item.get("symbol")

        if api_symbol in reverse_map:
            rates[reverse_map[api_symbol]] = float(item["value"])

    if not rates:
        raise RuntimeError("No funding rates returned")

    current = previous.copy()

    # =====================================
    # CHECK BOTH DIRECTIONS
    # =====================================

    for symbol in SYMBOLS:

        if symbol not in market_symbols:
            print("UNSUPPORTED:", symbol)
            continue

        if symbol not in rates:
            print("NO FUNDING DATA:", symbol)
            continue

        rate = rates[symbol]
        negative = rate < 0

        print(
            datetime.now(timezone.utc).isoformat(),
            symbol,
            "Funding:",
            rate
        )

        # First observation: initialize state, don't alert
        if symbol not in previous:
            current[symbol] = negative
            print("INITIALIZED:", symbol)
            continue

        was_negative = previous[symbol]

        # Positive -> Negative
        if not was_negative and negative:
            send_alert(
                symbol,
                rate,
                "FUNDING TURNED NEGATIVE!"
            )

        # Negative -> Positive
        elif was_negative and not negative:
            send_alert(
                symbol,
                rate,
                "FUNDING TURNED POSITIVE!"
            )

        current[symbol] = negative

    # =====================================
    # SAVE STATE
    # =====================================

    with open(STATE_FILE, "w") as file:
        json.dump(current, file, indent=2)

    print(
        "SUCCESS:",
        len(rates),
        "of",
        len(SYMBOLS),
        "pairs checked"
    )


if __name__ == "__main__":
    main()

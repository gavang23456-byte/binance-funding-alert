
import json
import urllib.request
import urllib.parse
import threading
from datetime import datetime
import websocket

# =====================================
# CONFIG
# =====================================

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

APP_TOKEN = __import__("os").environ["PUSHOVER_APP_TOKEN"]
USER_KEY = __import__("os").environ["PUSHOVER_USER_KEY"]

STATE_FILE = "funding_state.json"

WS_URL = (
    "wss://fstream.binance.com/market/stream?streams="
    + "/".join(
        s.lower() + "@markPrice@1s"
        for s in SYMBOLS
    )
)

rates = {}
finished = False
lock = threading.Lock()
ws = None


# =====================================
# SEND PUSHOVER
# =====================================

def send_report():

    global finished

    with lock:

        if finished:
            return

        finished = True
        snapshot = rates.copy()

    lines = [
        "BINANCE CURRENT FUNDING RATE",
        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "",
        "Estimated funding rate:",
        ""
    ]

    for symbol in SYMBOLS:

        if symbol in snapshot:

            rate = snapshot[symbol]

            lines.append(
                symbol + ": "
                + format(rate * 100, ".6f") + "%"
            )

        else:

            lines.append(symbol + ": NO DATA")

    message = "\n".join(lines)

    payload = urllib.parse.urlencode({
        "token": APP_TOKEN,
        "user": USER_KEY,
        "title": "FUNDING RATE TEST - BINANCE",
        "message": message,
        "priority": 1
    }).encode()

    request = urllib.request.Request(
        "https://api.pushover.net/1/messages.json",
        data=payload
    )

    try:

        with urllib.request.urlopen(
            request, timeout=20
        ) as response:

            result = json.loads(
                response.read().decode()
            )

            if result.get("status") == 1:
                print("PUSHOVER SENT SUCCESSFULLY")
            else:
                print("PUSHOVER FAILED:", result)

    except Exception as e:

        print("PUSHOVER ERROR:", e)

    print("\n".join(lines))

    if ws:
        ws.close()


# =====================================
# WEBSOCKET MESSAGE
# =====================================

def on_message(socket, message):

    try:

        packet = json.loads(message)

        data = packet.get("data", {})

        symbol = data.get("s")
        funding = data.get("r")

        if not symbol or funding is None:
            print("UNEXPECTED DATA:", message[:500])
            return

        symbol = symbol.upper()
        rate = float(funding)

        if symbol not in SYMBOLS:
            return

        with lock:
            rates[symbol] = rate
            count = len(rates)

        print(
            symbol,
            "FUNDING:",
            format(rate * 100, ".6f"),
            "%"
        )

        print("DATA RECEIVED:", count, "/", len(SYMBOLS))

        if count == len(SYMBOLS):
            send_report()

    except Exception as e:

        print("MESSAGE ERROR:", e)


# =====================================
# CONNECTION
# =====================================

def on_open(socket):

    print("CONNECTED TO BINANCE")
    print("WAITING FOR 8 FUNDING RATES...")

    timer = threading.Timer(30, send_report)
    timer.daemon = True
    timer.start()


def on_error(socket, error):

    print("WEBSOCKET ERROR:", error)


def on_close(socket, code, message):

    print("WEBSOCKET CLOSED:", code, message)


# =====================================
# START
# =====================================

print("====================================")
print("BINANCE FUNDING RATE TEST")
print("MONITORING:", len(SYMBOLS), "COINS")
print("====================================")

ws = websocket.WebSocketApp(
    WS_URL,
    on_open=on_open,
    on_message=on_message,
    on_error=on_error,
    on_close=on_close
)

ws.run_forever(
    ping_interval=20,
    ping_timeout=10
)

print("TEST FINISHED")

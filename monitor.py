
import os
import json
import urllib.request
import urllib.parse
import websocket
import threading
from datetime import datetime, timezone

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

APP_TOKEN = os.environ["PUSHOVER_APP_TOKEN"]
USER_KEY = os.environ["PUSHOVER_USER_KEY"]

WS_URL = "wss://fstream.binance.com/stream?streams=" + "/".join(
    s.lower() + "@markPrice@1s" for s in SYMBOLS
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
        with urllib.request.urlopen(request, timeout=20) as response:
            result = json.loads(response.read().decode())

            if result.get("status") == 1:
                print("PUSHOVER SENT SUCCESSFULLY")
            else:
                print("PUSHOVER FAILED:", result)

    except Exception as e:
        print("PUSHOVER ERROR:", e)

    print(message)

    if ws:
        ws.close()


# =====================================
# WEBSOCKET MESSAGE
# =====================================

def on_message(socket, message):

    data = json.loads(message).get("data", {})

    symbol = data.get("s")
    funding = data.get("r")

    if symbol and funding is not None:

        with lock:
            rates[symbol] = float(funding)

        print(
            symbol,
            "CURRENT FUNDING:",
            round(float(funding) * 100, 6),
            "%"
        )

        if len(rates) == len(SYMBOLS):
            send_report()


# =====================================
# CONNECTION
# =====================================

def on_open(socket):

    print("CONNECTED TO BINANCE")
    print("WAITING FOR 8 FUNDING RATES...")

    # If some symbols don't return data, send available data after 30s
    timer = threading.Timer(30, send_report)
    timer.daemon = True
    timer.start()


def on_error(socket, error):
    print("WEBSOCKET ERROR:", error)


def on_close(socket, code, message):
    print("WEBSOCKET CLOSED")


# =====================================
# START
# =====================================

print("STARTING FUNDING RATE TEST...")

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

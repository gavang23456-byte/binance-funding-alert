
import os
import json
import time
import urllib.request
import urllib.parse
import threading
import websocket
from datetime import datetime

# ==========================================
# CONFIGURATION
# ==========================================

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

STATE_FILE = "funding_state.json"

RUN_SECONDS = 600

APP_TOKEN = os.environ["PUSHOVER_APP_TOKEN"]
USER_KEY = os.environ["PUSHOVER_USER_KEY"]

WS_URL = (
    "wss://fstream.binance.com/market/stream?streams="
    + "/".join(
        symbol.lower() + "@markPrice@1s"
        for symbol in SYMBOLS
    )
)

# ==========================================
# GLOBAL STATE
# ==========================================

previous = {}
state_lock = threading.RLock()
stop_event = threading.Event()

ws = None
start_time = time.monotonic()


# ==========================================
# LOAD AND SAVE STATE
# ==========================================

def load_state():

    try:
        with open(STATE_FILE, "r") as f:
            data = json.load(f)

        if isinstance(data, dict):
            return data

    except (FileNotFoundError, json.JSONDecodeError):
        pass

    return {}


def save_state():

    with state_lock:
        snapshot = previous.copy()

    temp_file = STATE_FILE + ".tmp"

    with open(temp_file, "w") as f:
        json.dump(snapshot, f, indent=2)

    os.replace(temp_file, STATE_FILE)


# ==========================================
# PUSHOVER NOTIFICATION
# ==========================================

def send_alert(symbol, rate, direction):

    message = (
        symbol + "\n"
        + "Funding: "
        + format(rate * 100, ".6f") + "%\n"
        + direction + "\n"
        + datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    )

    payload = urllib.parse.urlencode({
        "token": APP_TOKEN,
        "user": USER_KEY,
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


# ==========================================
# FUNDING CHANGE DETECTION
# ==========================================

def check_funding(symbol, rate):

    negative = rate < 0

    with state_lock:

        # First observation: initialize without alert
        if symbol not in previous:

            previous[symbol] = negative
            save_state()

            print(
                "INITIALIZED:",
                symbol,
                "NEGATIVE" if negative else "POSITIVE"
            )

            return

        was_negative = previous[symbol]

        # No change: do nothing
        if was_negative == negative:
            return

        # Positive -> Negative
        if negative:

            direction = "FUNDING TURNED NEGATIVE!"

        # Negative -> Positive
        else:

            direction = "FUNDING TURNED POSITIVE!"

        print(
            "FUNDING CHANGED:",
            symbol,
            format(rate * 100, ".6f"),
            "%"
        )

        # Only update state after successful notification
        send_alert(symbol, rate, direction)

        previous[symbol] = negative

        save_state()


# ==========================================
# WEBSOCKET MESSAGE
# ==========================================

def on_message(socket, message):

    try:

        packet = json.loads(message)
        data = packet.get("data", {})

        symbol = data.get("s")
        funding = data.get("r")

        if not symbol or funding is None:
            return

        symbol = symbol.upper()

        if symbol not in SYMBOLS:
            return

        rate = float(funding)

        check_funding(symbol, rate)

    except Exception as e:

        print("MESSAGE ERROR:", str(e))


# ==========================================
# WEBSOCKET EVENTS
# ==========================================

def on_open(socket):

    print("CONNECTED TO BINANCE")
    print("REALTIME FUNDING MONITOR ACTIVE")
    print("MONITORING:", len(SYMBOLS), "COINS")


def on_error(socket, error):

    print("WEBSOCKET ERROR:", str(error))


def on_close(socket, code, message):

    print("WEBSOCKET CLOSED:", code, message)


# ==========================================
# STOP MONITOR
# ==========================================

def stop_monitor():

    print("MONITORING TIME FINISHED")

    stop_event.set()

    if ws:
        ws.close()


# ==========================================
# MAIN
# ==========================================

def main():

    global previous, ws

    previous = load_state()

    print("====================================")
    print("BINANCE FUNDING ALERT")
    print("COINS:", len(SYMBOLS))
    print("DURATION:", RUN_SECONDS, "SECONDS")
    print("====================================")

    # Create state file if it does not exist
    save_state()

    timer = threading.Timer(
        RUN_SECONDS,
        stop_monitor
    )

    timer.daemon = True
    timer.start()

    try:

        while not stop_event.is_set():

            remaining = RUN_SECONDS - (
                time.monotonic() - start_time
            )

            if remaining <= 0:
                break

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

            if not stop_event.is_set():

                print("RECONNECTING IN 5 SECONDS...")

                stop_event.wait(5)

    finally:

        stop_event.set()
        timer.cancel()

        if ws:
            ws.close()

        save_state()

        print("FUNDING STATE SAVED")
        print("MONITOR FINISHED")


if __name__ == "__main__":
    main()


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

# Run for 10 minutes
RUN_SECONDS = 600

# Reconnect delay
RECONNECT_DELAY = 5

# Pushover
APP_TOKEN = os.environ["PUSHOVER_APP_TOKEN"]
USER_KEY = os.environ["PUSHOVER_USER_KEY"]

# Binance Futures WebSocket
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
start_time = None
seen_symbols = set()
last_status_time = 0


# ==========================================
# LOG
# ==========================================

def log(*args):
    print(
        datetime.now().strftime("%H:%M:%S"),
        *args,
        flush=True
    )


# ==========================================
# LOAD AND SAVE STATE
# ==========================================

def load_state():

    try:
        with open(STATE_FILE, "r") as f:
            data = json.load(f)

        if isinstance(data, dict):
            return data

    except FileNotFoundError:
        log("STATE FILE NOT FOUND - INITIALIZING")

    except Exception as e:
        log("STATE LOAD ERROR:", str(e))

    return {}


def save_state():

    with state_lock:
        snapshot = previous.copy()

    temp_file = STATE_FILE + ".tmp"

    with open(temp_file, "w") as f:
        json.dump(snapshot, f, indent=2)

    os.replace(temp_file, STATE_FILE)


# ==========================================
# PUSHOVER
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
            raise RuntimeError(
                "Pushover failed: " + str(result)
            )

    log("PUSHOVER SENT:", symbol, direction)


# ==========================================
# FUNDING CHANGE DETECTION
# ==========================================

def check_funding(symbol, rate):

    negative = rate < 0

    with state_lock:

        # First observation
        if symbol not in previous:

            previous[symbol] = negative
            save_state()

            log(
                "INITIALIZED:",
                symbol,
                "NEGATIVE" if negative else "POSITIVE",
                format(rate * 100, ".6f") + "%"
            )

            return

        was_negative = previous[symbol]

        # No change
        if was_negative == negative:
            return

        # Detect direction
        if negative:
            direction = "FUNDING TURNED NEGATIVE!"
        else:
            direction = "FUNDING TURNED POSITIVE!"

        log(
            "FUNDING CHANGED:",
            symbol,
            format(rate * 100, ".6f"),
            "%"
        )

        # Send notification first
        send_alert(symbol, rate, direction)

        # Update only after successful notification
        previous[symbol] = negative

        save_state()


# ==========================================
# WEBSOCKET MESSAGE
# ==========================================

def on_message(socket, message):

    global last_status_time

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

        # Log first successful data per coin
        if symbol not in seen_symbols:

            seen_symbols.add(symbol)

            log(
                "DATA RECEIVED:",
                symbol,
                format(rate * 100, ".6f") + "%"
            )

            log(
                "COINS RECEIVED:",
                len(seen_symbols),
                "/",
                len(SYMBOLS)
            )

        check_funding(symbol, rate)

        # Status every 30 seconds
        now = time.monotonic()

        if now - last_status_time >= 30:

            last_status_time = now

            log(
                "MONITOR ACTIVE:",
                len(seen_symbols),
                "/",
                len(SYMBOLS),
                "COINS"
            )

    except Exception as e:

        log("MESSAGE ERROR:", str(e))


# ==========================================
# WEBSOCKET EVENTS
# ==========================================

def on_open(socket):

    log("CONNECTED TO BINANCE")
    log("REALTIME FUNDING MONITOR ACTIVE")
    log("MONITORING:", len(SYMBOLS), "COINS")


def on_error(socket, error):

    log("WEBSOCKET ERROR:", str(error))


def on_close(socket, code, message):

    log("WEBSOCKET CLOSED:", code, message)


# ==========================================
# STOP MONITOR
# ==========================================

def stop_monitor():

    log("MONITORING TIME FINISHED")

    stop_event.set()

    current_ws = ws

    if current_ws:
        try:
            current_ws.close()
        except Exception as e:
            log("CLOSE ERROR:", str(e))


# ==========================================
# MAIN
# ==========================================

def main():

    global previous
    global ws
    global start_time

    start_time = time.monotonic()

    previous = load_state()

    log("====================================")
    log("BINANCE FUNDING ALERT")
    log("COINS:", len(SYMBOLS))
    log("DURATION:", RUN_SECONDS, "SECONDS")
    log("====================================")

    save_state()

    # Automatic stop after 10 minutes
    timer = threading.Timer(
        RUN_SECONDS,
        stop_monitor
    )

    timer.daemon = True
    timer.start()

    try:

        while not stop_event.is_set():

            elapsed = time.monotonic() - start_time
            remaining = RUN_SECONDS - elapsed

            if remaining <= 0:
                break

            log("CONNECTING TO BINANCE...")

            ws = websocket.WebSocketApp(
                WS_URL,
                on_open=on_open,
                on_message=on_message,
                on_error=on_error,
                on_close=on_close
            )

            try:

                ws.run_forever(
                    ping_interval=20,
                    ping_timeout=10
                )

            except Exception as e:

                log("RUN FOREVER ERROR:", str(e))

            if not stop_event.is_set():

                log(
                    "RECONNECTING IN",
                    RECONNECT_DELAY,
                    "SECONDS..."
                )

                stop_event.wait(RECONNECT_DELAY)

    finally:

        stop_event.set()
        timer.cancel()

        if ws:

            try:
                ws.close()
            except Exception:
                pass

        save_state()

        log("COINS RECEIVED TOTAL:", len(seen_symbols), "/", len(SYMBOLS))
        log("FUNDING STATE SAVED")
        log("MONITOR FINISHED")


# ==========================================
# START
# ==========================================

if __name__ == "__main__":

    try:
        main()

    except Exception as e:

        log("FATAL ERROR:", str(e))
        raise

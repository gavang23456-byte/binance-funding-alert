
import os
import json
import time
import threading
from datetime import datetime
from websocket import WebSocketApp
import requests

# ==============================
# CONFIG
# ==============================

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

PUSHOVER_APP_TOKEN = os.getenv("PUSHOVER_APP_TOKEN")
PUSHOVER_USER_KEY = os.getenv("PUSHOVER_USER_KEY")

WS_URL = (
    "wss://fstream.binance.com/market/stream?streams="
    + "/".join(
        symbol.lower() + "@markPrice@1s"
        for symbol in SYMBOLS
    )
)

# ==============================
# GLOBAL STATE
# ==============================

state_lock = threading.Lock()

previous = {}
seen_symbols = set()
startup_alerted = set()

start_time = time.time()


# ==============================
# LOG
# ==============================

def log(*args):
    timestamp = datetime.now().strftime("%H:%M:%S")
    print(timestamp, *args, flush=True)


# ==============================
# LOAD STATE
# ==============================

def load_state():

    global previous

    if not os.path.exists(STATE_FILE):
        previous = {}
        return

    try:
        with open(STATE_FILE, "r") as f:
            previous = json.load(f)

        log("STATE LOADED:", previous)

    except Exception as e:
        log("STATE LOAD ERROR:", e)
        previous = {}


# ==============================
# SAVE STATE
# ==============================

def save_state():

    try:
        temp_file = STATE_FILE + ".tmp"

        with open(temp_file, "w") as f:
            json.dump(previous, f, indent=4)

        os.replace(temp_file, STATE_FILE)

    except Exception as e:
        log("STATE SAVE ERROR:", e)


# ==============================
# PUSHOVER ALERT
# ==============================

def send_alert(symbol, rate, message):

    if not PUSHOVER_APP_TOKEN or not PUSHOVER_USER_KEY:
        log("PUSHOVER ERROR: Missing environment variables")
        return False

    funding_percent = rate * 100

    title = "BINANCE FUNDING ALERT"

    body = (
        f"{symbol}\n"
        f"Funding Rate: {funding_percent:.6f}%\n"
        f"{message}\n"
        f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    )

    try:
        response = requests.post(
            "https://api.pushover.net/1/messages.json",
            data={
                "token": PUSHOVER_APP_TOKEN,
                "user": PUSHOVER_USER_KEY,
                "title": title,
                "message": body,
                "priority": 1
            },
            timeout=15
        )

        if response.status_code == 200:
            log("PUSHOVER SENT:", symbol, message)
            return True

        log("PUSHOVER FAILED:", response.text)
        return False

    except Exception as e:
        log("PUSHOVER ERROR:", e)
        return False


# ==============================
# CHECK FUNDING
# ==============================

def check_funding(symbol, rate):

    negative = rate < 0

    with state_lock:

        first_observation = symbol not in seen_symbols

        if first_observation:
            seen_symbols.add(symbol)

            # Alert immediately if funding is currently negative.
            if negative:
                if symbol not in startup_alerted:
                    success = send_alert(
                        symbol,
                        rate,
                        "CURRENTLY FUNDING NEGATIVE!"
                    )

                    if success:
                        startup_alerted.add(symbol)

        # First time this symbol is ever recorded.
        if symbol not in previous:

            previous[symbol] = negative
            save_state()

            log(
                "INITIALIZED:",
                symbol,
                "NEGATIVE" if negative else "POSITIVE",
                f"{rate * 100:.6f}%"
            )

            return

        was_negative = previous[symbol]

        # No funding direction change.
        if was_negative == negative:
            return

        # Funding direction changed.
        if negative:
            direction = "FUNDING TURNED NEGATIVE!"
        else:
            direction = "FUNDING TURNED POSITIVE!"

        log(
            "FUNDING CHANGED:",
            symbol,
            f"{rate * 100:.6f}%"
        )

        success = send_alert(symbol, rate, direction)

        if success:
            previous[symbol] = negative
            save_state()


# ==============================
# WEBSOCKET MESSAGE
# ==============================

def on_message(ws, message):

    try:
        packet = json.loads(message)

        data = packet.get("data", packet)

        symbol = data.get("s")
        rate = data.get("r")

        if symbol not in SYMBOLS or rate is None:
            return

        rate = float(rate)

        log(
            "DATA RECEIVED:",
            symbol,
            f"{rate * 100:.6f}%"
        )

        check_funding(symbol, rate)

        if len(seen_symbols) == len(SYMBOLS):
            log(
                "COINS RECEIVED:",
                len(seen_symbols),
                "/",
                len(SYMBOLS)
            )

    except Exception as e:
        log("MESSAGE ERROR:", e)


# ==============================
# WEBSOCKET EVENTS
# ==============================

def on_open(ws):

    log("CONNECTED TO BINANCE")
    log("REALTIME FUNDING MONITOR ACTIVE")
    log("MONITORING:", len(SYMBOLS), "COINS")


def on_error(ws, error):

    log("WEBSOCKET ERROR:", error)


def on_close(ws, close_status_code, close_msg):

    log(
        "WEBSOCKET CLOSED:",
        close_status_code,
        close_msg
    )


# ==============================
# MAIN
# ==============================

def main():

    load_state()

    log("====================================")
    log("BINANCE FUNDING ALERT")
    log("COINS:", len(SYMBOLS))
    log("DURATION:", RUN_SECONDS, "SECONDS")
    log("====================================")

    log("CONNECTING TO BINANCE...")

    ws = WebSocketApp(
        WS_URL,
        on_open=on_open,
        on_message=on_message,
        on_error=on_error,
        on_close=on_close
    )

    timer = threading.Timer(
        RUN_SECONDS,
        lambda: (
            log("10 MINUTES COMPLETED - STOPPING"),
            ws.close()
        )
    )

    timer.daemon = True
    timer.start()

    try:
        ws.run_forever(
            ping_interval=20,
            ping_timeout=10
        )

    except Exception as e:
        log("MAIN ERROR:", e)

    finally:
        timer.cancel()
        save_state()
        log("MONITOR STOPPED")


if __name__ == "__main__":
    main()

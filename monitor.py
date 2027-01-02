
import os
import json
import time
import threading
from datetime import datetime

import requests
from websocket import WebSocketApp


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
    "VANAUSDT",
    "DYMUSDT"
]

STATE_FILE = "funding_state.json"
RUN_SECONDS = 600

# Funding -0.01%
# Binance rate decimal: -0.0001 = -0.01%
DEEP_NEGATIVE_THRESHOLD = -0.0001

PUSHOVER_APP_TOKEN = os.getenv("PUSHOVER_APP_TOKEN")
PUSHOVER_USER_KEY = os.getenv("PUSHOVER_USER_KEY")

WS_URL = (
    "wss://fstream.binance.com/market/stream?streams="
    + "/".join(
        symbol.lower() + "@markPrice@1s"
        for symbol in SYMBOLS
    )
)


# =====================================
# GLOBAL
# =====================================

state_lock = threading.Lock()
previous = {}


# =====================================
# LOG
# =====================================

def log(*args):
    timestamp = datetime.now().strftime("%H:%M:%S")
    print(timestamp, *args, flush=True)


# =====================================
# LOAD STATE
# =====================================

def load_state():

    global previous

    if not os.path.exists(STATE_FILE):
        previous = {}
        log("NO PREVIOUS STATE")
        return

    try:
        with open(STATE_FILE, "r") as f:
            old_state = json.load(f)

        previous = {}

        for symbol, value in old_state.items():

            # Support old state format
            if isinstance(value, bool):
                previous[symbol] = {
                    "negative": value,
                    "first_alerted": value,
                    "deep_alerted": False
                }

            elif isinstance(value, dict):
                previous[symbol] = {
                    "negative": bool(value.get("negative", False)),
                    "first_alerted": bool(
                        value.get("first_alerted", False)
                    ),
                    "deep_alerted": bool(
                        value.get("deep_alerted", False)
                    )
                }

        log("STATE LOADED")

    except Exception as e:
        log("STATE LOAD ERROR:", e)
        previous = {}


# =====================================
# SAVE STATE
# =====================================

def save_state():

    try:
        temp_file = STATE_FILE + ".tmp"

        with open(temp_file, "w") as f:
            json.dump(previous, f, indent=4)

        os.replace(temp_file, STATE_FILE)

    except Exception as e:
        log("STATE SAVE ERROR:", e)


# =====================================
# PUSHOVER
# =====================================

def send_alert(symbol, rate, message):

    if not PUSHOVER_APP_TOKEN or not PUSHOVER_USER_KEY:
        log("PUSHOVER ERROR: Missing credentials")
        return False

    body = (
        f"Coin: {symbol}\n"
        f"Funding: {rate * 100:.6f}%\n"
        f"{message}\n"
        f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    )

    try:
        response = requests.post(
            "https://api.pushover.net/1/messages.json",
            data={
                "token": PUSHOVER_APP_TOKEN,
                "user": PUSHOVER_USER_KEY,
                "title": "BINANCE FUNDING ALERT",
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


# =====================================
# CHECK FUNDING
# =====================================

def check_funding(symbol, rate):

    negative = rate < 0

    with state_lock:

        # Initialize new coin
        if symbol not in previous:

            previous[symbol] = {
                "negative": False,
                "first_alerted": False,
                "deep_alerted": False
            }

        state = previous[symbol]

        # ---------------------------------
        # POSITIVE -> NEGATIVE
        # ---------------------------------

        if negative and not state["negative"]:

            log(
                "FUNDING TURNED NEGATIVE:",
                symbol,
                f"{rate * 100:.6f}%"
            )

            success = send_alert(
                symbol,
                rate,
                "FIRST ALERT: FUNDING TURNED NEGATIVE!"
            )

            if success:
                state["negative"] = True
                state["first_alerted"] = True
                state["deep_alerted"] = False
                save_state()

            return

        # ---------------------------------
        # NEGATIVE -> DEEP NEGATIVE
        # ---------------------------------

        if negative and state["negative"]:

            if (
                rate <= DEEP_NEGATIVE_THRESHOLD
                and not state["deep_alerted"]
            ):

                log(
                    "DEEP NEGATIVE FUNDING:",
                    symbol,
                    f"{rate * 100:.6f}%"
                )

                success = send_alert(
                    symbol,
                    rate,
                    "SECOND ALERT: FUNDING REACHED -0.01% OR LOWER!"
                )

                if success:
                    state["deep_alerted"] = True
                    save_state()

            return

        # ---------------------------------
        # NEGATIVE -> POSITIVE
        # ---------------------------------

        if not negative and state["negative"]:

            log(
                "FUNDING TURNED POSITIVE:",
                symbol,
                f"{rate * 100:.6f}%"
            )

            success = send_alert(
                symbol,
                rate,
                "FUNDING IS POSITIVE AGAIN!"
            )

            if success:
                state["negative"] = False
                state["first_alerted"] = False
                state["deep_alerted"] = False
                save_state()

            return


# =====================================
# WEBSOCKET
# =====================================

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
            "DATA:",
            symbol,
            f"{rate * 100:.6f}%"
        )

        check_funding(symbol, rate)

    except Exception as e:
        log("MESSAGE ERROR:", e)


def on_open(ws):

    log("CONNECTED TO BINANCE")
    log("REALTIME FUNDING MONITOR ACTIVE")
    log("MONITORING:", len(SYMBOLS), "COINS")


def on_error(ws, error):

    log("WEBSOCKET ERROR:", error)


def on_close(ws, close_status_code, close_msg):

    log("WEBSOCKET CLOSED:", close_status_code, close_msg)


# =====================================
# MAIN
# =====================================

def main():

    load_state()

    log("====================================")
    log("BINANCE FUNDING ALERT")
    log("COINS:", len(SYMBOLS))
    log("DURATION:", RUN_SECONDS, "SECONDS")
    log("DEEP NEGATIVE ALERT: -0.01%")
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

import os
import json
import urllib.request
import urllib.parse

API_BASE = "https://api.coinalyze.net/v1"

def api_get(endpoint):
    url = API_BASE + endpoint
    request = urllib.request.Request(
        url,
        headers={"api_key": os.environ["COINALYZE_API_KEY"]}
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode())


def main():
    print("Connecting to Coinalyze...")

    markets = api_get("/future-markets")

    if not isinstance(markets, list):
        print("INVALID RESPONSE:")
        print(json.dumps(markets, indent=2))
        return

    print("TOTAL MARKETS:", len(markets))
    print("SAMPLE MARKETS:")

    for market in markets[:15]:
        print(json.dumps(market, indent=2))

    print("\nBINANCE MARKETS:")

    count = 0

    for market in markets:
        exchange = str(market.get("exchange", "")).lower()

        if "binance" in exchange:
            print(json.dumps(market, indent=2))
            count += 1

            if count >= 15:
                break

    print("\nBINANCE SAMPLE COUNT:", count)
    print("DIAGNOSTIC COMPLETE")


if __name__ == "__main__":
    main()

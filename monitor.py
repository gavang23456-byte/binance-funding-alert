{"symbols": ",".join(api_symbols)}
    )

    if not isinstance(data, list):
        raise RuntimeError("Funding rate response invalid")

    rates = {}

    reverse_map = {
        api_symbol: target
        for target, api_symbol in market_symbols.items()
    }

    for item in data:
        api_symbol = item.get("symbol")

        if api_symbol in reverse_map:
            target = reverse_map[api_symbol]
            rates[target] = float(item["value"])

    print("FOUND:", list(rates.keys()))

    current = previous.copy()

    for symbol in SYMBOLS:
        if symbol not in market_symbols:
            print("UNSUPPORTED:", symbol)
            continue

        if symbol not in rates:
            print("MISSING DATA:", symbol)
            continue

        rate = rates[symbol]
        negative = rate < 0

        print(
            datetime.now(timezone.utc).isoformat(),
            symbol,
            f"{rate * 100:.6f}%"
        )

        if negative and previous.get(symbol) is not True:
            send_alert(symbol, rate)

        current[symbol] = negative

    if not rates:
        raise RuntimeError("No funding rates returned")

    with open(STATE_FILE, "w") as file:
        json.dump(current, file, indent=2)

    print(
        "SUCCESS - Checked",
        len(rates),
        "of",
        len(SYMBOLS)
    )


if __name__ == "__main__":
    main()

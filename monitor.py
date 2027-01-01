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

    print("SUCCESS - Checked", len(rates), "of", len(SYMBOLS))


if __name__ == "__main__":
    main()

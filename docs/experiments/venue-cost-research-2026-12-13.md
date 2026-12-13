# Venue cost research: crypto venues vs Alpaca, and a retail FX track (2026-12-13)

- What changed: nothing in the rules, config or code. Research only.
- Why: the owner said Alpaca's 0.50% (taker round trip) blocks eligible crypto trades, and asked whether an FX track is plausible.
- Run: 13 Haiku research agents with separate source lists; 3 live order-book snapshots of Coinbase, Kraken, Gemini, Bitstamp and Binance.US (public endpoints, 6 coins, $25-$2,000 sizes); one Alpaca quote read. No order sent, no key used.
- Result: `research/raw/51-crypto-venues-and-fx.md`. Alpaca is the 4th cheapest of 14 US venues by posted fee. Binance.US and Bullish US are cheaper (about 5 bps taker round trip on BTC vs about 53 on Alpaca); Binance.US blocks 16 states. FX: legal through 4 US dealers, leveraged; edge not shown; hourly backtest not run (no reachable data source).
- Crypto ledger check: 47 records, all plumbing tests, no real setup refused for cost, so "eligible trades killed" could not be counted. Cost in R at a 0.5% stop is used instead.
- Holdout: untouched.
- Owner calls queued: `docs/QUESTIONS.md` Q-VEN-1, Q-FX-1.

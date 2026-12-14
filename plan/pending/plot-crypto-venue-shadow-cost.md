---
date: 2026-12-13
---

## Add plan/37-crypto-day-trading-paper-stage.md
~~~ acceptance
- **A?venue-spread** A Binance.US spread sampler records what a second venue would charge to cross its book (ADR-0065, Accepted 2026-12-13). `scripts/crypto_venue_spread.py sample` reads Binance.US's public order book (`https://api.binance.us/api/v3/depth`, no key, no account) for each coin the crypto trader's scan lists that Binance.US quotes in USD, and appends one line per coin to `results/cryptotrade/venue/<UTC DATE>.jsonl`: time, venue, symbol, mid, half-spread in bps, and the buy and sell slippage from mid in bps for $25, $100, $500 and $2,000 (null where the book is too thin). A coin Binance.US does not list is recorded as `not_listed`, never an error. `config/costs.yaml` gains a `crypto_shadow_venues:` section with `binance_us: {fee_taker_bps: 2, fee_maker_bps: 0}` and its SOURCE line (`https://www.binance.us/fees`, read 2026-12-13, confidence 80); no existing key changes. The script imports no order path, reads no key and writes no ledger record. Tests show the book arithmetic on a fixed book, the thin-book null, the not-listed line, a network failure that writes nothing and exits non-zero, and that the existing crypto cost keys load unchanged.
- **A?venue-cost** Every crypto paper trade and every passed-over candidate is reported at two costs, Alpaca's and Binance.US's, record-only (ADR-0065). The day's analytics (`scripts/crypto_analytics.py`) gain a `venue_cost` block: for each trade, its result after Alpaca's costs (as today) and the same trade after Binance.US's taker fee on both legs plus the half-spread of the Binance.US sample nearest the entry and nearest the exit, within 30 minutes; for each passed-over candidate, the same two figures for its hypothetical result; and the day's totals for both. With no sample within 30 minutes, the Binance.US figure is fee-only and marked `no_spread_sample`. The weekly page shows the two totals per day. Orders, sizing, stops, targets, limits, refusals and the ledger read only Alpaca's costs, unchanged. Tests show both figures on a fixed day, the fee-only fallback, a day with no venue file, and that no rule, limit or sizing input reads `crypto_shadow_venues`.
~~~
~~~ chunks
- [ ] **37.?venue-spread** A Binance.US spread sampler and the second venue's fees in the costs file, record-only · S · closes A?venue-spread · needs —
  - New `scripts/crypto_venue_spread.py`, `engine/cryptotrade/venue.py`, `config/costs.yaml` (new section only), their tests. Prototype: the order-book pull of `research/raw/51-crypto-venues-and-fx.md` section 3.
- [ ] **37.?venue-cost** The day's analytics and the weekly page show each trade and each passed-over candidate at Alpaca's cost and at Binance.US's · M · closes A?venue-cost · needs 37.?venue-spread
  - `scripts/crypto_analytics.py`, `scripts/weekly/coin_track.py`, `.claude/skills/crypto-trader/SKILL.md` (run `sample` at session start and every 30 minutes), their tests.
~~~
~~~ questions
- **Add Bullish US as a third cost column?** Default: no, until its Pennsylvania availability and its public order book are checked (`research/raw/51-crypto-venues-and-fx.md` section 6, not checked).
- **When does the shadow cost become a venue decision?** Default: after 30 paper fills, the weekly review shows the two totals and the owner decides; the real-money venue stays with the real-money broker ADR (Q-VEN-1).
~~~

## Decisions
- **D?venue-cost-own-section** · 2026-12-13 · (proposed) The second venue's fees live in a new `crypto_shadow_venues:` section of `config/costs.yaml`, never in the `crypto:` section. *Why:* SimBroker, sizing and refusals read `crypto:`; a separate section cannot change a real figure by accident (ADR-0065 item 2). Confidence 85.
- **D?venue-cost-nearest-sample** · 2026-12-13 · (proposed) A trade's Binance.US spread is the sample nearest its entry and its exit within 30 minutes; outside that, fee-only and marked. *Why:* spreads move through the day (`research/raw/51` measured one quiet hour only); a stale sample would flatter or punish the venue. Confidence 70.

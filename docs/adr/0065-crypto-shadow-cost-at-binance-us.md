# ADR-0065: The crypto paper track reports every trade at two costs, Alpaca's and Binance.US's, and changes no rule

- Status: Accepted (owner, chat, 2026-12-13: "yes to both"; proposed the same day on the answer "Shadow both")
- Date: 2026-12-13
- Decided by: owner

## Context

The owner, 2026-12-13: Alpaca's 0.50% a trade "is killing tons of eligible trades". Research the same day
(`research/raw/51-crypto-venues-and-fx.md`) found:

- Alpaca tier 1 is 0.25% taker / 0.15% maker a side; 0.50% is a taker round trip (`config/costs.yaml`, confidence 90).
- Of 14 US venues, only Bullish US, Binance.US and possibly Crypto.com charge less. Binance.US: 0.02% taker / 0% maker (confidence 80).
- Alpaca's spreads on alts are wider than its fee (AVAX 61 bps, DOGE 33 bps; one quiet hour, confidence 60 on the pattern).
- The owner lives in Pennsylvania. Binance.US does not list PA as blocked (confidence 80).
- The crypto ledger has no real setup yet (47 plumbing records), so the number of trades the fee blocks is unknown.

Asked what the paper track should do, the owner chose "Shadow both" over switching the paper fee, staying on Alpaca
with limit orders, or checking Bullish US first.

## Decision

1. Every crypto paper trade and every candidate the trader turned down for cost is reported at two costs: Alpaca's
   (today's `config/costs.yaml` crypto section) and Binance.US's (0.02% taker, 0% maker, plus a measured Binance.US spread).
2. Orders, sizing, stops, the pot and all limits keep Alpaca's costs. Nothing the trader does changes.
3. No real-money venue is chosen here. That stays with the real-money broker ADR (CHARTER.md).

## Options considered

- Switch the paper fee to Binance.US: rejected for now; Alpaca paper fills would no longer match the costs charged.
- Stay on Alpaca with limit orders and BTC/ETH/SOL only: not chosen; it can still follow from the shadow numbers.
- Check Bullish US first: not chosen; Bullish can be added as a third cost column later.

## Evidence

- `research/raw/51-crypto-venues-and-fx.md` sections 2-4 and 6. Fee pages for Binance.US were fetched (confidence 80);
  spreads come from 3 snapshots in one Sunday hour (weak; re-measure on weekdays).
- `research/raw/12-crypto-exchanges.md` (Kraken, Coinbase), `research/raw/01-robinhood-crypto-api.md`, `research/raw/11-public-webull-tastytrade.md`.

## Consequences

- After about 30 fills the owner can see how much P&L and how many extra trades the venue is worth, before any money moves.
- Costs: a Binance.US spread sampler (public order book, no key) and a second cost column in the crypto report.
- Binance.US's counterparty and regulatory risk is not weighed here; it matters only for the real-money venue.

## What would change this

- Binance.US blocks Pennsylvania, changes its fees, or loses USD banking.
- Weekday spread samples erase the gap.
- The shadow numbers show the fee blocks no trades that matter.

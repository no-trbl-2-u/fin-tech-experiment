# ADR-0029: QQQ, IWM, IEF, BTC and ETH may each be 100% of the account

- Status: Accepted (owner, 2026-12-06)
- Date: 2026-12-04
- Decided by: owner

## Context

Experiment 0009 (QQQ, IWM) made no trades: the 25% per-position cap (ADR-0017) exempted only SPY, VOO, VTI and IVV, so every 100% buy was refused. The same cap would block the other check-in 1 directions (ADR-0028): IEF for "bonds when out", and BTC/ETH.

## Decision

Owner's answer, 2026-12-04: "Exempt all five". QQQ, IWM and IEF join `index_etf_symbols` (us_equity only). BTC/USD and ETH/USD go in a new `crypto_exempt_symbols` list (crypto only). Each may be up to 100% of equity. All other symbols keep the 25% cap.

## Options considered

- Exempt QQQ, IWM, IEF only: not chosen.
- Exempt all five: chosen.
- Keep 25% and test at 25%: not chosen.
- A per-symbol cap dial (25/50/100): not chosen now; the lists are a dashboard knob instead.

## Evidence

- `docs/experiments/0009-etf-trend-grid.md`: the refusals.
- `data/verified/btc_usd_daily.csv`, `eth_usd_daily.csv`: daily moves up to about 28% in one day (ETH, 2021-05-19). Confidence 90 (single source, sanity-checked).
- Claude did not recommend an option (interview rule 12, risk limit).

## Consequences

- Grids can test 100% QQQ, IWM, IEF, BTC or ETH. A 100% crypto position can lose a large share of the account in days; the daily loss stop (ADR-0017) and the $2,000 permanent stop (ADR-0005) still apply.
- The exemption is per asset class: "SPY" as crypto or "BTC/USD" as us_equity gets no exemption.

## What would change this

A paper or backtest drawdown the owner finds too large, or a later ADR on crypto sizing.

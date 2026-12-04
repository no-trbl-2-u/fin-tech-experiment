# Experiment 0012: BTC and ETH, buy-and-hold and weekly trend

- id: 0012
- date written: 2026-12-04 (before the run)
- status: shakedown (the owner may promote it to `counts` at check-in 2; only the owner decides `counts`)
- grid size: 4
- attempt count so far: 137 (133 before, plus these 4). Check-in 2: 46 + 4 = 50 of 50 (cap reached).

## Hypothesis

BTC or ETH, held or run through the weekly 26 trend rule, meets the gate against SPY over the crypto tuning window. Owner chose "crypto" at check-in 1 (ADR-0028).

## Metric

Same gate. Crypto trades every day; its equity curve is compared with SPY buy-and-hold on SPY session dates only. Crypto costs from `config/costs.yaml` (fee SOURCE, spread and slippage ASSUMPTION). 100% position allowed (ADR-0029).

## Pass/fail numbers

`CHARTER.md` s1, ADR-0019: total return >= SPY's AND max drawdown <= 0.75 x SPY's at cost multiplier 1. Pass if any of the 4 meets both. Tuning-window only.

Disclosure: the tuning window is short, 2021-01-01 to 2024-12-02 (Alpaca's crypto history starts 2021), and covers one crypto boom, one crash and a recovery. A pass here is weak evidence.

## Data window

`data/verified/btc_usd_daily.csv`, `eth_usd_daily.csv` (single source, sanity-checked), SPY benchmark. Spec `docs/checkins/2026-12-04i-grid.yaml`. Capital $2,000.

## Result

Filled in after the run. Leave empty before.

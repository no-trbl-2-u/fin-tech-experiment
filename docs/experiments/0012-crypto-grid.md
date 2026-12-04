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

- Date run: 2026-12-04
- Command: `python3 scripts/run_grid.py --spec docs/checkins/2026-12-04i-grid.yaml --experiment 0012 --out results/grid-0012.json`
- Numbers (cost multiplier 1; compared on SPY sessions 2021-01-04 to 2024-12-02; SPY over that window: return 72.64%, max drawdown 24.50%; 0 refusals):

| Setting | Return | CAGR | Max drawdown | Drawdown ratio | After tax (24%) | Fills | Gate | MC gate pass |
|---|---|---|---|---|---|---|---|---|
| BTC buy and hold | 198.35% | 32.26% | 76.51% | 3.123 | 198.35% | 1 | fail (drawdown) | 0.0% |
| BTC weekly 26 | 114.50% | 21.55% | 38.96% | 1.591 | 101.27% | 15 | fail (drawdown) | 0.4% |
| ETH buy and hold | 248.58% | 37.63% | 78.39% | 3.200 | 248.58% | 1 | fail (drawdown) | 0.0% |
| ETH weekly 26 | 57.62% | 12.34% | 59.28% | 2.420 | 48.38% | 15 | fail | 0.1% |

- Pass or fail: **Fail.** Every setting beat or matched SPY on return except ETH weekly 26, but every drawdown was 1.6x to 3.2x SPY's (limit 0.75x).
- Notes:
  - Buy-and-hold crypto fell 76-78% peak to trough inside the window.
  - The weekly rule halved BTC's drawdown but not enough.
  - Short window (about 4 years); weak evidence either way.
  - Attempt count now 137. Check-in 2 cap (50) reached.

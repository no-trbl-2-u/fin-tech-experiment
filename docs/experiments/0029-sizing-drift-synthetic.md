# Experiment 0029: drift between the paper run's fixed $2,000 sizing and the simulator's compounding slice (synthetic bars)

- id: 0029
- date written: 2026-12-09
- status: shakedown (a measurement on made-up bars; nothing is scored against a gate)
- attempt count so far: 165 (unchanged). No asset-and-strategy pair is tried on real prices: the bars are seeded noise, so this adds no attempt and uses no holdout.
- chunk: plan 25, chunk 25.3 (finding P4-A). Nothing adopted; the paper run trades exactly what it did.

## Hypothesis

Fixed $2,000 sizing (ADR-0024: every day, gains sold back and losses topped up from the account) and the simulator's compounding slice (a $2,000 start that grows and shrinks, orders only when the target changes) trade very differently, and that difference is large enough in dollars, order days and drawdown to matter for the owner's question 6. It would be wrong if the two sides traded about the same on both sets of paths.

## Metric

`python3 scripts/sizing_drift.py --seed 1` (defaults: 20 paths of 250 scored days, 250 unscored warmup days). Per rule and per side, means over the 20 paths: days with an order, dollars traded (sum of fill quantity x fill price), final slice value, maximum drawdown of the slice's value, and the gap in maximum drawdown (fixed minus compounding, percentage points).

- fixed: `weights_to_orders(targets, held, 2000, ...)` every day, fills at the next open on a $100,000 account; slice value = 2000 + the account's profit and loss (the definition `engine/slice.py` uses).
- compounding: `engine.backtest.run` with a `SimBroker` that starts at $2,000.
- Both with `config/costs.yaml` (0.5 bps half spread, 1 bp slippage, $0 commission), the 0.5% sizing buffer and limits opened (the governor is not what is measured).
- Rules: buy-and-hold, and the 10-month trend (`TrendSMA`, months 10).
- Sets: "base" (drift 0.03% a day, volatility 1% a day) and "crash" (the same with three one-day falls of 30% inside the scored days).

## Pass/fail numbers

None: a measurement. Source: "none yet, shakedown". The numbers go to the owner with question 6.

## Data window

- Data file and source: none. Seeded synthetic daily bars (`random.Random`, seed 1), dates made up from 2020-01-01, weekdays only. No file under `data/` is read.
- Tuning window: not applicable. Holdout: not touched and not named.
- Limits file and costs file: `config/limits.yaml` (caps opened in memory by the script), `config/costs.yaml`.

## Result

- Date run: 2026-12-09
- Command: `python3 scripts/sizing_drift.py --seed 1` (a second run printed the same text)
- Numbers (means over 20 paths):

| set | rule | sizing | days with an order | dollars traded | final slice value | max drawdown | drawdown gap |
|---|---|---|---:|---:|---:|---:|---:|
| base | buyhold | fixed | 239.45 | 5950.92 | 2162.02 | 14.42% | -0.08 pp |
| base | buyhold | compounding | 1.00 | 1990.05 | 2168.31 | 14.49% | |
| base | trend10 | fixed | 139.45 | 8859.30 | 2024.10 | 12.77% | +0.06 pp |
| base | trend10 | compounding | 3.30 | 6252.13 | 2025.32 | 12.70% | |
| crash | buyhold | fixed | 238.65 | 7684.61 | 409.11 | 86.17% | +20.24 pp |
| crash | buyhold | compounding | 1.00 | 1990.05 | 768.64 | 65.93% | |
| crash | trend10 | fixed | 43.70 | 4607.38 | 1563.96 | 26.04% | +1.15 pp |
| crash | trend10 | compounding | 1.75 | 3028.51 | 1579.96 | 24.88% | |

- Pass or fail: not applicable.
- Notes:
  - On ordinary paths the final value and drawdown are close (fixed is a little lower for buy-and-hold, +/-0.1 pp of drawdown). The difference is in the trading: buy-and-hold orders on about 239 of 250 days under fixed sizing against 1 under compounding, and about 3x the dollars traded ($5,951 against $1,990). Many of those orders are small trims and top-ups; orders under $1 are skipped, as the paper run skips them.
  - After large falls, topping the slice back up to $2,000 buys more into the fall: buy-and-hold ends at $409 against $768 and its drawdown is 20 points deeper. The 10-month trend is mostly out by then and the gap is about 1 point.
  - Fixed sizing tops up from a $100,000 account, so the loss beyond $2,000 comes out of the account, not the slice; the table shows it as a slice value below the compounding one.
  - These are made-up paths with a stated drift and volatility. They show the size of the difference between two sizing rules, not how either does on real prices.
  - The paper run's sizing is pinned in `tests/test_daily_paper_run.py` (`test_pin_sizing_*`).

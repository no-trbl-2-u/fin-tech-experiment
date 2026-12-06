# Experiment 0002: shakedown, 10-month moving-average trend rule on SPY (Faber)

- id: 0002
- date written: 2026-12-03
- status: shakedown
- attempt count so far: 2 (this one included)

## Hypothesis

On SPY 2016-2026 the 10-month trend rule has a smaller max drawdown than SPY buy-and-hold.

## Metric

Total return, CAGR and max drawdown of the strategy and of SPY buy-and-hold over the same dates, after placeholder costs (`config/costs.yaml`). Pre-tax.

## Pass/fail numbers

None. Shakedown: this run tests the plumbing and counts for no gate (ADR-0008). Gate numbers come from the charter (Q9).

## Data window

- Data file and source: `data/raw/spy_daily.csv`, SPY 1Day bars, adjustment "all", SIP feed, via the Alpaca connector. **Unverified:** rows 2017-2026 were transcribed by an agent from tool output, not saved mechanically. Two transcription errors were found and fixed; others may remain.
- Tuning window: 2016-01-04 to 2026-12-02 (whole file; no tuning done)
- Holdout window: none (shakedown)
- Limits file: `config/limits.shakedown.yaml` (position and order caps raised; not owner numbers). Costs file: `config/costs.yaml` (placeholders).
- Starting capital: $2,000 (ADR-0005).

## Result

- Date run: 2026-12-03
- Command: `python3 scripts/run_backtest.py --csv data/raw/spy_daily.csv --strategy trend --start 2016-01-04 --end 2026-12-02 --out results/0002-trend.json --limits config/limits.shakedown.yaml --experiment 0002`
- Numbers (strategy / SPY benchmark): total return 111.07% / 332.89%; CAGR 7.09% / 14.37%; max drawdown 24.05% / 33.79%; volatility 11.45% / 17.56%; end equity $4,221 / $8,658. 21 fills, 0 refusals. Realised P&L $2,116; estimated tax $508 at a placeholder 24%, not deducted.
- Pass or fail: hypothesis met (drawdown smaller by 9.75 points). Under ADR-0007's gate it would fail on return (7.29 points a year behind). Shakedown: counts for nothing.
- Notes: includes the same whole-share idle-cash drag as 0001. One window, one parameter, no tuning. Data unverified.

## Holdout exposure (2026-12-06)

ADR-0039: the result file `results/0002-trend.json` spans 2016-01-04 to 2026-12-02, which includes the sealed holdout (2024-12-03 to 2026-12-02). Do not use this run as evidence. The holdout-period numbers in the file were not opened. The holdout stays valid for other finalists; SPY buy-and-hold and SPY 10-month trend are exposed.

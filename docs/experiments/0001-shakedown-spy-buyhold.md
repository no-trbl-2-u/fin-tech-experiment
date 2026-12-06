# Experiment 0001: shakedown, Buy and hold SPY

- id: 0001
- date written: 2026-12-03
- status: shakedown
- attempt count so far: 1 (this one included)

## Hypothesis

The engine reproduces SPY buy-and-hold: its return is within 1 percentage point of the frictionless benchmark over the same dates (only costs differ).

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
- Command: `python3 scripts/run_backtest.py --csv data/raw/spy_daily.csv --strategy buyhold --start 2016-01-04 --end 2026-12-02 --out results/0001-buyhold.json --limits config/limits.shakedown.yaml --experiment 0001`
- Numbers (strategy / SPY benchmark): total return 312.30% / 332.89%; CAGR 13.86% / 14.37%; max drawdown 32.65% / 33.79%; end equity $8,246 / $8,658. 1 fill, 0 refusals.
- Pass or fail: on CAGR, within 1 point (-0.51). On total return, not within 1 point (-20.59). The hypothesis did not say which; recorded as not met, wording at fault.
- Notes: the gap is mostly idle cash. The engine buys whole shares only, so about 10% of the $2,000 stayed uninvested at the 2016 price, plus next-open fill and costs. Plumbing finding: use fractional shares (Alpaca supports them from $1) or say so in the benchmark. Data unverified (see Data window).

## Holdout exposure (2026-12-06)

ADR-0039: the result file `results/0001-buyhold.json` spans 2016-01-04 to 2026-12-02, which includes the sealed holdout (2024-12-03 to 2026-12-02). Do not use this run as evidence. The holdout-period numbers in the file were not opened. The holdout stays valid for other finalists; SPY buy-and-hold and SPY 10-month trend are exposed.

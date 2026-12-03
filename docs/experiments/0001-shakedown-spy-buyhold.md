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

Filled in after the run. Leave empty before.

- Date run:
- Command:
- Numbers:
- Pass or fail:
- Notes:

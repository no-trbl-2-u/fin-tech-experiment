# Experiment 0008: SPY weekly trend-rule grid

- id: 0008
- date written: 2026-12-04 (before the run)
- status: counts if the owner confirms at check-in 2; until then, pending owner (only the owner decides `counts`)
- grid size: 24
- attempt count so far: 111 (87 before, plus these 24)

## Hypothesis

On SPY over the tuning window, at least one weekly trend setting (4, 8, 13, 20, 26, 40 or 52 completed week-end closes) meets the gate at cost multiplier 1. Owner chose "weekly signals" at check-in 1 (ADR-0028).

## Metric

Same as 0006, with `trend_weekly` in place of the monthly rule: hold SPY when the last completed week-end close is above the average of the last N week-end closes, else cash. Trades at the next open. Also reported, not judged: Monte Carlo gate-pass rate (1,000 seeded paired block-bootstrap paths, 21-day blocks).

## Pass/fail numbers

Same as 0003 (`CHARTER.md` s1, ADR-0019): total return >= SPY's AND max drawdown <= 0.75 x SPY's. Pass if any weekly combination at cost multiplier 1 meets both. Tuning-window only. The Monte Carlo rate does not change pass/fail.

## Data window

Same as 0006: `data/verified/spy_daily.csv` (spot-checked; full compare pending), tuning 2016-01-04 to 2024-12-02, holdout 2024-12-03 to 2026-12-02 untouched. Spec: `docs/checkins/2026-12-04e-grid.yaml`. Limits `config/limits.yaml`, costs `config/costs.yaml`, capital $2,000.

## Result

Filled in after the run. Leave empty before.

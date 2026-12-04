# Experiment 0005: SPY trend-rule grid, re-run with the order cap as 100% of equity

- id: 0005
- date written: 2026-12-04 (before the run)
- status: counts (same design the owner marked "counts" for 0003; the owner chose the limit fix that this re-run tests)
- grid size: 21
- attempt count so far: 65 (0001, 0002, 0003, 0004, plus these 21)

## Hypothesis

Same as 0003: on SPY over the tuning window, at least one trend-rule setting (3, 4, 6, 8, 10 or 12 months) meets the gate at cost multiplier 1.

## Metric

Same as 0003. Changes from 0003: reducing sells exempt from the order cap, and the buy cap is 100% of current equity (`max_order_pct: 100`, ADR-0027, owner choices 2026-12-04).

## Pass/fail numbers

Same as 0003 (`CHARTER.md` s1, ADR-0019): total return >= SPY's AND max drawdown <= 0.75 x SPY's. Pass if any trend combination at cost multiplier 1 meets both. Tuning-window only.

## Data window

Same as 0003: `data/verified/spy_daily.csv` (spot-checked; full compare pending), tuning 2016-01-04 to 2024-12-02, holdout 2024-12-03 to 2026-12-02 untouched. Same holdout disclosure as 0003. Spec: `docs/checkins/2026-12-04c-grid.yaml`. Limits `config/limits.yaml` (ADR-0017, ADR-0027), costs `config/costs.yaml`, capital $2,000.

## Result

Filled in after the run. Leave empty before.

- Date run:
- Command:
- Numbers:
- Pass or fail:
- Notes:

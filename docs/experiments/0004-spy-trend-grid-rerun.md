# Experiment 0004: SPY trend-rule grid, re-run with exits never blocked by order size

- id: 0004
- date written: 2026-12-04 (before the run)
- status: counts (same design the owner marked "counts" for 0003; the owner chose the limit fix that this re-run tests)
- grid size: 21
- attempt count so far: 44 (0001, 0002, 0003's 21, plus these 21)

## Hypothesis

Same as 0003: on SPY over the tuning window, at least one trend-rule setting (3, 4, 6, 8, 10 or 12 months) meets the gate at cost multiplier 1.

## Metric

Same as 0003. Only change: the governor no longer applies `max_order_usd` to sells that reduce a position (ADR-0027 follow-up, owner's choice 2026-12-04).

## Pass/fail numbers

Same as 0003 (`CHARTER.md` s1, ADR-0019): total return >= SPY's AND max drawdown <= 0.75 x SPY's. Pass if any trend combination at cost multiplier 1 meets both. Tuning-window only.

## Data window

Same as 0003: `data/verified/spy_daily.csv` (spot-checked; full compare pending), tuning 2016-01-04 to 2024-12-02, holdout 2024-12-03 to 2026-12-02 untouched. Same holdout disclosure as 0003. Spec: `docs/checkins/2026-12-04b-grid.yaml`. Limits `config/limits.yaml` (ADR-0017, ADR-0027), costs `config/costs.yaml`, capital $2,000.

## Result

Filled in after the run. Leave empty before.

- Date run:
- Command:
- Numbers:
- Pass or fail:
- Notes:

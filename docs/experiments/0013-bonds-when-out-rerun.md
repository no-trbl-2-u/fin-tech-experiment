# Experiment 0013: bonds when out, clean re-run of 0011

- id: 0013
- date written: 2026-12-04 (before the run)
- status: shakedown (the owner may promote it to `counts`; only the owner decides `counts`)
- grid size: 6
- attempt count so far: 143 (137 before, plus these 6). Owner's choice 2026-12-04: these 6 count toward check-in 3's cap of 50 (check-in 3: 6 of 50).

## Hypothesis

Same as 0011: holding IEF instead of cash when the trend rule is out meets the gate on SPY or QQQ.

## Metric

Same as 0011. Only change: switch-day buys are cut to the cash left after the sells (`engine/backtest.py` `run_multi`), so no buy is refused for exceeding 100% of equity after a gap.

## Pass/fail numbers

Same as 0011 (`CHARTER.md` s1, ADR-0019): total return >= SPY's AND max drawdown <= 0.75 x SPY's at cost multiplier 1. Same QQQ hindsight disclosure. Tuning-window only.

## Data window

Same as 0011. Spec `docs/checkins/2026-12-04j-grid.yaml`.

## Result

Filled in after the run. Leave empty before.

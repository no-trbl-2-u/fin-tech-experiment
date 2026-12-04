# Experiment 0011: trend rule with IEF (bonds) instead of cash

- id: 0011
- date written: 2026-12-04 (before the run)
- status: shakedown (the owner may promote it to `counts` at check-in 2; only the owner decides `counts`)
- grid size: 6
- attempt count so far: 133 (127 before, plus these 6). Check-in 2: 40 + 6 = 46 of 50.

## Hypothesis

Holding IEF (7-10 year Treasuries) instead of cash when the trend rule is out lifts return enough to meet the gate. Owner chose "bonds when out" at check-in 1 (ADR-0028). Settings: monthly 6, weekly 26, weekly 40, on SPY and QQQ (the best settings from 0006, 0008, 0010).

## Metric

Same as 0010. The strategy holds 100% of the symbol when the rule is in, 100% IEF when out (ADR-0029 exempts both from the 25% cap). Switches trade at the next open, sell first.

## Pass/fail numbers

`CHARTER.md` s1, ADR-0019: total return >= SPY's AND max drawdown <= 0.75 x SPY's at cost multiplier 1. Pass if any of the 6 meets both. Tuning-window only. Same QQQ hindsight disclosure as 0009.

## Data window

SPY, QQQ, IEF from `data/verified/`. Tuning 2016-01-04 to 2024-12-02; holdout untouched. Spec `docs/checkins/2026-12-04h-grid.yaml`. Capital $2,000.

## Result

Filled in after the run. Leave empty before.

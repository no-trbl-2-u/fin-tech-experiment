# Experiment 0010: QQQ and IWM grid, re-run after the cap exemptions

- id: 0010
- date written: 2026-12-04 (before the run)
- status: shakedown (the owner may promote it to `counts` at check-in 2; only the owner decides `counts`)
- grid size: 8
- attempt count so far: 127 (119 before, plus these 8). Check-in 2 so far: 24 + 8 + 8 = 40 of the 50 cap (ADR-0024).

## Hypothesis

Same as 0009: holding QQQ or IWM, or running the trend rule on it, beats SPY on the gate over the tuning window.

## Metric

Same as 0009. Only change: QQQ and IWM may be 100% of equity (ADR-0029, owner 2026-12-04).

## Pass/fail numbers

Same as 0009 (`CHARTER.md` s1, ADR-0019): total return >= SPY's AND max drawdown <= 0.75 x SPY's at cost multiplier 1. Same hindsight disclosure about QQQ.

## Data window

Same as 0009. Spec `docs/checkins/2026-12-04g-grid.yaml`.

## Result

Filled in after the run. Leave empty before.

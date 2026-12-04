# Experiment 0009: QQQ and IWM, buy-and-hold and best trend settings

- id: 0009
- date written: 2026-12-04 (before the run)
- status: shakedown (the owner may promote it to `counts` at check-in 2; only the owner decides `counts`)
- grid size: 8
- attempt count so far: 119 (111 before, plus these 8). Check-in 2 so far: 0008 (24) + 0009 (8) = 32 of the 50 cap (ADR-0024).

## Hypothesis

Holding a different ETF, or running the trend rule on it, beats SPY on the gate over the tuning window. Owner chose "more ETFs" at check-in 1 (ADR-0028). Settings are the best from 0006 (monthly 6) and 0008 (weekly 26, 40), plus buy-and-hold, on QQQ and IWM.

## Metric

Same as 0006. Benchmark is SPY buy-and-hold over the same dates (charter yardstick). Monte Carlo gate-pass rate reported as a view only.

## Pass/fail numbers

`CHARTER.md` s1, ADR-0019: total return >= SPY's AND max drawdown <= 0.75 x SPY's, at cost multiplier 1. Pass if any of the 8 combinations meets both. Tuning-window only.

Disclosure: QQQ beating SPY over 2016-2024 is widely known (hindsight); a buy-and-hold QQQ "pass" would be a fact about the past, not an edge. It still has to clear the drawdown test.

## Data window

`data/verified/qqq_daily.csv`, `iwm_daily.csv` (single source, sanity-checked), `spy_daily.csv` (verified for open/close). Tuning 2016-01-04 to 2024-12-02, holdout untouched. Spec `docs/checkins/2026-12-04f-grid.yaml`. Capital $2,000.

## Result

Filled in after the run. Leave empty before.

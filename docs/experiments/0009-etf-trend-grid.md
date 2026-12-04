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

- Date run: 2026-12-04
- Command: `python3 scripts/run_grid.py --spec docs/checkins/2026-12-04f-grid.yaml --experiment 0009 --out results/grid-0009.json`
- Numbers: every combination made 0 fills; the governor refused every buy (1 to 22 refusals each). Return 0.00% for all 8.
- Pass or fail: **Fail, confounded.** Nothing about QQQ or IWM was measured.
- Notes:
  - Cause: `max_position_pct: 25` (ADR-0017). Only SPY, VOO, VTI and IVV are exempt, so a 100% QQQ or IWM buy is over the cap and refused whole. The same cap would block IEF ("bonds when out") and BTC/ETH at 100%.
  - The exemption list is the owner's to widen; not changed here. Question for check-in 2.
  - The 8 attempts still count. Attempt count now 119; check-in 2 has used 32 of 50.

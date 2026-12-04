# Experiment 0008: SPY weekly trend-rule grid

- id: 0008
- date written: 2026-12-04 (before the run)
- status: shakedown (the owner may promote it to `counts` at check-in 2; only the owner decides `counts`)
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

- Date run: 2026-12-04
- Command: `python3 scripts/run_grid.py --spec docs/checkins/2026-12-04e-grid.yaml --experiment 0008 --out results/grid-0008.json`
- Numbers (cost multiplier 1; SPY: return 245.67%, CAGR 14.9%, max drawdown 33.79%; 0 refused orders in all 24 combinations). MC = share of 1,000 reshuffled paths that pass the gate (view only):

| Setting | Return | CAGR | Max drawdown | Drawdown ratio | After tax (24%) | Fills | MC gate pass |
|---|---|---|---|---|---|---|---|
| Buy and hold | 244.21% | 14.88% | 33.74% | 0.998 | 244.21% | 1 | 0.0% |
| Weekly 4 | 62.84% | 5.62% | 20.81% | 0.616 | 48.00% | 123 | 1.1% |
| Weekly 8 | 82.27% | 6.97% | 19.80% | 0.586 | 62.79% | 75 | 2.5% |
| Weekly 13 | 72.67% | 6.32% | 25.97% | 0.769 | 58.20% | 57 | 1.4% |
| Weekly 20 | 124.49% | 9.50% | 26.12% | 0.773 | 109.71% | 35 | 6.5% |
| Weekly 26 | 175.70% | 12.05% | 19.94% | 0.590 | 152.55% | 25 | 20.1% |
| Weekly 40 | 167.35% | 11.67% | 16.16% | 0.478 | 145.63% | 21 | 15.8% |
| Weekly 52 | 143.11% | 10.48% | 17.45% | 0.516 | 125.53% | 19 | 10.1% |

- Pass or fail: **Fail.** No weekly setting matched SPY's return.
- Notes:
  - Best weekly: 26 weeks, 175.70% vs SPY 245.67% (70 points behind; monthly trend 6 in 0006 was 86 behind). Drawdown ratio 0.590.
  - Shorter windows trade more and lose more: weekly 4 made 123 fills for 62.84%.
  - At 4x costs weekly 26 still returns 172.64%; costs are not the problem.
  - Monte Carlo: even the best setting passes the gate on only about 1 in 5 reshuffled paths.
  - `run_grid.py` printed "(counts)" because the status line then began "counts if the owner confirms"; status corrected to shakedown after the run, pending the owner.
  - Holdout untouched. Attempt count now 111.

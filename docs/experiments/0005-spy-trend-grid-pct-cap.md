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

- Date run: 2026-12-04
- Command: `python3 scripts/run_grid.py --spec docs/checkins/2026-12-04c-grid.yaml --experiment 0005 --out results/grid-0005.json`
- Numbers (cost multiplier 1; SPY: return 245.67%, max drawdown 33.79%):

| Setting | Return | Max drawdown | Drawdown ratio | After tax (24%) | Fills | Refused |
|---|---|---|---|---|---|---|
| Buy and hold | 244.21% | 33.74% | 0.998 | 244.21% | 1 | 0 |
| Trend 3 | 83.67% | 28.53% | 0.844 | 69.27% | 21 | 4 |
| Trend 4 | 85.07% | 18.97% | 0.561 | 70.37% | 19 | 3 |
| Trend 6 | 139.29% | 15.79% | 0.467 | 120.43% | 13 | 2 |
| Trend 8 | 128.64% | 25.61% | 0.758 | 111.69% | 11 | 1 |
| Trend 10 | 132.32% | 25.61% | 0.758 | 114.71% | 11 | 3 |
| Trend 12 | 104.48% | 16.46% | 0.487 | 95.85% | 5 | 4 |

- Pass or fail: **Fail.** No trend setting matched SPY's return. Trend 4, 6 and 12 met the drawdown test (ratio under 0.75); trend 8 and 10 missed it narrowly (0.758).
- Notes:
  - **Partly confounded.** 1 to 4 re-entry buys per setting were refused for "insufficient cash": the buy was sized at the signal close and the next open (plus costs) was higher. Each refusal left the strategy in cash for a month. Fixed after this run: the sim fills what the cash buys (`engine/broker.py`, logged as a note). A re-run is a new entry.
  - Holdout untouched.

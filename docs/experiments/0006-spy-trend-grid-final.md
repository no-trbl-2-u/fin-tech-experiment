# Experiment 0006: SPY trend-rule grid, re-run after the short-cash buy fix

- id: 0006
- date written: 2026-12-04 (before the run)
- status: counts (same design the owner marked "counts" for 0003; the owner chose the limit fix that this re-run tests)
- grid size: 21
- attempt count so far: 86 (0001, 0002, 0003, 0004, 0005, plus these 21)

## Hypothesis

Same as 0003: on SPY over the tuning window, at least one trend-rule setting (3, 4, 6, 8, 10 or 12 months) meets the gate at cost multiplier 1.

## Metric

Same as 0003. Changes from 0003: reducing sells exempt from the order cap, and the buy cap is 100% of current equity (`max_order_pct: 100`, ADR-0027, owner choices 2026-12-04), and a buy the cash cannot fully pay at the open fills what the cash buys (engine fix after 0005).

## Pass/fail numbers

Same as 0003 (`CHARTER.md` s1, ADR-0019): total return >= SPY's AND max drawdown <= 0.75 x SPY's. Pass if any trend combination at cost multiplier 1 meets both. Tuning-window only.

## Data window

Same as 0003: `data/verified/spy_daily.csv` (spot-checked; full compare pending), tuning 2016-01-04 to 2024-12-02, holdout 2024-12-03 to 2026-12-02 untouched. Same holdout disclosure as 0003. Spec: `docs/checkins/2026-12-04d-grid.yaml`. Limits `config/limits.yaml` (ADR-0017, ADR-0027), costs `config/costs.yaml`, capital $2,000.

## Result

Filled in after the run. Leave empty before.

- Date run: 2026-12-04
- Command: `python3 scripts/run_grid.py --spec docs/checkins/2026-12-04d-grid.yaml --experiment 0006 --out results/grid-0006.json`
- Numbers (cost multiplier 1; SPY: return 245.67%, CAGR 14.9%, max drawdown 33.79%; 0 refused orders in all 21 combinations):

| Setting | Return | CAGR | Max drawdown | Drawdown ratio | After tax (24%) | Fills |
|---|---|---|---|---|---|---|
| Buy and hold | 244.21% | 14.88% | 33.74% | 0.998 | 244.21% | 1 |
| Trend 3 | 112.93% | 8.85% | 28.88% | 0.855 | 92.41% | 29 |
| Trend 4 | 124.67% | 9.51% | 16.69% | 0.494 | 101.69% | 25 |
| Trend 6 | 159.52% | 11.29% | 15.79% | 0.467 | 137.04% | 17 |
| Trend 8 | 147.67% | 10.71% | 25.61% | 0.758 | 127.31% | 13 |
| Trend 10 | 105.03% | 8.39% | 25.61% | 0.758 | 92.31% | 17 |
| Trend 12 | 123.87% | 9.46% | 22.61% | 0.669 | 112.14% | 13 |

- Pass or fail: **Fail.** No trend setting matched SPY's return. Trend 4, 6 and 12 met the drawdown test; trend 8 and 10 missed it (0.758); trend 3 missed it (0.855).
- Notes:
  - Best trend by return: 6 months, 159.52% vs SPY 245.67% (86 points behind), drawdown ratio 0.467.
  - Costs barely matter here: 4x costs cost trend 6 about 2 points of total return.
  - After-tax at 24% costs the trend rules 12 to 23 points more; buy-and-hold pays none (never sells).
  - Holdout untouched. Attempt count now 86.

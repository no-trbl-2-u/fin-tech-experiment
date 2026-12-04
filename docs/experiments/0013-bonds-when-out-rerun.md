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

- Date run: 2026-12-04
- Command: `python3 scripts/run_grid.py --spec docs/checkins/2026-12-04j-grid.yaml --experiment 0013 --out results/grid-0013.json`
- Numbers (cost multiplier 1; SPY: return 245.67%, max drawdown 33.79%):

| Setting | Return | Max drawdown | Drawdown ratio | After tax (24%) | Fills | Refusals | Gate | MC gate pass |
|---|---|---|---|---|---|---|---|---|
| SPY trend 6 > IEF | 164.64% | 24.56% | 0.727 | 141.24% | 35 | 0 | fail (return) | 16.8% |
| SPY weekly 26 > IEF | 184.63% | 28.62% | 0.847 | 159.95% | 51 | 0 | fail | 19.9% |
| SPY weekly 40 > IEF | 185.89% | 23.24% | 0.688 | 161.00% | 43 | 0 | fail (return) | 17.8% |
| QQQ trend 6 > IEF | 329.98% | 29.14% | 0.862 | 276.70% | 27 | 0 | fail (drawdown) | 12.6% |
| QQQ weekly 26 > IEF | 324.77% | 31.03% | 0.918 | 255.19% | 47 | 0 | fail (drawdown) | 28.6% |
| QQQ weekly 40 > IEF | 328.82% | 28.70% | 0.849 | 294.54% | 17 | 1 | fail (drawdown) | 13.3% |

- Pass or fail: **Fail.** No setting met both tests.
- Notes:
  - The 0011 "pass" (QQQ weekly 26 > IEF, ratio 0.687) was produced by the bug: refused buys left the account in cash through drops that IEF did not avoid. With the fix its drawdown is 31.03% (ratio 0.918).
  - IEF did not cushion the 2022 drop: stocks and bonds fell together that year, so holding IEF when out lost money where cash would not have.
  - QQQ > IEF settings beat SPY on return before and after tax (255-295% after tax vs 245.67%) but all miss the drawdown limit.
  - The 1 refusal (QQQ weekly 40, 2020-03-16) is the daily loss stop (ADR-0017) blocking the IEF buy on a 10%+ loss day. Intended behaviour.
  - Attempt count now 143 (check-in 3: 6 of 50).

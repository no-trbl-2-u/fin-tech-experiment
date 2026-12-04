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

- Date run: 2026-12-04
- Command: `python3 scripts/run_grid.py --spec docs/checkins/2026-12-04g-grid.yaml --experiment 0010 --out results/grid-0010.json`
- Numbers (cost multiplier 1; SPY: return 245.67%, max drawdown 33.79%; 0 refusals in all 8). MC = share of 1,000 reshuffled paths that pass the gate (view only):

| Setting | Return | CAGR | Max drawdown | Drawdown ratio | After tax (24%) | Fills | Gate | MC gate pass |
|---|---|---|---|---|---|---|---|---|
| QQQ buy and hold | 401.65% | 19.84% | 35.00% | 1.036 | 401.65% | 1 | fail (drawdown) | 0.9% |
| QQQ trend 6 | 311.03% | 17.19% | 28.56% | 0.845 | 261.15% | 13 | fail (drawdown) | 14.1% |
| **QQQ weekly 26** | **280.87%** | 16.19% | 23.06% | **0.682** | 220.97% | 23 | **pass** | 25.6% |
| QQQ weekly 40 | 338.36% | 18.04% | 26.42% | 0.782 | 302.79% | 9 | fail (drawdown, 0.782) | 18.8% |
| IWM buy and hold | 145.52% | 10.60% | 41.24% | 1.220 | 145.52% | 1 | fail | 0.0% |
| IWM trend 6 | 23.78% | 2.42% | 34.80% | 1.030 | 22.43% | 31 | fail | 0.9% |
| IWM weekly 26 | 36.13% | 3.52% | 32.25% | 0.954 | 33.08% | 43 | fail | 1.0% |
| IWM weekly 40 | 54.87% | 5.03% | 35.29% | 1.044 | 51.69% | 31 | fail | 2.4% |

- Pass or fail: **Pass on the tuning window (QQQ weekly 26), with caveats.** Tuning-window only, not a charter pass.
- Notes:
  - Caveat 1, after tax: QQQ weekly 26 is 220.97% after 24% tax vs SPY buy-and-hold 245.67% (SPY never sells, so no tax). It fails after tax. QQQ weekly 40 passes return after tax (302.79%) but misses the drawdown test (0.782 vs 0.75).
  - Caveat 2, hindsight: QQQ's lead over SPY in 2016-2024 was known before this test. The trend rule's part is the drawdown cut (35.00% to 23.06%).
  - Caveat 3, robustness: only 25.6% of reshuffled paths pass the gate.
  - Caveat 4, attempts: this is 1 pass in 127 counted attempts.
  - IWM lost to SPY in every setting.
  - Next stage (ADR-0025): the one-time holdout test of this setting is the owner's call; the holdout was not touched.
  - Attempt count now 127; check-in 2 has used 40 of 50.

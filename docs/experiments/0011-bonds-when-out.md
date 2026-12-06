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

- Date run: 2026-12-04
- Command: `python3 scripts/run_grid.py --spec docs/checkins/2026-12-04h-grid.yaml --experiment 0011 --out results/grid-0011.json`
- Numbers (cost multiplier 1; SPY: return 245.67%, max drawdown 33.79%):

| Setting | Return | Max drawdown | Drawdown ratio | After tax (24%) | Fills | Refusals | Gate | MC gate pass |
|---|---|---|---|---|---|---|---|---|
| SPY trend 6 > IEF | 164.97% | 24.57% | 0.727 | 141.52% | 35 | 0 | fail | 16.8% |
| SPY weekly 26 > IEF | 154.04% | 19.49% | 0.577 | 134.64% | 41 | 5 | fail | 16.1% |
| SPY weekly 40 > IEF | 192.38% | 20.17% | 0.597 | 166.43% | 37 | 3 | fail | 20.5% |
| QQQ trend 6 > IEF | 331.25% | 29.15% | 0.863 | 277.75% | 25 | 1 | fail (drawdown) | 12.5% |
| QQQ weekly 26 > IEF | 370.55% | 23.21% | 0.687 | 290.89% | 39 | 4 | pass | 39.0% |
| QQQ weekly 40 > IEF | 382.76% | 26.44% | 0.782 | 341.15% | 15 | 2 | fail (drawdown) | 20.2% |

- Pass or fail: **Confounded.** 5 of 6 combinations had refused orders.
- Notes:
  - Cause: on a switch day the buy (e.g. IEF) was sized from the prior close. When the sold asset gapped down at the open, the buy came to over 100% of equity and the governor refused it whole; the account then sat in cash until the next switch. Diagnosed by re-running SPY weekly 26 > IEF with its ledger (same settings). All 5 refusals were buys after a sell on the same day.
  - Engine fixed after the run (`engine/backtest.py` `run_multi`: switch-day buys are cut to the cash left after the sells; test `test_switch_buy_not_refused_after_gap_down`). The figures above are from before the fix.
  - Even confounded, QQQ weekly 26 > IEF passed: 370.55% vs SPY 245.67%, drawdown ratio 0.687, and 290.89% after tax (above SPY's 245.67%). Same QQQ hindsight caveat as 0010.
  - A clean re-run needs 6 more attempts; check-in 2 has used 50 of 50. The owner decides.
  - Attempt count now 133.

## Reproduction (2026-12-06, plan spec 18, chunk 18.10)

- **Non-reproducible with today's engine; cause found.** The rows above come from the engine of commit 9a2addc, before the switch-day fix in 039afba. That engine reproduces all six rows exactly on the same bars (cut at 2024-12-02); the fixed engine gives the rows of 0013. The data did not change. Details: `docs/experiments/analysis-grid-0011-2026-12-06.md`.
- Treat the QQQ weekly 26 > IEF pass as a bug artefact, not a pass. 0013 is the clean re-run. `results/grid-0011.json` is kept as it was.

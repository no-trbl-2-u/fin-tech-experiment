# Experiment 0026: QQQ hold with a vol target of 18%, 20%, 22% (2016-2024 ETF window)

- id: 0026
- date written: 2026-12-08 (before the run)
- status: counts (ADR-0030: new entries default to `counts`)
- grid size: 3
- attempt count so far: 162 (159 before, plus these 3). The sibling entry 0027 runs the same three values on the Nasdaq-100 long history and takes the count to 165. Owner approval: question dialog 2026-12-08, round 6, "Run all 6: QQQ hold with a vol target of 18%, 20% and 22%, on both history windows, 6 attempts".
- source of the idea: `docs/experiments/analysis-loop-tightening-2026-12-08.md`, section "1. Test a higher vol target".
- numbering: one grid file per experiment is the repo's convention (0015/0016, 0021/0022), so window 1 is 0026 and window 2 is 0027. The two together are the one approved test.

## Hypothesis

QQQ buy-and-hold with a volatility target between 18% and 22% passes the gate's return limb and drop limb on 2016-2024 (here) and on the Nasdaq-100 window (0027). Stated confidence: 55 (from the analysis file).

Rule: `{name: buyhold, vol_target: X}` with X in {0.18, 0.20, 0.22}. The engine's existing vol-target rule: hold, scaled by min(1, X / realised 21-day vol), rounded down to 25% steps, re-sized weekly (as 0014 rule 1, which used X = 0.15). No other parameter changes. No reference rows are re-run: QQQ hold +vt15 is stored in `results/grid-0014.json` and QQQ hold (and +vt15 on the long window) in `results/grid-0022.json`.

## Metric

Total return, CAGR, max drawdown, CVaR95 and after-tax (24%) return of the strategy and of the benchmark (SPY, buy and hold, same dates, no costs), after costs (`config/costs.yaml`), cost multiplier 1. The run also reports the doubled-cost run and the fragile mark (ADR-0019 follow-up, experiment 0019).

## Pass/fail numbers

The charter's gate (`CHARTER.md` s1 "Meaning of beat", ADR-0019, ADR-0035), as numbers, per value of X:

- Return limb: total return >= the benchmark's (0 points behind).
- Drop limb: max drawdown <= 0.75 x the benchmark's.
- CVaR limb (ADR-0035): CVaR95 <= 0.75 x the benchmark's. The grid spec as run for 0014 (no `cash_rate`, no loss basket) may not report it on this window; if the result file has no CVaR95 ratio, that is stated in Result and the verdict is on the two limbs the grid reports.

Hypothesis passes on this window if at least one value passes the return and drop limbs. Also reported, not gated: after tax, Monte Carlo gate pass rate (dashboard view, ADR-0028), the fragile mark at doubled costs.

Kill line (for the pair 0026 and 0027): no value passes both windows, or every value that passes is marked fragile at doubled costs.

## Data window

- Data files: `data/verified/qqq_daily.csv` (strategy asset), `data/verified/spy_daily.csv` (benchmark and cash-less comparison).
- Tuning window: 2016-01-04 to 2024-12-02 (the engine cuts the tuning end from `holdout_years: 2`; ADR-0025, ADR-0039).
- Holdout window (used once, at the owner's call): 2024-12-03 to 2026-12-02. Not run, not read.
- Spec: `docs/checkins/2026-12-08a-grid.yaml`, a copy of `2026-12-04k-grid.yaml` (experiment 0014) with `symbols: [QQQ]` (0014 also ran SPY) and the strategies list changed. Limits `config/limits.yaml`, costs `config/costs.yaml`.
- Cash earns zero on this window, as 0014 ran. Window 2 (0027) pays the T-bill rate on cash and uses a price-only benchmark, so the two windows are not on the same cash basis.

## Known biases (written before the run)

- QQQ was picked after seeing its 2016-2024 run (hindsight, as 0010 and 0014); QQQ's lead over SPY is one asset in one decade.
- The three values were chosen from the 15% rule's result on this same window (it missed the return limb and used about half the drop allowance). This is tuning on the tuning window by design; the second window (0027) is the check.
- Open = previous close in the engine's fill model; the doubled-cost run is the sensitivity.
- The analysis file's audit put the 15% rule's chance of passing on resampled data at 0.34.

## Result

- Date run: 2026-12-08
- Command: `python3 scripts/run_grid.py --spec docs/checkins/2026-12-08a-grid.yaml --experiment 0026 --out results/grid-0026.json`
- Window: 2016-01-04 to 2024-12-02 (result files end 2024-12-02; holdout untouched). Run from commit `667f882`, `engine_dirty` false (pinned in the file). Benchmark SPY buy and hold: return 245.67%, CAGR 14.93%, max drawdown 33.79%, CVaR95 2.73% a day. Cash at zero.
- Numbers (cost multiplier 1; the grid did report the CVaR95 limb, so the gate below has all three limbs):

| Setting | Total return | CAGR | Max drawdown | DD ratio | CVaR95 ratio | After tax (24%) | Fills | Return limb | Drop limb | CVaR limb | Gate | MC gate pass | Fragile at 2x costs |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| QQQ hold +vt18 | 251.96% | 15.17% | 23.24% | 0.688 | 0.821 | 201.02% | 82 | pass | pass | fail | **fail (CVaR)** | 32.5% | no (250.8%) |
| QQQ hold +vt20 | 290.23% | 16.51% | 23.25% | 0.688 | 0.865 | 239.80% | 70 | pass | pass | fail | **fail (CVaR)** | 31.9% | no (289.2%) |
| QQQ hold +vt22 | 334.37% | 17.92% | 26.52% | 0.785 | 0.932 | 280.61% | 69 | pass | fail | fail | **fail (drawdown, CVaR)** | 27.4% | no (333.2%) |
| QQQ hold +vt15 (stored, not re-run, `grid-0014.json`) | 221.21% | 13.99% | 17.89% | 0.529 | not in that file | 173.18% | 116 | fail | pass | n/a | fail (return; two-limb gate of that date) | 32.0% | not in that file |

- Pass or fail: hypothesis as worded (return limb and drop limb): **holds for vt18 and vt20** on this window; vt22 fails the drop limb (0.785 against 0.75). The full gate as the engine now computes it (ADR-0035) fails all three on the CVaR limb (ratios 0.82, 0.87, 0.93 against 0.75). The pass line written above was the two limbs. The kill line is judged on the pair with 0027.
- Notes: refusals (position cap) 1, 3 and 2 for vt18, vt20, vt22. Doubled costs change total return by about one point; no value is fragile. Numbers only here; no change to the paper rule is proposed by this entry.
- Attempt count now 162 (165 after 0027).

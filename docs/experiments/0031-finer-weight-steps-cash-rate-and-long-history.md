# Experiment 0031: the finer weight steps of 0030, with cash at the T-bill rate and on the long history

- id: 0031
- date written: 2026-12-17 (before the run)
- status: counts (ADR-0030: new entries default to `counts`; run 2 uses the stand-in long-history data as 0027 and 0028 did, so the owner may demote this entry to `shakedown`)
- grid size: 3 (each of the two spec files has three rows; `scripts/run_grid.py` checks each against its spec)
- attempt count so far: 177 (173 per `docs/experiments/README.md`, plus 4: S10 and S5 on each of two runs). The two reference rows rerun the stored rule and are not new attempts, although the result files will show 3 results each. Whether a rerun on another cash basis counts is an open question of spec 23; this entry counts the four.
- source of the idea: experiment 0030 (one window, cash at zero). Its limits: the step was tuned on the window it was read on, and ADR-0043 (Accepted 2026-12-17) will pay the T-bill rate on idle cash, which a finer step holds less of.
- owner decision: "Keep 25, run 2 more sims", question dialog, round 18, 2026-12-17 (`docs/interview/round-18.md`, question 15). Nothing is adopted by this entry.

## Hypothesis

What 0030 showed holds on both runs: with a step of 0.10 or 0.05 the before-tax total return is above the reference row of the same run, the drop limb still passes, and the CVaR limb fails. Stated confidence: 60 for the return and drop parts on each run, 70 for the CVaR part. It would be wrong on a run where a finer step returns less than the reference, or fails the drop limb, or passes the CVaR limb.

A second prediction, confidence 55: with cash at the T-bill rate on the ETF window, the gap between the finer steps and the reference is smaller than in 0030 (+0.3179 and +0.4242 of total return), because the reference holds more cash.

Rules (all `buyhold` with `vol_target: 0.15`, lookback 21, resized weekly): reference `{name: buyhold, vol_target: 0.15}` (step 0.25); S10 `{..., vol_step: 0.10}`; S5 `{..., vol_step: 0.05}`.

## Metric

Per row, cost multiplier 1, benchmark SPY (run 1) or the S&P 500 price index (run 2), same dates, no costs on the benchmark: trades (fills), total return before tax, return a year, after-tax total return at 24% as the grid reports it, cash interest, max drawdown, the drop ratio, the CVaR95 ratio and the gate verdict (`engine/grid.py`). Also reported, not gated: the result at doubled costs.

## Pass/fail numbers

Written before the run and not changed after it:

- The gate, as the engine computes it (ADR-0019, ADR-0035): return at least the benchmark's, max drawdown at most 0.75 x the benchmark's, CVaR95 at most 0.75 x the benchmark's.
- Kill line, the same as 0028's and 0030's: a row is killed if its before-tax total return is below its run's reference row, or its drop ratio is above 0.75.
- Reading, not adoption. A change of the paper rule's step is the daily loop's, past the evidence bar of ADR-0036, or the owner's override. The paper rule file has no step key today, so a change is also a build.

## Data window

- Run 1: spec `docs/checkins/2026-12-17b-grid.yaml`, a copy of `2026-12-17a-grid.yaml` (experiment 0030) with `cash_rate: data/long/rf_daily.csv` added. Data `data/verified/qqq_daily.csv`, benchmark `data/verified/spy_daily.csv`. Tuning window 2016-01-04 to 2024-12-02. Holdout 2024-12-03 to 2026-12-02: not run, not read. The benchmark is fully invested, so cash interest lifts the rule and not the benchmark (ADR-0043, Consequences).
- Run 2: spec `docs/checkins/2026-12-17c-grid.yaml`, a copy of `2026-12-09b-grid.yaml` (experiment 0028, window 2) with the strategies list changed. Data `data/long/nasdaq100_daily.csv`, benchmark `data/long/sp500_price_daily.csv` (price only), cash at the T-bill rate, `calendar: false`. Tuning window 1987-01-02 to 2015-12-31. Holdout (long history) 2016-01-01 to 2017-12-31: not run, not read.
- Limits `config/limits.yaml`, costs `config/costs.yaml`, as they stand on this branch on 2026-12-17 (the limits file carries the round 18 edits: four drawdown keys equal to the code's defaults, and BIL exempt; neither touches a QQQ run).
- Planned commands: `python3 scripts/run_grid.py --spec docs/checkins/2026-12-17b-grid.yaml --experiment 0031 --out results/grid-0031a.json` and the same with `2026-12-17c-grid.yaml` and `results/grid-0031b.json`.

## Known biases (written before the run)

- Those of 0022, 0026, 0027, 0028 and 0030 apply unchanged (price only on run 2, cash at the full T-bill rate with no fee or spread, open = previous close, the Nasdaq-100 index is not QQQ).
- Run 1 is the window 0030 was read on; only run 2 is new ground for the step. The 15% rule itself was chosen after seeing it on both windows (0014, 0022).
- The rate file is not BIL: paper will hold a fund with a spread and its own price path (spec 23).

## Result

- Date run: 2026-12-17
- Command: `python3 scripts/run_grid.py --spec docs/checkins/2026-12-17b-grid.yaml --experiment 0031 --out results/grid-0031a.json` and the same with `2026-12-17c-grid.yaml` and `results/grid-0031b.json`, one after the other, on engine commit b213b06 (`engine_dirty` false in both files; the entry and the two specs were written and not yet committed). Holdout untouched in both.
- Attempt counts: the entry's count is 177 (four new attempts). The engine records `meta.attempt_count` 3 in each result file, 6 in all, the reference rows included.

Run 1: ETF window 2016-01-04 to 2024-12-02, benchmark SPY (total return 2.4567, 14.93% a year, max drawdown 0.3379), cash at the T-bill rate.

| Row | Trades | Before-tax total return | vs ref | A year | After-tax | Cash interest | Largest drop | Drop ratio | CVaR ratio | Gate (engine) | At 2x costs | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| reference (step 0.25) | 116 | 2.3685 | 0 | 14.60% | 1.8529 | $218 | 0.1730 | 0.512 | 0.739 | fail (return limb) | 2.3524 | reference |
| S10 (step 0.10) | 171 | 2.6672 | +0.2987 | 15.70% | 2.1037 | $182 | 0.1904 | 0.563 | 0.783 | fail (CVaR limb) | 2.6529 | survives the kill line |
| S5 (step 0.05) | 220 | 2.7679 | +0.3994 | 16.05% | 2.1948 | $173 | 0.2030 | 0.601 | 0.799 | fail (CVaR limb) | 2.7539 | survives the kill line |

Run 2: Nasdaq-100 long history, 1987-01-02 to 2015-12-31, benchmark S&P 500 price index (total return 7.2935, 7.57% a year, max drawdown 0.5678), cash at the T-bill rate.

| Row | Trades | Before-tax total return | vs ref | A year | After-tax | Cash interest | Largest drop | Drop ratio | CVaR ratio | Gate (engine) | At 2x costs | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| reference (step 0.25) | 339 | 24.2491 | 0 | 11.78% | 18.4992 | $4,147 | 0.2549 | 0.449 | 0.672 | pass | 23.9009 | reference |
| S10 (step 0.10) | 624 | 24.5431 | +0.2940 | 11.82% | 18.8464 | $3,809 | 0.3705 | 0.653 | 0.729 | pass | 24.2249 | survives the kill line |
| S5 (step 0.05) | 843 | 26.4742 | +2.2251 | 12.11% | 20.3948 | $3,754 | 0.3896 | 0.686 | 0.747 | pass | 26.1453 | survives the kill line |

Against what was written before the run:

- Return above the reference on both runs: held, for both steps.
- Drop limb passes on both runs: held. On run 2 the largest drop still rose from 25.5% to 37.1% (S10) and 39.0% (S5); the ratio stays under 0.75 only because the benchmark's own drop there is 56.8%.
- CVaR limb fails: held on run 1 (0.783, 0.799), **wrong on run 2** (0.729 and 0.747, both under 0.75; S5 by 0.003).
- Second prediction (a smaller gap with cash at the T-bill rate): held. +0.2987 and +0.3994 here against +0.3179 and +0.4242 in 0030.

What it shows:

- On the ETF window, paying the T-bill rate on idle cash lifts every row by about 0.6 of a point a year (the reference from 13.99% to 14.60%) and changes no verdict: the reference still fails the return limb, by 0.0882 of total return, and both finer steps still fail the CVaR limb.
- On the long history all three rows pass the gate. The finer steps add little return there for a much larger drop: S10 adds 0.04 of a point a year (11.78% to 11.82%) and the largest drop goes from 25.5% to 37.1%; S5 adds 0.33 of a point a year and the drop goes to 39.0%. Fills go from 339 to 624 and 843.
- So the two windows disagree on what a finer step buys. 2016 to 2024 pays it well (about 1.1 to 1.5 points a year); 1987 to 2015 pays it almost nothing at step 0.10 and charges half as much drop again.
- Doubling the costs changes no verdict on either run.

Limits of this reading:

- Run 2 is an index, price only, against a price-only benchmark, with cash at the full T-bill rate; it is not QQQ and not SPY with dividends.
- The gate verdicts are tuning-window readings, not a pass.
- Nothing is adopted. The owner, shown these numbers: "Keep 25-point steps" (`docs/interview/round-18.md`, question 16). The paper rule keeps step 0.25.

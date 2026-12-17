# Experiment 0030: QQQ hold with a 15% vol target, the weight rounded down in steps of 0.10 and 0.05

- id: 0030
- date written: 2026-12-17
- status: counts (ADR-0030: new entries default to `counts`)
- grid size: 3 (the reference row and two new rows; `scripts/run_grid.py` checks it against the spec)
- attempt count so far: 173 (171 per `docs/experiments/README.md`, plus 2: S10 and S5). The reference row is a rerun of the stored rule (`results/grid-0014.json` results[3]), not a new attempt, although the result file shows 3.
- source of the idea: the owner's question of 2026-12-17 on idle cash (`docs/experiments/analysis-idle-cash-2026-12-15.md`). On 2026-12-17 the rule wanted 37% of the pot in QQQ and held 25%, because the weight is rounded down to a multiple of 0.25. Experiment 0028 tried only a coarser step (0.5).
- owner decision: "Simulate 10 and 5 first, decide after", round 18, 2026-12-17 (`docs/interview/round-18.md`, answer 3). Nothing is adopted by this entry.
- not written before the numbers were seen: a helper ran the same spec from a scratch directory on 2026-12-17, and its numbers were read before this entry was written. The lines below were written after that. The registered run under "Result" is a second run by the command given here.

## Hypothesis

Rounding the weight down in steps of 0.10 or 0.05 instead of 0.25 keeps more of the pot in QQQ, so before-tax total return rises above the reference row, at the cost of more fills and a larger drop. It would be wrong if the return did not rise, or if the extra fills cost more than the extra weight earns.

Rules (all `buyhold` with `vol_target: 0.15`, lookback 21, resized weekly):

| Row | `vol_step` | Spec item |
|---|---|---|
| reference (stored rule, rerun on this code) | 0.25 (key absent) | `{name: buyhold, vol_target: 0.15}` |
| S10 | 0.10 | `{..., vol_step: 0.10}` |
| S5 | 0.05 | `{..., vol_step: 0.05}` |

## Metric

Per row, cost multiplier 1, benchmark SPY, same dates, no costs on the benchmark: trades (fills), total return before tax, return a year, after-tax total return at 24% as the grid reports it, max drawdown, the drop ratio, the CVaR95 ratio and the gate verdict (`engine/grid.py`). Also reported, not gated: the fragile mark at doubled costs.

## Pass/fail numbers

- The gate, as the engine computes it (ADR-0019, ADR-0035): return at least SPY's, max drawdown at most 0.75 x SPY's, CVaR95 at most 0.75 x SPY's.
- Kill line, the same as 0028's: a row is killed if its before-tax total return is below the reference row, or its drop ratio is above 0.75.
- Reading, not adoption. A change of the paper rule's step is the daily loop's, past the evidence bar of ADR-0036, or the owner's override.

## Data window

- Spec `docs/checkins/2026-12-17a-grid.yaml`, a copy of `2026-12-09a-grid.yaml` (experiment 0028, window 1) with the strategies list changed. Data `data/verified/qqq_daily.csv`, benchmark `data/verified/spy_daily.csv`. Tuning window 2016-01-04 to 2024-12-02. Holdout 2024-12-03 to 2026-12-02: not run, not read. Cash earns zero.
- Limits `config/limits.yaml`, costs `config/costs.yaml`, as they stand on 2026-12-17.
- Planned command: `python3 scripts/run_grid.py --spec docs/checkins/2026-12-17a-grid.yaml --experiment 0030 --out results/grid-0030.json`.
- Not run: the long-history window (0028's window 2). One window is one reading.

## Known biases (written before the registered run, after the helper's run)

- Those of 0026 and 0028 apply unchanged.
- The 15% rule was chosen after seeing it on this window (0014), and the step is now tuned on the same window: the result is in-sample for the step.
- The numbers were seen before this entry was written (above).

## Result

- Date run: 2026-12-17
- Command: `python3 scripts/run_grid.py --spec docs/checkins/2026-12-17a-grid.yaml --experiment 0030 --out results/grid-0030.json`, on engine commit 663e6d2 (`engine_dirty` false). Holdout untouched. `meta.attempt_count` is 3 in the file (the reference row included); the entry's registered count is 2.
- The helper's scratch run gave the same numbers to every decimal shown.
- Benchmark SPY: total return 2.4567, 14.93% a year, max drawdown 0.3379, CVaR95 0.0273.

| Row | Trades | Before-tax total return | vs ref | A year | After-tax | Largest drop | Drop ratio | CVaR ratio | Gate (engine) | At 2x costs | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|
| reference (step 0.25) | 116 | 2.2112 | 0 | 13.99% | 1.7310 | 0.1789 | 0.529 | 0.739 | fail (return limb) | 2.1958 | reference |
| S10 (step 0.10) | 171 | 2.5291 | +0.3179 | 15.20% | 1.9961 | 0.1932 | 0.572 | 0.784 | fail (CVaR limb) | 2.5153, still above SPY | survives the kill line |
| S5 (step 0.05) | 220 | 2.6354 | +0.4242 | 15.58% | 2.0911 | 0.2074 | 0.614 | 0.799 | fail (CVaR limb) | 2.6218, still above SPY | survives the kill line |

What it shows:

- Both finer steps pass the return limb and the drop limb and fail the CVaR limb (0.784 and 0.799 against 0.75). No row passes the gate. The stored rule passes the drop and CVaR limbs and fails the return limb.
- The hypothesis held on this window: return rose with each finer step, fills rose (116, 171, 220), the largest drop rose (17.9%, 19.3%, 20.7%).
- Against a higher target at the old step (experiment 0026): target 18% at step 0.25 gave 15.17% a year, drop ratio 0.688, CVaR ratio 0.821. S10 gives about the same return (15.20%) with a smaller drop ratio (0.572) and a smaller CVaR ratio (0.784).
- The reference row is 2.2112 here and 2.2121 in `results/grid-0014.json` and experiment 0028. The helper reproduced 2.2121 with the limits and costs files as they stood at commit f06461a (the commit 0028 ran on), so the 0.0010 comes from a later change to one of those two files, not from the engine. Which line of which file was not traced.
- Doubling the costs moves each row by about 0.014 of total return. The extra fills are not what decides it.

Limits of this reading:

- One window, in-sample for the step, numbers seen before the entry was written. The long-history window was not run.
- Cash earns zero here. With ADR-0043 (idle cash in a T-bill fund) a finer step leaves less cash to earn the T-bill rate; the two were not run together.
- Nothing is adopted. The paper rule keeps step 0.25. Experiment 0031 ran the two runs this entry did not; the owner then chose "Keep 25-point steps" (`docs/interview/round-18.md`, question 16).

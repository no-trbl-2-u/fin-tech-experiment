# Experiment 0028: QQQ hold with a 15% vol target, resized monthly and in steps of 0.5 (turnover dial)

- id: 0028
- date written: 2026-12-09 (before the run)
- status: counts (ADR-0030: new entries default to `counts`; window 2 uses the stand-in long-history data as 0027 did, so the owner may demote this entry to `shakedown`)
- grid size: 4 (each of the two spec files has four rows; `scripts/run_grid.py` checks each against its spec)
- attempt count so far: 171 (165 on 2026-12-09 per `docs/experiments/README.md`, plus 6). The six are V1, V2 and V3 on each of two windows. The two reference rows are reruns of the stored rule (`results/grid-0014.json` results[3] and `results/grid-0022.json`), not new attempts, although the result files will show 4 results each.
- source of the idea: `docs/experiments/analysis-loop-tightening-2026-12-08.md`, "Where the return goes" and the kill line "Before-tax return falls, or the drop limb fails". Plan: `plan/22-turnover-dial.md`.
- owner decision: "Test only, decide later", question dialog, round 6, 2026-12-08. Nothing is adopted by this entry.

## Hypothesis

On QQQ buy-and-hold with a 15% vol target, resizing monthly instead of weekly, or rounding the scale to steps of 0.5 instead of 0.25, or both, cuts the fills by half or more and lifts after-tax total return, with before-tax total return no lower than the reference and the drop limb still passing. Stated confidence: 50 (from the analysis file).

Rules (all `buyhold` with `vol_target: 0.15`, lookback 21, no other parameter changes). The stored rule resizes weekly, not daily (the analysis calls the cadence "daily"; the reference row is the weekly rule in force):

| Row | `vol_rebalance` | `vol_step` | Spec item |
|---|---|---|---|
| reference (stored rule, rerun on this code) | weekly (key absent) | 0.25 (key absent) | `{name: buyhold, vol_target: 0.15}` |
| V1 | monthly | 0.25 | `{..., vol_rebalance: monthly}` |
| V2 | weekly | 0.5 | `{..., vol_step: 0.5}` |
| V3 | monthly | 0.5 | `{..., vol_step: 0.5, vol_rebalance: monthly}` |

Monthly means the scale changes only on a calendar month's last session (`engine.strategies.VolTarget`, `rebalance="monthly"`, chunk 22.1); the keys are set per strategy item by the grid (chunk 22.2, `docs/specs/grid.md`).

## Metric

Per row, cost multiplier 1, benchmark SPY (window 1) or the S&P 500 price index (window 2), same dates, no costs: fills, total return before tax, after-tax total return at 24% (`config/costs.yaml`, `short_term_tax_rate`; open positions untaxed, as the grid reports it), a second after-tax figure with the whole gain taxed as if sold on the last day, `(end_equity - 0.24 * max(0, end_equity - start_equity)) / start_equity - 1`, worked out in this entry from `start_equity` and `end_equity` (no stored result changes), max drawdown, the drop ratio, the CVaR95 ratio and the gate verdict (`engine/grid.py`). Also reported, not gated: the Monte Carlo gate pass rate and the fragile mark at doubled costs. Part of any after-tax gain is deferral (less realised, more left open and untaxed); the whole-gain figure separates that out.

## Pass/fail numbers

Against the reference row of the same window, written before the run and not changed after it:

- Kill line: a variant is killed if its before-tax total return is below its window's reference row (any fall, however small; the size of the fall is printed so a near miss shows), or its max drawdown is above 0.75 x the benchmark's (the drop limb).
- Prediction (confidence 50): a variant that survives the kill line has fills at half the reference's or fewer, and after-tax total return above the reference's.
- The CVaR limb (ADR-0035) is reported and not killed on. The gate verdict is reported as the engine computes it.
- Reading, not adoption: a surviving variant is a reading for the owner. Acting on it needs a new ADR by the owner that supersedes the tax line of ADR-0025 ("tax never affects trades"), and the owner's word on whether the live account is taxable (`docs/ACCOUNT-FACTS.md`).

## Data window

- Window 1: spec `docs/checkins/2026-12-09a-grid.yaml`, a copy of `2026-12-08a-grid.yaml` (experiment 0026) with the strategies list changed. Data `data/verified/qqq_daily.csv`, benchmark `data/verified/spy_daily.csv`. Tuning window 2016-01-04 to 2024-12-02. Holdout 2024-12-03 to 2026-12-02: not run, not read. Cash earns zero, as 0014 and 0026 ran.
- Window 2: spec `docs/checkins/2026-12-09b-grid.yaml`, a copy of `2026-12-08b-grid.yaml` (experiment 0027) with the strategies list changed. Data `data/long/nasdaq100_daily.csv`, benchmark `data/long/sp500_price_daily.csv` (price only), cash at the T-bill rate (`data/long/rf_daily.csv`), `calendar: false`. Tuning window 1987-01-02 to 2015-12-31. Holdout (long history) 2016-01-01 to 2017-12-31: not run, not read.
- The two windows are not on the same cash basis (window 2 pays T-bill interest on idle cash and uses a price-only benchmark). Limits `config/limits.yaml`, costs `config/costs.yaml`.
- Planned commands: `python3 scripts/run_grid.py --spec docs/checkins/2026-12-09a-grid.yaml --experiment 0028 --out results/grid-0028a.json` and the same with `2026-12-09b-grid.yaml` and `results/grid-0028b.json`.

## Known biases (written before the run)

- Those of 0022, 0026 and 0027 apply unchanged (price only on window 2, cash at the full T-bill rate with no fee, open = previous close, the Nasdaq-100 index is not QQQ).
- The 15% rule was chosen after seeing it on both windows (0014, 0022), so neither window is independent of the rule family.
- After-tax figures reward deferral; hence the whole-gain figure.

## Result

Filled in after the run (chunk 22.4). Leave empty before.

- Date run:
- Command:
- Numbers:
- Pass or fail:
- Notes:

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

Per row, cost multiplier 1, benchmark SPY (window 1) or the S&P 500 price index (window 2), same dates, no costs: trades (fills), total return before tax, after-tax total return at 24% (`config/costs.yaml`, `short_term_tax_rate`; open positions untaxed, as the grid reports it), a second after-tax figure with the whole gain taxed as if sold on the last day, `(end_equity - 0.24 * max(0, end_equity - start_equity)) / start_equity - 1`, worked out in this entry from `start_equity` and `end_equity` (no stored result changes), max drawdown, the drop ratio, the CVaR95 ratio and the gate verdict (`engine/grid.py`). Also reported, not gated: the Monte Carlo gate pass rate and the fragile mark at doubled costs. Part of any after-tax gain is deferral (less realised, more left open and untaxed); the whole-gain figure separates that out.

## Pass/fail numbers

Against the reference row of the same window, written before the run and not changed after it:

- Kill line: a variant is killed if its before-tax total return is below its window's reference row (any fall, however small; the size of the fall is printed so a near miss shows), or its max drawdown is above 0.75 x the benchmark's (the drop limb).
- Prediction (confidence 50): a variant that survives the kill line has trades (fills) at half the reference's or fewer, and after-tax total return above the reference's.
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

- Date run: 2026-12-09
- Command: `python3 scripts/run_grid.py --spec docs/checkins/2026-12-09a-grid.yaml --experiment 0028 --out results/grid-0028a.json` (7 s) and the same with `2026-12-09b-grid.yaml` and `results/grid-0028b.json` (27 s), one after the other, on engine commit f06461a (`engine_dirty` false in both files). Holdout untouched in both.
- Attempt counts: the entry's count is 171 (six new attempts: V1, V2, V3 on two windows, plus 165 before, per `docs/experiments/README.md`). The engine records `meta.attempt_count` 4 in each result file (every combination is one attempt there, reference row included), 8 in all. The two reference rows are reruns of the stored rule (`results/grid-0014.json` results[3]: reproduced exactly, trades 116, total return 2.2121466016380404, after-tax 1.7317999537241713) and are not registered as trials. The 8 in the files and the 6 in the entry are both stated; the entry's 6 is the registered count.
- Numbers: the key is `trades` in the result file. "After-tax" is the grid's figure (realised gains taxed at 24%, open positions untaxed). "Whole-gain after-tax" taxes the full gain as if sold on the last day: `(end_equity - 0.24 * max(0, end_equity - start_equity)) / start_equity - 1`. Drop = max drawdown; drop ratio = drop / benchmark's drop; kill limb is drop ratio above 0.75. "Before-tax vs ref" is the variant's total return minus the window's reference row (positive means higher).

Window 1: 2016-01-04 to 2024-12-02, benchmark SPY (total return 2.4567, max drawdown 0.3379), cash at zero.

| Row | Trades | Before-tax total return | vs ref | After-tax | Whole-gain after-tax | Largest drop | Drop ratio | CVaR ratio | Gate (engine) | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| reference (weekly, 0.25) | 116 | 2.2121 | 0 | 1.7318 | 1.6812 | 0.1789 | 0.529 | 0.739 | fail (return limb) | reference |
| V1 (monthly, 0.25) | 51 | 2.2907 | +0.0785 | 1.8692 | 1.7409 | 0.2014 | 0.596 | 0.784 | fail (return and CVaR limbs) | survives the kill line |
| V2 (weekly, 0.5) | 83 | 1.9188 | -0.2933 | 1.4778 | 1.4583 | 0.1645 | 0.487 | 0.688 | fail (return limb) | killed (before-tax below reference) |
| V3 (monthly, 0.5) | 44 | 1.9119 | -0.3003 | 1.5314 | 1.4530 | 0.2014 | 0.596 | 0.765 | fail (return and CVaR limbs) | killed (before-tax below reference) |

Window 2: Nasdaq-100 long history, 1987-01-02 to 2015-12-31, benchmark S&P 500 price index (total return 7.2935, max drawdown 0.5678), cash at the T-bill rate.

| Row | Trades | Before-tax total return | vs ref | After-tax | Whole-gain after-tax | Largest drop | Drop ratio | CVaR ratio | Gate (engine) | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| reference (weekly, 0.25) | 339 | 24.2715 | 0 | 18.5163 | 18.4463 | 0.2549 | 0.449 | 0.672 | pass | reference |
| V1 (monthly, 0.25) | 172 | 20.8088 | -3.4626 | 16.0854 | 15.8147 | 0.2997 | 0.528 | 0.725 | pass | killed (before-tax below reference) |
| V2 (weekly, 0.5) | 202 | 14.8899 | -9.3816 | 11.3278 | 11.3163 | 0.1974 | 0.348 | 0.621 | pass | killed (before-tax below reference) |
| V3 (monthly, 0.5) | 116 | 13.6219 | -10.6496 | 10.4918 | 10.3526 | 0.2745 | 0.484 | 0.664 | pass | killed (before-tax below reference) |

Monte Carlo gate pass rate (reported, not gated): window 1 reference 0.353, V1 0.338, V2 0.291, V3 0.243; window 2 reference 0.766, V1 0.538, V2 0.768, V3 0.644. Fragile at doubled costs: window 1 not applicable (`fragile` is null: no row beats SPY at base costs, `engine/broker.py`); window 2, 0 of 4.

- Pass or fail, per variant against the kill line and the prediction (written before the run):
  - V1, window 1: survives the kill line (before-tax +0.0785 over the reference; drop ratio 0.596, under 0.75). Prediction met: trades 51 against half of 116 (58), after-tax 1.8692 above 1.7318. The whole-gain figure also rises (1.7409 against 1.6812), so the gain is not only deferral, though it is smaller (+0.060 against +0.138). Not clean: the CVaR limb (0.784, above 0.75) fails where the reference's passes (0.739); this is reported and not a kill.
  - V2, window 1: killed. Before-tax 0.2933 below the reference. Trades 83 are not half of 116, so the prediction fails too.
  - V3, window 1: killed. Before-tax 0.3003 below the reference. Trades 44 meet the half-or-fewer line, but the kill line applies first.
  - V1, V2, V3, window 2: all killed. Before-tax is 3.46, 9.38 and 10.65 below the reference. Trades are at half the reference's or fewer only for V3 (116 against 339); V1 (172, just above half of 339 = 169.5) and V2 (202) miss that line. The drop limb passes in every row.
  - Only one of six variant-windows survives, and it survives in one window and is killed by the same rule in the other (window 2 loses 3.46 of before-tax return). The two windows are not on the same cash basis and the rule family was chosen after seeing both windows (0014, 0022).
- Notes: engine gate and kill line differ: the kill line has two limbs (before-tax vs reference, drop ratio), the engine gate has three (return vs benchmark, drop ratio, CVaR ratio); both are shown. Window 1's reference already fails the engine gate on the return limb (SPY earned 2.4567), as in 0014.

## Nothing is adopted

This entry is a reading, not a change. No paper rule, `config/` file or limit changed under it (`config/` and `paper-config`'s rules are unchanged at the close of this chunk, and `config/candidates.yaml` is not edited). ADR-0025 ("tax never affects trades") is unchanged. Acting on V1 (or any variant) would need a new ADR by the owner that supersedes the tax line of ADR-0025, and the owner's word on whether the live account is taxable (`docs/ACCOUNT-FACTS.md`).

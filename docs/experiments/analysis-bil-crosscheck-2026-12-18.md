# The rule in force, idle cash at the rate file vs in real BIL bars (plan 23 chunk 23.4, closes A6)

Reference material, not a decision (ADR-0001). Tuning window only (2016-01-04 to 2024-12-02). Nothing here changes a rule, a limit or a plan file. Code and outputs: `scripts/bil_crosscheck.py`, `docs/checkins/2026-12-18a-bil-crosscheck-rate-file.yaml`, `docs/checkins/2026-12-18b-bil-crosscheck-bil-bars.yaml`, `results/analysis-bil-crosscheck-2026-12-18/` (`rate-file.json`, `bil-bars.json`).

**No attempt added (owner, round 18, 2026-12-17).** Answer to "does this cross-check count as an attempt": "No: analysis file, no attempt". It is a rerun of a registered rule on two cash bases, not a new rule. The count stays 177. No `docs/experiments/NNNN-*.md` was registered, `scripts/run_grid.py` was not used, and nothing was written as a top-level `results/grid-*.json` (so `engine/trials.py` does not read these files).

## Finding (A6)

| | Idle cash at the T-bill rate file | Idle share rotated into BIL bars |
|---|---|---|
| Total return | 2.3685 (236.85%) | 2.3293 (232.93%) |
| A year (CAGR) | 14.600% | 14.450% |
| Cash interest credited | $218.18 | none (BIL's own price path and dividends) |
| Fills | 116 | 232 (116 QQQ, 116 BIL) |
| Refusals | 1 | 3 |
| Largest drop (max drawdown) | 17.30% | 17.29% |
| End equity (start $2,000) | $6,737.01 | $6,658.67 |

**Difference (BIL bars minus rate file): -0.150 points a year. Inside A1's tolerance of 0.30 points a year.** In total return it is 0.039 (2.3685 vs 2.3293).

For context, the A1 check of the two cash series alone (`python3 scripts/bil_rate_check.py`, 2,243 daily returns, 8.91 years): BIL 1.776% a year, rate file 1.877%, difference -0.101 points a year, inside 0.30. The rule's gap (-0.150) is a little wider than the series gap (-0.101) because the BIL basis also pays for BIL's trades (below). The rate-file row reproduces experiment 0031 run 1, row 1 (`results/grid-0031a.json`): total return 2.3685072711, 14.600% a year.

## What was run

The rule in force: QQQ buy and hold with a 15% vol target, resized weekly, weight in steps of 0.25 (grid item `{name: buyhold, vol_target: 0.15}`). Same data and window as `docs/checkins/2026-12-17a-grid.yaml` (2016-01-04 to 2026-12-02 with `holdout_years: 2`, so the grid stops at the tuning end), capital $2,000, `config/limits.yaml`, `config/costs.yaml`, cost multiplier 1. Engine commit: the commit that adds this file (base `3bd52cd5` plus this chunk's own files; the engine change in `3bd52cd5` is the `out` fix below).

```
python3 scripts/bil_crosscheck.py     # runs both specs through engine.grid.load_spec / run_grid
python3 scripts/bil_rate_check.py     # the A1 figure above
```

- Arm 1 (`...rate-file.yaml`): `cash_rate: data/long/rf_daily.csv`, cash held overnight earns that day's rate.
- Arm 2 (`...bil-bars.yaml`): no `cash_rate`; `out: BIL` with `csv: {BIL: data/verified/bil_daily.csv}` (adjustment all, dividends counted). The rule is wrapped in `Rotate(rule, "BIL")` and run through `run_multi`: the share the rule does not hold is bought in BIL. The ledger of the run has 232 QQQ fills and 232 BIL fill events (checked).

Holdout untouched: both results carry `holdout_untouched: true` and `tuning_end: {QQQ: 2024-12-02}`. The BIL file ends 2024-12-02 (fetched with `--end 2024-12-02`). No sealed file was read.

## Known differences between the two arms

- **BIL trades cost something.** Every resize now also trades BIL (232 fills vs 116). BIL pays the file's one spread and slippage (0.5 bps half-spread, measured on SPY only, plus 1.0 bps assumed slippage), the same cost as QQQ. BIL's own spread is unmeasured and is likely tighter or looser than that; the A9 60-session check measures it.
- **BIL fees and dividends.** BIL's return is net of its expense fee. Dividends enter through the adjusted bars (adjustment all), so BIL's return is its price plus distributions, not the rate itself. The rate file has no fee.
- **Refusals: 3 vs 1.** The two extra are order refusals on the BIL basis; they were not examined further here.
- **Largest drop** is the same to 0.01 point, so the cash basis does not change the risk side of the rule.
- The doubled-cost run (reported in the JSON, `stressed`) is 2.3524 (rate file) and 2.2971 (BIL bars).

## Defect found

Before this chunk, `out:` on a `buyhold` item was silently ignored by `engine/grid.py` (the buyhold branch of `load_spec` hard-coded no `out`, so the spec loaded and ran as plain QQQ with idle cash at zero; a first run of arm 2 returned exactly grid-0030's 2.2112). Fixed in this chunk, commit `3bd52cd5` ("grid: buyhold takes out (rotate idle share into a second symbol)"), with tests in `tests/test_grid_buyhold_out.py`. No stored spec in `docs/checkins/` has `out` on a buyhold item, so no stored result changes meaning.

## Marking

Analysis only. No attempt added (owner, round 18, 2026-12-17). Supports plan 23 decision 3 (the forward simulation uses real BIL bars): the rule's history on BIL bars is 0.15 points a year under the rate-file basis, inside the 0.30 tolerance.

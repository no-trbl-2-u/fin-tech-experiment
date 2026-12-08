# Experiment 0027: QQQ hold with a vol target of 18%, 20%, 22% (Nasdaq-100 long history, 1987-2015)

- id: 0027
- date written: 2026-12-08 (before the run)
- status: shakedown (as 0022, the stand-in long-history window; only the owner decides `counts`)
- grid size: 3
- attempt count so far: 165 (162 after 0026, plus these 3). Owner approval: question dialog 2026-12-08, round 6, "Run all 6 ... on both history windows, 6 attempts".
- source of the idea: `docs/experiments/analysis-loop-tightening-2026-12-08.md`, section "1. Test a higher vol target".
- pair: 0026 is the same three values on the 2016-2024 ETF window.

## Hypothesis

QQQ buy-and-hold with a volatility target between 18% and 22% passes the gate's return limb and drop limb on 2016-2024 (0026) and on the Nasdaq-100 window (here). Stated confidence: 55 (from the analysis file).

Rule: `{name: buyhold, vol_target: X}` with X in {0.18, 0.20, 0.22}; the engine's existing rule (hold, scaled by min(1, X / realised 21-day vol), 25% steps, weekly). No other parameter changes. Reference rows are not re-run: QQQ hold and QQQ hold +vt15 are stored in `results/grid-0022.json`.

## Basis (same as 0022, stated plainly)

- Both legs are price only: the strategy asset is the Nasdaq-100 price index (FRED, `data/long/nasdaq100_daily.csv`) and the benchmark is the S&P 500 price index (`data/long/sp500_price_daily.csv`, Yahoo ^GSPC).
- Cash earns the 1-month T-bill rate (`data/long/rf_daily.csv`). Window 1 (0026) runs with cash at zero, as 0014 did, so the two windows are not on the same cash basis: a vol-target rule holds cash part of the time, so it gains from the T-bill rate here and not there.
- Warmup: the window starts 1987-01-02; the Nasdaq-100 file's first year is read by the signals and never scored.
- The status stays `shakedown` because 0022, the experiment this one mirrors, used it for the same stand-in data (a pre-2016 index series, not the held-out ETF); the choice is queued for the owner.

## Pass/fail numbers

The charter's gate (`CHARTER.md` s1, ADR-0019, ADR-0035), per value of X, cost multiplier 1, benchmark the S&P 500 price index buy and hold over the same dates, no costs:

- Return limb: total return >= the benchmark's (0 points behind).
- Drop limb: max drawdown <= 0.75 x the benchmark's.
- CVaR limb: CVaR95 <= 0.75 x the benchmark's (ADR-0035).

Hypothesis passes on this window if at least one value passes all three limbs (the return and drop limbs are the stated test; CVaR is reported and also gated, as in 0022). Also reported, not gated: after tax at 24%, Monte Carlo gate pass rate, the fragile mark at doubled costs.

Kill line (for the pair 0026 and 0027): no value passes both windows, or every value that passes is marked fragile at doubled costs.

## Known biases (written before the run)

Those of 0022 apply unchanged:

- Price only on both legs; the S&P 500 paid more dividends than the Nasdaq-100, so the price-only benchmark is understated by more than the strategy's asset (biases for every QQQ setting, about 1 to 2 points a year).
- Cash at the full T-bill rate with no fee: biases for the vol-target rules against QQQ hold.
- Open = previous close; no overnight gap. The doubled-cost run is the sensitivity.
- The Nasdaq-100 index is not QQQ (no fund fee; QQQ started 1999).
- The three values were chosen after seeing the 15% rule on 2016-2024 and on this window (0022: +vt15 passed, drop ratio 0.449, return 11.8%/yr vs 7.6%). This window is therefore not independent of the choice of the rule family.

## Data window

- Data files: `data/long/nasdaq100_daily.csv`, `data/long/sp500_price_daily.csv`, `data/long/rf_daily.csv`.
- Tuning window: 1987-01-02 to 2015-12-31 (spec window end 2017-12-31 less `holdout_years: 2`).
- Holdout (long history): 2016-01-01 to 2017-12-31. Not run, not read. Nothing after 2015-12-31 is stored in the S&P 500 file.
- Spec: `docs/checkins/2026-12-08b-grid.yaml`, a copy of `2026-12-06b-grid.yaml` (experiment 0022) with only the strategies list changed. Limits `config/limits.yaml`, costs `config/costs.yaml`.

## Result

Filled in after the run. Leave empty before.

- Date run:
- Command:
- Numbers:
- Pass or fail:
- Notes:

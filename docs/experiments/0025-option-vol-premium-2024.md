# Experiment 0025: a volatility premium for the option model, fitted on early 2024 and checked on late 2024

- id: 0025
- date written: 2026-12-06
- status: shakedown (a fit and re-check of the option price model, plan 05.6; no rule, no new attempt)
- attempt count so far: 159 (unchanged)

## Hypothesis

One volatility premium over realised volatility (times `1 + p`, or plus `p` points), fitted on the February-June 2024 expiries of the 0024 check set, puts the model within the half spread (6.3%) of Alpaca's free option bars in the median, for calls and for puts, on the July-November expiries it was not fitted on (A6, plan 05).

## Metric

Per contract and day: gap = (option bar close - model) / model, as in 0024. Per half and per right: the median gap. A6 passes when the larger of |call median| and |put median| on the July-November half is 6.3% or less. Also reported: the median absolute gap and the share of days inside the half spread.

How the setting is chosen (`scripts/fetch_option_bars.py --fit`; `results/option-vol-premium-fit-2024.json`):

- For each trailing window (10, 20, 30, 40, 60 days) and each kind (`mult`: realised x (1 + p), p from 0 to 1 in steps of 0.0025; `add`: realised + p, p from 0 to 0.10 in steps of 0.00025), the premium that makes the larger of the February-June call and put median gaps smallest.
- Across those ten, among the ones within the half spread on February-June, the smallest February-June median absolute gap. The July-November half never chooses.
- Honesty note: a rough exploration grid, with both halves' numbers printed, was looked at before this rule was written down. The rule picks on the first half only; the reader should still weigh that the rule was written by someone who had seen the second half.

The re-check is `scripts/fetch_option_bars.py --compare` at the chosen setting: `results/option-model-check-2024-volprem.json`.

## Data window

- The 0024 set, unchanged and not re-fetched: 20 SPY contracts, a call and a put per monthly expiry February to November 2024, each from 60 to 30 days before expiry; 377 contract-days with prices (the February pair has none). `data/options/`.
- Fit half: March-June expiries, 170 contract-days (86 call, 84 put). Out-of-sample half: July-November expiries, 207 contract-days (101 call, 106 put).
- Rate: the daily T-bill rate in `data/long/rf_daily.csv`, as the model uses it in a run (plan 05 "Decisions made upfront").
- No date after 2024-12-02 was read (holdout, ADR-0039).

## Result

### First: 0024 ran at rate 0

0024's numbers come from `--compare` with no `--rate`, so the model priced at a 0% rate while 2024 T-bills paid about 5%. Re-running 0024's setting (20 days, no premium) reproduces its numbers exactly at rate 0. At the T-bill rate, the same setting gives a very different picture:

| 20 days, no premium | Calls median | Puts median | Median abs gap | Days inside 6.3% |
|---|---|---|---|---|
| Rate 0 (as published in 0024) | +18.2% | -0.1% | 18.7% | 21% |
| T-bill rate | +4.3% | +19.7% | n/a | n/a |
| T-bill rate, Jul-Nov half only | +4.5% | +35.5% | 23.3% | 19% |

So 0024's "the market charges more for calls" was mostly the missing rate (a 0% rate makes a model call cheap and a model put dear). With the rate in, the model is near the market on calls and cheap on puts. The `--compare` default is now the T-bill file (`--rate 0` for the old behaviour).

At rate 0 no premium fits: the best setting per window leaves calls about +14% and puts about -15% on February-June. One number cannot move calls and puts in opposite directions.

### The fit (T-bill rate)

| Window | Kind | Premium | Feb-Jun calls / puts | Feb-Jun abs gap | Jul-Nov calls / puts | Jul-Nov worst median | Jul-Nov worst median at premium 0 |
|---|---|---|---|---|---|---|---|
| 10 | mult | 0.08 | -1.9% / +2.1% | 12.4% | +6.0% / +44.9% | 44.9% | 60.5% |
| 10 | add | 0.975 pts | -1.8% / +2.0% | 11.9% | +4.3% / +40.4% | 40.4% | 60.5% |
| 20 | mult | 0.1025 | -1.7% / +1.9% | 9.6% | -0.9% / +19.4% | 19.4% | 35.5% |
| 20 | add | 1.225 pts | -2.0% / +1.9% | 8.9% | -0.5% / +18.2% | 18.2% | 35.5% |
| 30 | mult | 0.09 | -1.7% / +1.8% | 7.4% | -1.7% / +16.5% | 16.5% | 28.5% |
| 30 | add | 1.025 pts | -2.0% / +1.8% | 7.2% | -1.7% / +15.1% | 15.1% | 28.5% |
| 40 | mult | 0.11 | -1.8% / +1.7% | 6.8% | -4.5% / +2.3% | 4.5% | 23.6% |
| 40 | add | 1.25 pts | -2.0% / +1.8% | 6.2% | -4.8% / +5.7% | 5.7% | 23.6% |
| 60 | mult | 0.13 | -2.1% / +1.9% | 5.5% | -7.2% / -2.7% | 7.2% | 14.1% |
| **60** | **add** | **1.425 pts** | **-2.0% / +2.0%** | **5.45%** | **-6.65% / -0.66%** | **6.65%** | **14.1%** |

Chosen on February-June: 60 days, plus 1.425 volatility points (smallest first-half median absolute gap, 5.45%; 60-day `mult` is 5.47%).

### The re-check at the chosen setting (`--compare`, 60 days, +1.425 points, T-bill rate)

| Measure | Feb-Jun (fit) | Jul-Nov (out of sample) | All 377 days |
|---|---|---|---|
| Median gap, calls | -2.0% | **-6.65%** | -3.8% |
| Median gap, puts | +2.0% | **-0.66%** | +1.2% |
| Median absolute gap | 5.45% | 9.3% | 7.2% |
| Days inside the half spread | 56% | 33% | 43% |
| Quartiles of the gap | | | -8.0% to +5.6% |

Against the shipped setting (20 days, no premium, T-bill rate) on July-November: worst median 35.5% to 6.65%, median absolute gap 23.3% to 9.3%, days inside the spread 19% to 33%. Against 60 days with no premium on July-November: worst median 14.1% to 6.65%, days inside unchanged at 33%, median absolute gap 8.6% to 9.3% (slightly worse).

## What it means

- **A6 is not met.** On July-November the call median misses by 6.65%, 0.35 points outside the 6.3% half spread; puts are inside. No setting chosen on the first half alone brings both inside on the second half. (A 40-day window would have, at 4.5% worst; it was not the first half's pick, and choosing it now would grade the fit on its own days.)
- The sign of the remaining miss is the safe one: on late-2024 calls the model is 6.65% dearer than the bar close, so a simulated call buy pays more than the market did, not less. Under the old setting the model was 35% cheap on late-2024 puts, which would have flattered put buyers.
- The premium is small and stable: every window's first-half fit lands at about +1 to +1.4 points (or 8-13% of realised volatility). The window matters more than the premium: longer windows track the market much better out of sample.
- The first half balances calls at -2% and puts at +2%. That tilt is the one SPY's dividend (about 1.3% a year, not in the model) would leave; a single volatility number cannot remove it.
- A daily bar close is a last trade, often stale on thin contracts, so part of every gap is noise (as in 0024). This is one underlying over nine months.

## Next

- The config now prices at 60 days plus 1.425 points (`config/options.yaml`, marked as fitted assumptions; `engine.options.OPTION_MODEL` 2): it clearly improves on no premium out of sample on the A6 measure and errs on the conservative side. Logged as `[needs-user-call]` in `plan/AUDIT.md`.
- Chunk 05.6 is parked, not closed. ADR-0040 says that when the model misses by more than the spread, the model itself changes, not just its input; which change (the dividend, a skew by moneyness, a different volatility source, or accepting a 6.65% call miss) is the owner's call. Option backtests stay out of evidence until A6 passes.

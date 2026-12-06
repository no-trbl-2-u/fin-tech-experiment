# Experiment 0024: option model against Alpaca's free option data, 2024

- id: 0024
- date written: 2026-12-06
- status: shakedown (a check of the option price model, plan 05.5; no rule, no new attempt)
- attempt count so far: 159 (unchanged)
- correction (2026-12-06): this check ran at a 0% rate, not the T-bill rate the hypothesis names (`--compare` was run without `--rate`). At the T-bill rate the same setting gives calls +4.3% and puts +19.7%: the miss is mostly on puts, not calls. See experiment 0025, "First: 0024 ran at rate 0". The numbers and reading below are left as first written.

## Hypothesis

The option model (`engine/options.py`: Black-Scholes on SPY's close, trailing 20-day realised volatility, T-bill rate) lands within the half spread (6.3%, `config/options.yaml`) of the market's price on most days. ADR-0040 says a miss larger than the spread means the model or its volatility input changes.

## Metric

Per contract and day: gap = (option bar close - model) / model. Median, quartiles, median absolute gap, and the share of days inside the half spread. Script: `scripts/fetch_option_bars.py --compare`; output `results/option-model-check-2024.json`.

## Data window

- 20 SPY contracts (a call and a put per monthly expiry, February to November 2024), strike nearest SPY's unadjusted close 45 days before expiry, each read from 60 to 30 days before expiry: 377 contract-days. `data/options/` (meta in `data/options/meta.json`).
- Source: Alpaca historical option bars, free indicative feed, fetched 2026-12-06 with the owner's paper keys from the environment. Daily bar close, not a quote: the free plan has no historical quotes.
- No date after 2024-12-02 was requested or read (holdout, ADR-0039).

## Result

| Measure | Value |
|---|---|
| Median gap (market - model) | +12.5% |
| Quartiles | -4.5% to +39.2% |
| Median absolute gap | 18.7% |
| Days inside the half spread (6.3%) | 21% |
| Median gap, calls | +18.2% |
| Median gap, puts | -0.1% |

## What it means

- The model misses by more than the spread, so ADR-0040's "what would change this" is met: the model or its volatility input should change before any option strategy is tested on it.
- The miss is one-sided on calls: the market charges more than the model. The usual cause is that implied volatility sits above realised volatility (buyers pay for insurance), and a 20-day realised window misses that.
- Puts sit near the model in the median, with a wide spread.
- As built, a simulated option buy at the far side (model + 6.3%) is still cheaper than the market on most call days: backtests would flatter call buyers. That is the opposite of what ADR-0040 intended.
- A daily bar close is a last trade, often stale on thin contracts, so part of the spread is noise. The direction on calls is not.

## Next

No rule changed. A follow-up chunk is proposed for the owner's review (`plan/AUDIT.md`, `[needs-user-call]`): raise the volatility input (for example a fixed premium over realised volatility, fitted on these 2024 days and re-checked), then re-run this check. Until then, option backtests are not used as evidence.

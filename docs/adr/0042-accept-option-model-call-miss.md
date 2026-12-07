# ADR-0042: The option model stays as fitted; its 2024 call miss is accepted

- Status: Proposed
- Date: 2026-12-07
- Decided by: owner (answer in `/oversight`, 2026-12-07); awaiting the owner's Accepted

## Context

ADR-0040 says the model is changed if it misses Alpaca's free option bars by more than the half spread. Plan 05.6 fitted a volatility input (60-day realised volatility plus 1.425 points, `OPTION_MODEL` 2) on the February-June 2024 expiries. On the July-November expiries it was not fitted on, the median miss is -6.65% for calls and -0.66% for puts, against a bar of 6.3%. Calls miss by 0.35 points. The 05.6 builder parked the chunk for the owner.

## Decision

Keep the fitted model and count A6 (plan 05) as met with the call miss on record. No dividend, skew or other model change for now.

## Options considered

- Accept the call miss (chosen): the miss makes simulated calls dearer than the market, the safer direction for a buyer, and 0.35 points is small next to the spread of 207 contract-days.
- Add SPY's dividend yield to the model and re-check: the textbook cause of call overpricing; a few hours of work, and it might still miss.
- Hold the chunk until later: option backtests stay out of the evidence meanwhile.

## Evidence

- `docs/experiments/0025-option-vol-premium-2024.md`, `results/option-model-check-2024-volprem.json`: the out-of-sample miss.
- `docs/experiments/0024-option-model-check-2024.md`: the first check, which ran at a 0% rate.
- Weak: 20 contracts, one year, daily bar closes rather than quotes. The fit's author had seen the second half's numbers before writing the selection rule (0025, honesty note).

## Consequences

- Plan spec 05 is complete. Option backtests can be used as evidence, with simulated calls priced about 6.65% above the 2024 market in the median.
- A strategy whose edge depends on call prices within a few percent is not trusted on this model alone.

## What would change this

- Paper option fills that show the model off by more than the half spread.
- A free source of historical option quotes showing a larger miss.
- An options strategy reaching the finalist stage (re-check before the holdout).

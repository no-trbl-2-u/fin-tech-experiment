# ADR-0035: Loss spikes are measured by CVaR95; the gate adds a CVaR95 limb

- Status: Accepted (owner, 2026-12-06)
- Date: 2026-12-06
- Decided by: owner
- Supersedes: part of ADR-0019 (the drawdown limb is no longer the only loss test)

## Context

The charter's goal is the highest gains with the least loss spikes. Today the only loss test is max drawdown. Max drawdown rests on one crash, so it is noisy. The audit of 2026-12-05 found that the two leading rules disagree across loss measures. The trend rule wins on max drawdown and loses on the Ulcer index.

## Decision

- "Beat" now has three limbs. All are after costs and over the same dates as SPY:
  1. Return at least SPY's (unchanged).
  2. Max drawdown at most 0.75 × SPY's (unchanged; now called the ceiling).
  3. New: CVaR95 of daily returns at most 0.75 × SPY's CVaR95. CVaR95 is the mean of the worst 5% of days.
- Reported beside every verdict, not gated: rolling 21-day CVaR95, Ulcer index, worst 21-day return, longest time under water, Calmar ratio.
- Rules are ranked on the same set.

## Options considered

- Max drawdown only (status quo): one-episode, noisy.
- CVaR95 as the main test with max drawdown as the ceiling (chosen).
- Ulcer index alone.
- Pass 2 of 3 measures.
- CVaR limit: 0.75 × SPY (chosen), 1.0 × SPY, or ranking only.

## Evidence

- `docs/experiments/analysis-audit-2026-12-05.md`, gate stream in `results/analysis-audit-2026-12-05/workflow-result.json`. Over 2016-01-04 to 2024-12-02, CVaR95 is 2.03% for QQQ hold + 15% vol target, 2.65% for QQQ weekly trend 26 and 2.74% for SPY (confidence 75; the verifier did not re-derive the loss table).
- CVaR uses every bad day, not one episode, so it needs less data to judge. This is a general statistical point, not measured here.

## Consequences

- The rule in force sits at 0.74 × SPY's CVaR95, just inside the limit. The trend rule (0.97 ×) fails the new limb.
- `engine/metrics.py` and the grid verdict need CVaR95 and the reported set (plan spec 18).

## What would change this

CVaR95 turning out unstable across sub-periods; or the owner choosing another loss measure.

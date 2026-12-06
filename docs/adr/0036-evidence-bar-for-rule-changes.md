# ADR-0036: The daily loop changes a paper rule only past an evidence bar

- Status: Accepted (owner, 2026-12-06)
- Date: 2026-12-06
- Decided by: owner
- Supersedes: "Claude changes the paper-trading strategy rules freely, every day" in ADR-0030. The daily cadence, the holdout rule and the logging in ADR-0030 stay.

## Context

The audit of 2026-12-05 tested the repo's pick-the-best step on prices with no edge. It still passed the gate in 19-30% of runs. On the same data, chasing the leader among 8 candidates switched rules about 19 times a year and trailed SPY. A change made on judgement cannot be told apart from luck.

## Decision

A challenger rule replaces the rule in force only if all of these hold:

1. It has at least 60 forward sessions of results.
2. The rule in force has been in place at least 20 sessions.
3. No more than 1 change in any 20 sessions.
4. The challenger's Deflated Sharpe Ratio is at least 0.95, using the trial count N from the trial registry.
5. It beats a shadow "never change" baseline over the same sessions.
6. It is not marked fragile at 2× costs.

Every rule the loop scores is written to an append-only trial registry. The registry gives N and the effective N.

The owner can override with a flag; each override is logged. Claude still runs the loop daily and logs every keep or change with its numbers.

## Options considered

- Keep ADR-0030 as is (no gate).
- Evidence bar and change budget (chosen).
- Freeze the rule until the 3-month review.

## Evidence

- Loop stream of `results/analysis-audit-2026-12-05/workflow-result.json`: false-pass rates on zero-edge data, the forward leader-chasing simulation, and the luck test with daily peeking. The verifier did not re-run these simulations, so read them as an order of magnitude (confidence 60).
- Bailey and López de Prado (2014), "The Deflated Sharpe Ratio", Journal of Portfolio Management 40(5).

## Consequences

- No rule change can happen before about 60 forward sessions; the first is possible around early March 2027.
- Needs the trial registry, `engine/overfit.py` and the gate in the loop's decision step (plan spec 15).

## What would change this

The bar blocking every challenger for a long time while the shadow baseline shows a better rule was available; or a cheaper test with the same false-pass rate.

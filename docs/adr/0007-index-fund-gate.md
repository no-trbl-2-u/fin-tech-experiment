# ADR-0007: No real money until the system matches the S&P 500 with smaller drops

- Status: Accepted (owner, 2026-12-04)
- Date: 2026-12-02
- Decided by: owner

## Context

The owner said: "I'm not trading a dime until we beat the index funds", and that success in the simulator and in paper trading must be measured against the index fund.

## Decision

The benchmark is an S&P 500 fund (SPY or VOO). A strategy passes a stage only if, after costs and over the same dates, its return is about equal to the benchmark's and its largest drop (max drawdown) is clearly smaller. This applies to the historical simulator, the AI stage and paper trading. No real money moves until it passes. If no strategy ever passes, testing continues with no money.

## Options considered

- Benchmark: S&P 500 (chosen; Claude's favourite, confidence 80, for data and comparability); total US market; Nasdaq-100.
- Meaning of "beat": higher return after costs; same return, smaller drops (chosen); higher return and smaller drops.
- If never: hold the index instead; keep testing, no money (chosen); stop entirely.

## Evidence

- `research/verify/V5-strategy-edge.md` (d): Faber trend rule 1901-2012, 10.18% vs 9.32% a year, max drawdown 42.24% vs 83.66% (confidence 93). Evidence that this bar has been met by a simple rule over history. Performance since 2012 is unverified.
- `research/verify/V5-strategy-edge.md` (g): no public AI agent found beating buy-and-hold after costs over six months or more.

## Consequences

- Every experiment entry reports return and max drawdown for the strategy and for SPY over the same window.
- The exact numbers ("about equal", "clearly smaller", the test window) are set in the charter (Q9).
- ADR-0002's yardstick ("ahead of a savings account") is now weaker than this gate. See Q8.
- Real trading may never start. That outcome was chosen in advance.

## What would change this

The owner redefining success in a new ADR.

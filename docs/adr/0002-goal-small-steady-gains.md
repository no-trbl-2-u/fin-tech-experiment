# ADR-0002: The goal is small, steady gains

- Status: Accepted (owner, 2026-12-04); its yardstick (savings account) is superseded by ADR-0018
- Date: 2026-12-02
- Decided by: owner

## Context

Round 0 asked what the experiment should achieve in its first year. The goal sets the benchmark, the kind of strategy and how much risk is in scope.

## Decision

The goal is small, steady gains: ending the first year ahead of a savings account. The money is spare, is never needed back, and losing all of it would affect nothing else.

## Options considered

- Learn first, gains second. Claude's favourite, because it is the goal the evidence says is most likely to be met. Not chosen.
- Small, steady gains. Chosen by the owner.
- Beat the market. Not chosen.

## Evidence

- `research/verify/V5-strategy-edge.md`: no public record found of an AI agent beating buy-and-hold after costs over six months or more; base rates for retail day traders are poor.
- `research/raw/42-index-baseline.md`: the index-fund baseline this goal will be measured beside.

## Consequences

- Points toward slow, low-cost, rule-based approaches. Round 2 decides scope.
- Two yardsticks are needed in the charter: a savings rate (the goal) and an index fund (what doing nothing would have earned). The system can meet the goal and still trail the index fund.
- The owner's wish for fast, unattended reaction to news pulls against this goal. Round 2 has to reconcile them.

## What would change this

The owner's answers in rounds 1 and 2, or simulator results showing the goal is not reachable within the agreed limits.

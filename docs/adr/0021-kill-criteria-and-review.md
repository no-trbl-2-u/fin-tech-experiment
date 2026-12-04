# ADR-0021: Stake stop, review date and early-warning signs

- Status: Accepted (owner, 2026-12-04)
- Date: 2026-12-03
- Decided by: owner

## Context

RULES 23 and 24 require a pre-mortem and stop conditions agreed before starting.

## Decision

- Stake stop: $125 lost on the first $500 real stake sends trading back to paper. That is 25% of the stake; recovering it would need +33%.
- Review: 3 months after the charter is signed. If nothing has passed the gate by then, the project is re-scoped: assets, strategies or gate change by a new ADR. This refines ADR-0007's "keep testing".
- Early-warning signs, from the owner's top two pre-mortem themes:
  1. Engine or AI not good enough. Sign: no engine or AI improvement shipped in a month. Stop: pause new strategies until it is fixed.
  2. Drift. Signs: a check-in week with no review; no pass by the review date. Stop: a forced review, at which the owner decides to continue, re-scope or stop.

## Options considered

- Stake stop: $125 (chosen), $250, only the $2,000 total stop.
- Review: 3 (chosen), 6, 12 months.
- At review: continue; re-scope (chosen); stop; decide then.

## Evidence

`docs/interview/round-3.md` (pre-mortem answers); recovery maths in `docs/GLOSSARY.md`; ADR-0005.

## Consequences

- The charter's kill criteria name these signs.
- The check-in records whether each sign is present.
- The $2,000 permanent stop (ADR-0005) is unchanged.

## What would change this

A new ADR from the owner.

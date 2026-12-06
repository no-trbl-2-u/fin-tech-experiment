# ADR-0019: Gate numbers: match the S&P 500, with at most 75% of its largest drop

- Status: Accepted (owner, 2026-12-04); the loss test is widened by ADR-0035
- Date: 2026-12-03
- Decided by: owner

## Context

ADR-0007 said "about equal return, clearly smaller drops". Q9 asked for numbers.

## Decision

A strategy passes a stage only if, after costs and over the same dates:
- its return is at least the S&P 500 fund's (0 points behind), and
- its largest drop is at most 75% of the fund's largest drop.

The newest 2 of 5 years of data are held back. The check-in dashboard shows only the tuning years. The held-back years are used once, on the one finalist the owner picks.

## Options considered

- Return gap: 0 (chosen), 1, 2, 3 points.
- Drop ratio: 90%, 75% (chosen), 50%.
- Holdout: 1, 2 (chosen; Claude's favourite, confidence 45), 3 of 5 years.

## Evidence

- `research/verify/V5-strategy-edge.md` (d): Faber 1901-2012 was 0.86 points ahead with a 50.5% drop ratio, so it passes this gate (confidence 93). Results since 2012 are unverified.
- Shakedown 0002 (unverified data): the trend rule was 7.29 points behind with a 71% drop ratio. It fails on return.

## Consequences

- A strict bar: both conditions at once. Real money may never start (ADR-0007 accepted this).
- Every experiment entry states both numbers before the run.
- Test window length is still open (Q9).

## What would change this

The owner loosening the bar by a new ADR, before a counted run.

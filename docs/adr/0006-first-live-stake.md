# ADR-0006: First live stake $500, after at least one month of paper trading

- Status: Accepted (owner, 2026-12-04); the paper stage's role partly superseded by ADR-0037
- Date: 2026-12-02
- Decided by: owner

## Context

Round 1 asked how much of the $2,000 goes in first and how long paper trading runs before that.

## Decision

The first live stake is $500. Real money is used only after at least one month of paper trading on Alpaca, and only once the index gate in ADR-0007 is passed.

## Options considered

- Stake: $200, $500 (chosen), $2,000.
- Paper period: 1 month (chosen), 3 months (Claude's favourite, confidence 60, because a slow strategy trades rarely in 20 days), 6 months.

## Evidence

- `research/practitioner-pass.md` line 20: shorting needs $2,000, so it is out at a $500 stake.
- `research/verify/V5-strategy-edge.md`: Alpaca paper fills are simulated from quotes and flatter results (also ADR-0004).

## Consequences

- No shorting with the first stake.
- One month is a minimum. ADR-0007 can hold real money back for longer.

## What would change this

Paper results too few to judge after one month; the owner's choice in a new ADR.

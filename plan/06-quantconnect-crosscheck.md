# 06 — QuantConnect re-run for a finalist

> A finalist's rules can be re-run on QuantConnect and compared
> with our own backtest.

## Why

ADR-0026: finalists only are re-run on QuantConnect as an
independent backtest, with no account link and no order
permission. No code or spec exists (checked 2026-12-04;
`plan/CURRENT-STATE.md` item D). It is needed before the
holdout is used on a finalist.

## Design

- A written procedure and a port of the rule to QuantConnect's
  Python, kept in the repo. No account link. No orders.
- The comparison reports the gap in return and in largest
  drop. A large gap blocks the finalist until explained
  (ADR-0026).
- The holdout dates are never sent to QuantConnect.

## Contracts

- `docs/specs/quantconnect-crosscheck.md`.

## Acceptance

- **A1** `docs/specs/quantconnect-crosscheck.md` gives the
  procedure and what counts as a large gap.
- **A2** One existing control rule is ported and its
  QuantConnect result is recorded beside ours in
  `docs/experiments/`.

## Open questions

- Answered by the owner in round 5 (2026-12-06,
  `docs/interview/round-5.md`, ADR-0041, Proposed):
  - Cost: QuantConnect's free cloud, $0. Claude writes the
    port; the owner pastes and runs it (about 10 minutes per
    finalist) and hands back the result.
  - Gap: more than 1 point a year of return, or more than 3
    points of largest drop, blocks a finalist until explained.
    Both limits are dashboard knobs.
- None left open.

## Chunks
Measure: 2 open · 0 closed · next A3

Not chunked yet.

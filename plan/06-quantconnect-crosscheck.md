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

- QuantConnect's cost. ADR-0026 says it was not checked, and
  `CHARTER.md` s3 allows free data and hosting only.
- What size of gap blocks a finalist.

## Chunks
Measure: 2 open · 0 closed · next A3

Not chunked yet.

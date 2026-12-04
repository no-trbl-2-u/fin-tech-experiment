# 05 — A simple options fill model

> The simulator can fill an option order with a simple model of
> our own.

## Why

Options are in scope for simulation and paper (ADR-0010), and
ADR-0023 chose a simple fill model of our own. The governor
knows the x100 multiplier, but `engine/broker.py` has no option
fills (checked 2026-12-04; `plan/CURRENT-STATE.md` item B).

## Design

- Write `docs/specs/options-fill.md` first, then the model.
- Options on ANT stay refused by the governor (ADR-0003).
- No option price data is fetched until its source is decided.

## Contracts

- `docs/specs/options-fill.md`.

## Acceptance

- **A1** `docs/specs/options-fill.md` states the model: what
  price an option fills at, what it costs, and what happens at
  expiry.
- **A2** `SimBroker` fills a long call and a long put per the
  spec, through the governor, with the fills in the ledger.

## Open questions

- The fill details. `plan/CURRENT-STATE.md` lists "the options
  fill details" as not covered by any ADR or spec and says to
  ask the owner. A1 cannot close until the owner answers.
- Where option prices come from, within "free data only"
  (`CHARTER.md` s3).

## Chunks
Measure: 2 open · 0 closed · next A3

Not chunked yet.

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

- Answered by the owner in round 5 (2026-12-06,
  `docs/interview/round-5.md`, ADR-0040, Proposed):
  - Prices: a model price for long backtests, checked against
    Alpaca's free indicative quotes (from February 2024, none
    after 2024-12-02).
  - Fills: buy at the ask, sell at the bid, plus fees; the
    fill point is a dashboard knob, far side by default.
  - Expiry: in the money pays the difference x 100; out of the
    money expires at $0. Fees: no commission, per-contract
    regulatory fees only.
- None left open.

## Chunks
Measure: 2 open · 0 closed · next A3

Not chunked yet.

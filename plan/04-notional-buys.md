# 04 — Notional buys on Alpaca paper

> A fractional buy on the paper account spends the dollars the
> simulator would, so paper results can be compared with it.

## Why

`plan/CURRENT-STATE.md` item G (from experiment 0005): the
simulator fills what the cash buys when the open is higher than
the signal close, but `engine/alpaca_adapter.py` still sends
quantity orders (checked 2026-12-04). Paper and simulation
then differ for a reason that is not the strategy.

## Design

- Fractional market buys go to Alpaca as notional (dollar)
  orders. Sells and whole-share orders stay quantity orders.
- The governor checks the order before it is sent, as now.
- Look up the current alpaca-py docs for notional orders
  before writing the request.
- Paper only. The adapter keeps refusing any mode but paper.

## Contracts

- `docs/specs/alpaca-adapter.md`, updated in the same pull
  request.

## Acceptance

- **A1** A fractional buy is sent as a notional market order,
  proven against the fake client in `tests/`.
- **A2** Sells, whole-share orders and crypto orders are sent
  as before.
- **A3** The ledger records the fill with quantity and price,
  and reconciliation still passes on a test ledger.

## Open questions

(None.)

## Chunks
Measure: 3 open · 0 closed · next A4

Not chunked yet.

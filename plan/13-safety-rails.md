# 13 — Safety rails before any real money

> The stops, the kill switch and the release gate that a live
> adapter will lean on exist and are tested, while everything
> is still paper.

## Why

Research (`research/pitch-sweep-2026-12-04/`, topics 33, 34,
37, 39, 40): the worst automated-trading failures came from
releases and missing limits, not from strategy, and those are
in the builder's control. Checked 2026-12-04
(`docs/specs/governor.md`, "Differences from the ADRs"):

- The permanent stop does not latch. ADR-0005 says the
  experiment "stops for good"; today buys resume if the
  account recovers.
- The kill-switch design is not chosen (ADR-0022;
  `engine/stop.py` calls itself a building block).
- Nothing stops a change to order-placing code from merging
  by itself: the hold rule holds plots only (ADR-0033).

This spec builds what is already decided. It does not build
the live adapter (`CHARTER.md` s9: the owner's ADR).

## Design

- **Latch.** Once the permanent stop is hit, a record in the
  ledger keeps the governor refusing opening orders until the
  owner clears it. Needs the owner's answer first (below).
- **Release gate.** A pull request that changes a file able to
  place or refuse an order (`engine/governor.py`,
  `engine/stop.py`, `engine/alpaca_adapter.py`,
  `engine/broker.py`, `scripts/daily_paper_run.py`) is held
  for the owner, like a plot.
- **Pre-trade checks.** A table in `docs/specs/governor.md`
  mapping each check a broker runs before sending an order
  (size, price, credit, duplicates) to the governor rule that
  covers it, or to "missing".
- **Halt drill.** A test that sets the STOP flag in a paper run
  and proves no order leaves.

Decisions made upfront (do not ask):

- `config/limits.yaml` is read, never edited.

## Contracts

- `docs/specs/governor.md`, `docs/specs/pr-hold.md`.

## Acceptance

- **A1** After the permanent stop is hit, opening orders stay
  refused across runs until the owner clears the latch, shown
  by a test.
- **A2** The hold rule answers `hold` for each order-path file,
  shown by tests.
- **A3** `docs/specs/governor.md` maps each pre-trade check to
  a rule or to "missing".
- **A4** A test proves a set STOP flag lets no order through a
  full paper run.

## Open questions

- Should the permanent stop latch, as ADR-0005's "stops for
  good" reads? Money and limits are the owner's: no default.
  A1 is not built until answered.
- Holding order-path changes widens ADR-0033's "plot only".
  The owner's call. Default: not built until the owner agrees.

## Chunks
Measure: 4 open · 0 closed · next A5

Not chunked yet.

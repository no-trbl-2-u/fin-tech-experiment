# Spec: ledger-vs-broker reconciliation

Code: `engine/reconcile.py`. Status: draft. Backs the ADR-0013 caveat "the broker statement not reconciling with the log".

## What it does

- `reconcile(ledger, broker_positions, broker_cash, tolerance, starting_cash=None, qty_tolerance=1e-6, broker=None, record=True)` rebuilds positions and cash from the ledger: a starting-cash record (`note` with `msg: "starting_cash"`, written by `record_starting_cash`, or the `starting_cash` argument) plus every `fill` (buy: cash falls by qty x price + fee; sell: rises by qty x price - fee).
- Cash differences beyond `tolerance` (USD) and position differences beyond `qty_tolerance` (shares) are listed. A symbol held only by the broker, or only by the ledger, is a difference. No starting cash is a failure, not a pass.
- Returns `Report(ok, differences, ledger_cash, ledger_positions)`. Unless `record=False` it appends the report as a ledger record of kind `reconcile` (new kind in `engine/ledger.py`).
- `reconcile_broker(ledger, broker, tolerance)` reads `positions()` and `cash()` from a broker; `SimBroker.starting_cash` is used, so the SimBroker reconciles against its own fills.
- Read only: it never calls the broker beyond reading state, and never changes anything.

## Not covered

Pending orders (only recorded fills count, so run `refresh_pending` first), dividends, fees the broker charges that never appear as fills (widen `tolerance`), stock splits, deposits or withdrawals after the starting-cash record, choosing the tolerance (undecided, owner question), scheduling.

## Tests that prove it

`tests/test_reconcile.py`: `test_sim_broker_reconciles_with_its_own_fills`, `test_sim_mismatch_is_reported`, `test_missing_starting_cash_is_not_ok`, `test_starting_cash_record_and_unexpected_broker_position`, `test_report_is_written_as_reconcile_record`.
`tests/test_alpaca_adapter.py`: `test_reconcile_match_and_mismatch_with_alpaca_fills` (match, mismatch, inside tolerance).

# Spec: ledger-vs-broker reconciliation

Code: `engine/reconcile.py`. Status: draft. Backs the ADR-0013 caveat "the broker statement not reconciling with the log".

## What it does

- `reconcile(ledger, broker_positions, broker_cash, tolerance, starting_cash=None, qty_tolerance=1e-6, broker=None, record=True)` rebuilds positions and cash from the ledger: a starting-cash record (`note` with `msg: "starting_cash"`, written by `record_starting_cash`, or the `starting_cash` argument) plus every `fill` (buy: cash falls by qty x price + fee; sell: rises by qty x price - fee). A fill with a `multiplier` (an option fill, 100 shares a contract: `docs/specs/options-fill.md`) counts qty x multiplier x price; a fill without one counts 1.
- Cash differences beyond `tolerance` (USD) and position differences beyond `qty_tolerance` (shares) are listed. A symbol held only by the broker, or only by the ledger, is a difference. No starting cash is a failure, not a pass.
- Returns `Report(ok, differences, ledger_cash, ledger_positions)`. Unless `record=False` it appends the report as a ledger record of kind `reconcile` (new kind in `engine/ledger.py`).
- `reconcile_broker(ledger, broker, tolerance)` reads `positions()` and `cash()` from a broker; `SimBroker.starting_cash` is used, so the SimBroker reconciles against its own fills.
- Positions come from `fill` records only, never from an `order` record. A dollar (notional) buy on Alpaca paper is sized at one share count and filled at another (`alpaca-adapter.md`, "Fills of a dollar buy"); the ledger position is the filled shares, and a broker holding the sized `qty` instead is a difference. Its cash effect is filled qty x fill price, not the dollars sent.
- Quantities are floats. Alpaca reports up to 9 decimals and partial fills are stored as deltas, so sums carry float noise many orders of magnitude under the default `qty_tolerance` of 1e-6 shares. That default is the only rule; 04.2 did not change it: 5e-7 shares apart passes, 2e-6 does not.
- A slice of an account (24.21, S5-E, A40): the ledger holds a $2,000 slice's fills, the broker's cash is the whole $100,000 account's. With the account's cash at the start (`account_starting_cash`, or `account_usd` on the first applicable `starting_cash` note, written by `record_starting_cash(..., account_usd=)`) the broker's cash is read as the slice's: broker cash less the account's starting cash plus the slice's starting cash, and the difference is reported in those terms. Without it cash is compared as it is (so a slice ledger against a whole account shows the false gap; a caller must give the baseline). An account baseline that is not a positive finite number is a difference (`account_starting_cash`), not ignored. Positions compare as before. A `starting_cash` note counts when it names no broker or the filtered broker.
- Read only: it never calls the broker beyond reading state, and never changes anything.

## Not covered

Pending orders (only recorded fills count, so run `refresh_pending` first), dividends, fees the broker charges that never appear as fills (widen `tolerance`), stock splits, deposits or withdrawals after the starting-cash record, choosing the tolerance (undecided, owner question), scheduling.

## Tests that prove it

`tests/test_reconcile.py`: `test_sim_broker_reconciles_with_its_own_fills`, `test_sim_mismatch_is_reported`, `test_missing_starting_cash_is_not_ok`, `test_starting_cash_record_and_unexpected_broker_position`, `test_report_is_written_as_reconcile_record`, and for a slice: `test_a_clean_slice_ledger_reconciles_with_a_100k_account_holding_the_same_positions`, `test_the_account_baseline_can_be_given_as_an_argument`, `test_real_cash_drift_in_a_slice_is_still_reported`, `test_real_position_drift_in_a_slice_is_still_reported`, `test_a_starting_note_without_a_broker_field_still_counts_under_a_broker_filter`, `test_a_starting_note_for_another_broker_does_not_count`, `test_a_bad_account_baseline_is_refused_not_ignored`.
`tests/test_alpaca_adapter.py`: `test_reconcile_match_and_mismatch_with_alpaca_fills` (match, mismatch, inside tolerance).
`tests/test_notional_fills.py`: `test_a3_reconcile_uses_the_filled_shares_never_the_sized_qty`, `test_dollar_buy_filled_in_two_steps_records_the_deltas`, `test_dollar_buy_that_ends_unfilled_leaves_no_fill_and_no_position`, `test_nine_decimal_fills_do_not_give_false_mismatches`.

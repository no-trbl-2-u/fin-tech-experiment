# Engine fix 24.6: the paper run measures the $2,000 slice and notes it

- date written: 2026-12-09
- status: engine fix, measurement only (chunk 24.6, finding S5-A, D24); no strategy rule changed, no grid run
- attempt count: unchanged (nothing was scored)

## What changed

- New pure `engine/slice.py`: `slice_state(records, broker_positions, prices, symbols, virtual_usd)` rebuilds the slice's cash and positions from the ledger's `alpaca_paper` fills (the way `engine/reconcile.py` does), values positions at the given price, and returns equity, pnl, total loss, `ok` and `differences`. It fails closed (equity and total loss null) when the ledger's positions and the broker's differ.
- `scripts/daily_paper_run.py`: each run, dry or submitted, appends one `slice_state` note with the slice beside the account's equity and cash.

## Why

Audit 2026-12-08, S5-A (`s5-sonnet/t1_scale.py`): the loss the paper run can see is the account's, so the virtual $2,000 slice losing $2,000 reads as a $2,000 dip in a $100,000 account. The note makes the slice's own number visible before 24.8 lets the limits read it.

## Effect on the paper account

None. Sizing is still `min(account equity, 2000)`; the governor, `_gov_state` and the safety layer are untouched; nothing reads the note. The only change in the ledger is one added note per run.

## Result

Tests: `tests/test_slice.py`; `tests/test_daily_paper_run.py` `test_a13_*`, `test_a57_*` and a fail-closed case. The three run tests fail on the code before the change (no note); `test_a57_*` also pins the order sent (3.960199 shares, sized on $2,000) to what the code before 24.6 sends for the same ledger and account.

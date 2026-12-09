# fix 24.21: reconcile reads a slice ledger against a bigger account

What changed: `engine/reconcile.py` takes `account_starting_cash` (or reads `account_usd` from the first applicable `starting_cash` note, new optional field of `record_starting_cash`) and reads the broker's cash as the slice's: broker cash less the account's starting cash plus the slice's. A `starting_cash` note with no broker field now counts under a broker filter. A bad baseline is a difference, not ignored.

Why: audit finding S5-E (A40): a $2,000 slice ledger against a $100,000 account reported a false $98,000 cash gap. No rule, limit or run changed; `reconcile` still has no caller (spec 31's 31.2).

Result: failing tests first (6 failed), then `tests/test_reconcile.py`, `tests/test_alpaca_adapter.py`, `tests/test_notional_fills.py` pass. 24.6 (`slice_state` note) is not on this branch, so the baseline is an argument or a note field a caller writes, not read from `slice_state`.

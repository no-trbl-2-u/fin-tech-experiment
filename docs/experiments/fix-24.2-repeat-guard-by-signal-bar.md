# Engine fix 24.2: a second paper run for the same signal bar sends nothing

- date written: 2026-12-09
- status: engine fix (chunk 24.2, finding S5-C; the late-run half of P4-G); no strategy rule changed, no grid run
- attempt count: unchanged (nothing was scored)

## What changed

- `scripts/daily_paper_run.py`: the repeat guard counted `order` records stamped with today's UTC date. It now counts `order` records whose `signal_date` is the last visible bar's date (`orders_logged_for_bar`). The refusal names the bar.
- `engine/alpaca_adapter.py`: `positions()` adds the quantity still to fill on every order open at the broker (`get_orders()`), whether or not the ledger knows it. A dollar order is priced from the run's close, else the position's price, else the ledger order's `est_price`; with none, or when the list cannot be read or is a full page, it fails closed. The runner prints the open part and refuses on an `AdapterError`. The governor's position caps see the same counted positions.

## Why

Audit 2026-12-08, S5-C (`s5-opus/s3_double_order.py`, `s5-sonnet/t5_dup.py`): a run at 23:43 UTC and a second submit run after 00:00 UTC for the same bar sent the same buy twice, and so did the scheduled run on a weekday market holiday after an evening that sent an order (2026-12-24 then 2026-12-25). The reverse (P4-G): a late start after 00:00 UTC blocked that evening's run for the next bar.

## Effect on the paper account

A rerun or a holiday-evening run that sees the same last bar sends nothing. A run that starts after midnight UTC no longer blocks the next evening's run. An order still queued at Alpaca now lowers the next order by its size. Failure to list open orders now refuses the run (exit 2) instead of sizing without them.

## Result

Tests first, seen failing on the old code: `tests/test_daily_paper_run.py` (`test_a3_*` before and after 00:00 UTC, with and without the broker still showing the order; `test_a4_*` the 2026-12-24/25 holiday; `test_a5_*`; `test_a56_*`; `test_guard_counts_orders_by_signal_bar_not_by_utc_date`) and `tests/test_alpaca_adapter.py` (open orders in positions: partial fill, sell, crypto symbol, final status skipped, dollar order pricing, fail closed, governor cap). All pass after the fix.

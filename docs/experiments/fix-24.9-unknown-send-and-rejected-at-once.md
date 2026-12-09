# Engine fix 24.9: a send that raised is looked up again; an order Alpaca ends at once is rejected

- date written: 2026-12-09
- status: engine fix (chunk 24.9, findings S5-B and S5-H, D27); no strategy rule changed, no grid run
- attempt count: unchanged (nothing was scored)

## What changed

- `engine/alpaca_adapter.py`, `submit`: when the send call raises, the adapter used to write a `refusal` ("submit failed"), so `refresh_pending` never looked the order up although Alpaca may have taken it (a read timeout after the order arrived). It now writes a note `submit outcome unknown` under the client order id and returns `Pending(None, "submit outcome unknown")`. A request that cannot be built is still a refusal (nothing was sent).
- `refresh_pending`: such an order is looked up by client order id; its fills reach the ledger as for any order. When Alpaca answers not found (HTTP 404) and the order is older than `max_age_minutes`, an `order_final` note with status `not_received` closes it. Any other lookup failure, or a younger order, leaves it open and reports the error.
- `submit`: an order Alpaca answers with status rejected, canceled or expired and nothing filled was logged as "order submitted, not yet filled" and counted pending. It is now a `Rejection` (source `alpaca`) with a `refusal` record carrying the order id and status.
- `scripts/daily_paper_run.py`: the summary line reads `filled, pending, rejected, outcome unknown` (and `not sent` when some were held back). After a send whose outcome is unknown the run sends none of its remaining orders.

## Why

Audit 2026-12-08: S5-B (`s5-opus/s2_ambiguous_submit.py`, `s5-sonnet/t2_timeout.py`: a fill of an order whose send timed out never reached the ledger, so the ledger and the account disagreed) and S5-H (`s5-sonnet/t9_rej.py`: a rejection at once read as pending).

## Effect on the paper account

What is traded does not change. A run whose send raised no longer writes an `alpaca` refusal (so no refusal alert for it); its order is followed up by the next run. A run with more than one order stops sending after an unknown outcome (today's single-symbol rules send one order a run). An order rejected at once now raises the refusal alert it should have.

## Result

Tests first, each failing on the code before the fix: `tests/test_alpaca_adapter.py` (`test_a17_*`, `test_a18_*`), `tests/test_daily_paper_run.py` (`test_a17_*`, `test_a18_*`, `test_after_a_send_with_an_unknown_outcome_the_run_sends_nothing_more`), `tests/test_notional_fills.py` (a dollar buy whose send raised closes as `not_received`). Two older tests that pinned "a send that raised is a refusal" were changed to the new contract. Not checked against the real alpaca-py (not installed here); only that its `APIError` carries `status_code` (its docs).

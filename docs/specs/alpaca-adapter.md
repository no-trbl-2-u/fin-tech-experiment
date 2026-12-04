# Spec: Alpaca paper adapter

Code: `engine/alpaca_adapter.py`. Status: draft. Paper only (ADR-0004, ADR-0008). No live endpoint, no real money.

## What it does

- `AlpacaPaperBroker` implements the `Broker` protocol over alpaca-py's `TradingClient(paper=True)`.
- Refuses to construct unless `paper is True`, both `APCA_API_KEY_ID` and `APCA_API_SECRET_KEY` are set and non-empty, `deposited_usd` is positive, and the limits file says `mode: paper`. Keys come from the environment only and are not stored, logged or written to the ledger.
- `alpaca-py` is imported only when no client is injected, so tests need neither the package nor the network.
- Every `submit` runs the governor first (state from the account: equity, cash, positions; cumulative loss = deposits - equity; daily loss from `last_equity`; orders today counted from the ledger). Refusals go to the ledger as `refusal`; sent orders as `order`; fills as `fill`.
- Only us_equity market orders. A client exception becomes a `Rejection` that names only the exception type.
- A market order usually is not filled at once, so `submit` can return `Pending`. Every order gets a `client_order_id` (uuid) that is sent to Alpaca and written to the ledger `order` record. A request builder that takes one argument still works (it just does not receive the id).
- `refresh_pending(max_age_minutes)`: for each ledger order with no final outcome (no `order_final` note, no `fill` with status `filled`, no `refusal`), looks it up by `client_order_id` and appends a `fill` record for any NEW filled quantity (delta against the ledger; price derived from the cumulative average so quantity x price sums to the broker's) and, when the status is final (filled, canceled, expired, rejected, replaced), one `order_final` note (status, filled qty, average price). Idempotent: a second run writes nothing. Returns a `FollowUp` (updated, still_open, stale = open longer than `max_age_minutes`, errors as exception type names). It never cancels. Orders in older ledgers without a `client_order_id` cannot be followed up.
- `cancel_stale(max_age_minutes)`: cancels open orders older than the age with `cancel_order_by_id`. Ledger notes `cancel_requested` and `cancel_result`, then the order is refreshed so a partial fill and the final status are recorded. **Cancels bypass the governor and the stop flag**: they only reduce risk. A failed cancel is logged with the exception type only.
- Fractional equity (ADR-0023 D12): fractional qty is sent as is (we produce at most 6 decimals). **Alpaca accepts fractional orders only as market orders with `time_in_force=day`**, so every us_equity order is sent as `day`. A fractional order under $1 notional (qty x est_price) is refused by the adapter before Alpaca sees it.
- Crypto (paper only; ADR-0010, ADR-0023 D10): market orders for symbols like `BTC/USD` are sent with `time_in_force=gtc` (Alpaca crypto accepts gtc or ioc, not day). Governor-checked like equity. The adapter itself refuses a crypto sell larger than the held qty (crypto cannot be shorted on any Alpaca account), even if `allow_short` were ever true. `positions()` maps Alpaca's `BTCUSD` back to `BTC/USD` so the governor and runner use one symbol. Crypto trades 24/7; the stop flag and the governor apply at all hours.
- STOP flag (`engine/stop.py`, `is_stopped(path)`): `submit` refuses new orders (refusal source `stop`) while the file at `stop_path` (constructor argument, default `config/STOP`) exists, or cannot be checked (fail closed: "not stopped" only when the file is absent and its parent directory exists and is a directory, on every OS). **Building block only**: the owner has not chosen the kill-switch design, and the only other reader is `scripts/daily_paper_run.py`.

## Not covered

Modify/replace, cancel of a specific order on demand (only age-based cancel), ledger-vs-broker reconciliation lives in `reconcile.md`, scheduling of follow-up (nothing calls `refresh_pending` yet), options, crypto limit orders, real-money mode, the Robinhood adapter.

## Tests that prove it (`tests/test_alpaca_adapter.py`, fake client only)

- Refuses when paper is not True, when either key is missing or empty, for live-mode limits, for a bad deposit.
- No `alpaca` import with an injected client.
- Allowed order reaches the client and is logged; filled result becomes `Fill`.
- Governor refusal never calls the client and writes `refusal`; account losses reach the governor; daily order count survives a restart through the ledger.
- Non-equity and non-market orders refused; client errors become rejections without the message; keys never appear in the ledger.
- Follow-up: `test_pending_then_filled_is_recorded_once`, `test_refresh_is_idempotent`, `test_partial_fill_then_cancelled_records_deltas`, `test_immediately_filled_order_is_not_pending`, `test_lookup_error_reports_type_only_and_writes_nothing`, `test_stale_orders_are_reported_by_refresh`.
- Cancel: `test_cancel_stale_cancels_old_only_and_logs`, `test_cancel_failure_is_logged_without_message`, `test_cancel_bypasses_governor_and_stop_flag`.
- Stop flag: `test_stop_flag_refuses_new_orders`, `test_unreadable_stop_flag_counts_as_stopped`, `test_default_stop_path_is_config_stop`.
- Reconcile on Alpaca fills: `test_reconcile_match_and_mismatch_with_alpaca_fills`.

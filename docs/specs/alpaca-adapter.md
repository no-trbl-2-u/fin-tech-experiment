# Spec: Alpaca paper adapter

Code: `engine/alpaca_adapter.py`. Status: draft. Paper only (ADR-0004, ADR-0008). No live endpoint, no real money.

## What it does

- `AlpacaPaperBroker` implements the `Broker` protocol over alpaca-py's `TradingClient(paper=True)`.
- Refuses to construct unless `paper is True`, both `APCA_API_KEY_ID` and `APCA_API_SECRET_KEY` are set and non-empty, `deposited_usd` is positive, and the limits file says `mode: paper`. Keys come from the environment only and are not stored, logged or written to the ledger.
- `alpaca-py` is imported only when no client is injected, so tests need neither the package nor the network.
- Every `submit` runs the governor first (state from the account: equity, cash, positions; cumulative loss = deposits - equity; daily loss from `last_equity`; orders today counted from the ledger). Refusals go to the ledger as `refusal`; sent orders as `order`; fills as `fill`.
- Only us_equity market orders. A client exception becomes a `Rejection` that names only the exception type.
- A market order usually is not filled at once, so `submit` can return `Pending`. Reconciling fills later is not built.

## Not covered

Order status polling and fill reconciliation, cancel and modify (agents do not cancel or modify orders), crypto and options, real-money mode, the Robinhood adapter.

## Tests that prove it (`tests/test_alpaca_adapter.py`, fake client only)

- Refuses when paper is not True, when either key is missing or empty, for live-mode limits, for a bad deposit.
- No `alpaca` import with an injected client.
- Allowed order reaches the client and is logged; filled result becomes `Fill`.
- Governor refusal never calls the client and writes `refusal`; account losses reach the governor; daily order count survives a restart through the ledger.
- Non-equity and non-market orders refused; client errors become rejections without the message; keys never appear in the ledger.

# Crypto paper pot: Alpaca refuses every crypto order (2026-12-13 to 2026-12-14)

Paper only. Nothing here moved money. Status: **open**. The cause is at Alpaca and is not known.

## What happened

- 2026-12-13 13:40:38 UTC: the crypto session's market buy of 0.0206954 BTC filled at 47886.078 (`cdt-2026-12-13-1-067d9edf`). This is the last order Alpaca accepted on the account.
- 2026-12-13 13:40:41 UTC: the resting stop-limit sell for that buy raised `APIError`. Every crypto send since has raised the same.
- Counted in the `crypto-ledger` branch at 321 records (last record 2026-12-14 14:15:02 UTC): 79 notes `submit outcome unknown`, all `error: APIError`. 67 on 2026-12-13, 12 on 2026-12-14. 43 stop-limit sells, 34 market sells, 2 flatten sells. `refresh` later closed them as `not_received`.
- The 23:55 UTC flatten of 2026-12-13 ran twice and left the coin open (`outcome: left_open`).
- The BTC is still held with no resting stop: 0.020643661 BTC, entry 47886.078, about -$20.85 unrealised at 2026-12-14 14:17 UTC (BTC bid 46832.3). This meets the gross-failure line of CDT-0001 "a buy without its resting stop for longer than one look".

## What the ledger does not say

The adapter records only the exception's type name (`engine/alpaca_adapter.py`, the three `submit_order` sites), by design: "a client exception names only the exception type, in case it echoes request details". So the ledger holds no HTTP status, no Alpaca error code and no request id for any of the 79 sends. The cause could not be read from the project's own records.

## What was tried by hand on 2026-12-14 (owner's word in chat, over the Alpaca paper connector, not through `scripts/crypto_order.py`)

| UTC | Request | Answer |
|---|---|---|
| between 13:35 and 14:17 | market sell 0.020643661 BTC/USD, gtc, client id `manual-2026-12-14-btc-close-1` | HTTP 403, code 40310000, "request is forbidden". No order created (lookup by client id: 404). |
| between 13:35 and 14:17, after the row above | close position BTCUSD (the positions endpoint, not the orders endpoint) | HTTP 403, code 40310000, "request is forbidden". |
| about 14:18 | limit buy 0.01375 ETH/USD at 727.50 (half the market, about $10), gtc, client id `manual-2026-12-14-diag-eth-buy-1`; a diagnostic that could not fill | HTTP 403, code 40310000, "request is forbidden". No order created; nothing to cancel. |

None of the three is in the ledger: no order exists at Alpaca for any of them.

## What this rules out

- **Not the quantity.** The script asks for 0.020643662 BTC (its own ledger's figure) and Alpaca holds 0.020643661. That is a real defect of 1e-9, but a sell of exactly 0.020643661 is refused the same way.
- **Not BTC only, not sells only.** An ETH buy is refused too.
- **Not one key or one client.** The project's key (alpaca-py 0.45.0) and the connector are both refused. Inference for the project's key: its sends raised `APIError` from the same second on; the status was never stored (confidence 80).
- **Not the wash-trade rule.** No open crypto order exists on the account (`GET /v2/orders?status=open` lists one queued QQQ sell only). Source: Alpaca docs, "User Protection", read 2026-12-14.
- **Not an account flag that the API shows.** Account `status: ACTIVE`, `crypto_status: ACTIVE`, `trading_blocked: false`, `account_blocked: false`, `trade_suspended_by_user: false`; config `suspend_trade: false`, `closing_transactions_only: false`. BTC/USD asset `status: active`, `tradable: true`.
- **Not a reported outage.** `status.alpaca.markets` at 14:20 UTC: "All Systems Operational", Paper Order API operational.
- **Reads work.** With the project's key at 14:18:31 UTC, `GET /v2/account`, `/v2/positions` and `/v2/orders` all answered 200.

## What is not known

- Why Alpaca answers 403. Its docs do not list the message "request is forbidden" for an order.
- Whether stock orders are refused too. No stock order has been sent since 2026-12-12 01:25 UTC.
- The request id of a refused order. The connector does not show response headers. The project's key can read them, but only by sending an order outside `scripts/crypto_order.py`; that was not done.

## For Alpaca support

Paper account, crypto. Since 2026-12-13 13:40:41 UTC every crypto order (`POST /v2/orders` for BTC/USD and ETH/USD, market, limit and stop-limit, buy and sell) and `DELETE /v2/positions/BTCUSD` answer HTTP 403 `{"code": 40310000, "message": "request is forbidden"}`. The last accepted order is `fb3dcbed-daf8-4b62-a569-505ae1d4ec8e` (filled 2026-12-13 13:40:38 UTC). The account shows ACTIVE and crypto ACTIVE; reads work. Two oddities seen in the same account: the BTC position is listed under asset id `64bbff51-59d6-4b3c-9351-13ad85e3c752` while its orders used `276e2673-764b-4ab6-a611-caf665ca6340`, and the account activities list coin-fee (CFEE) lines for the fills of 2026-12-11 but none for the fills of 2026-12-12 and 2026-12-13 (not known to be related).

## What follows

- The plot `plan/pending/plot-crypto-broker-refusal.md`: the adapter records the HTTP status, Alpaca's code and the request id of a send that raised; the crypto scripts stop resending blind; the sell quantity is capped at what Alpaca holds. None of it unsticks the coin.
- The owner: the Alpaca paper dashboard or Alpaca support.

## Chunk 37.20, built 2026-12-14

What changed: a send that raised now writes `http_status`, `broker_code`, `request_id` and a scrubbed `broker_message` into its `submit outcome unknown` note (`engine/alpaca_adapter.py`, all three send sites), and `scripts/crypto_order.py`, `scripts/crypto_flatten.py` and `scripts/alerts.py` show them. Why: the section "What the ledger does not say" above. What did not change: the note's `msg`, the `Pending(None, UNKNOWN)` return, `refresh_pending` (D27), every limit, config and strategy rule. Result: `tests/test_send_refusal_detail.py` (14 tests) passes with the rest of the suite; no order was sent to check it. The first real refused send after this merges will carry the request id.

## Chunk 37.22, built 2026-12-14

What changed: a crypto sell (the resting stop, `sell-target`, the flatten) is capped at the account's own `qty_available` for the coin, read exactly (no float) by a new read-only `crypto_qty_available()` in `engine/alpaca_adapter.py`; the output says `qty_capped_by_account` with both figures. Why: the script asked for 0.020643662 BTC while Alpaca held 0.020643661 (above). What did not change: the quantity when the position list cannot be read or does not name the coin (a coin the list does not name is never read as zero: a skipped sale would leave it held), `max_qty` (the pot's own figure), the stock pot, every limit, config and strategy rule. Result: the new tests pass with the rest of the suite; no order was sent to check it. This does not explain or lift the 403.

## Chunk 37.21, built 2026-12-14

What changed: the crypto scripts read a `broker_refusing` state from the ledger (`engine/cryptotrade/refusing.py`): the last 3 sends raised with the same HTTP status from 400 to 499 and the same code, with no accepted order between them. While it holds, `status` and `refresh` say so and block entries, `buy` is refused, and the stop placement and `sell-target` send one probe per coin and order kind every 30 minutes; the flatten sends as before. The first accepted order ends it. The crypto-trader skill says what a session does. Why: 79 identical sends in two days (above). What did not change: every limit, config and strategy rule; the stock scripts; the adapter. Each order kind has its own clock: three refused stops do not block the one market sell of an unprotected coin (the lead sent the first version back for this). Result: the new tests pass with the rest of the suite; no order was sent to check it. Notes written before chunk 37.20 carry no HTTP status, so the state starts only from sends made after both chunks are merged.

## Chunk 37.23, built 2026-12-14

What changed: while the pot is `broker_refusing`, `buy` is always refused, and the one market buy that chunk 37.21 let go as a probe is gone. `scripts/crypto_order.py refresh` sends the probe instead, only when the pot holds no coin (dust aside) and 30 minutes have passed since the run's last refused send: one limit buy, gtc, at half the coin's bid and worth about $10 there, under the id `cdt-probe-<UTC date>-<uuid8>`, through the new `submit_crypto_probe_buy` in `engine/alpaca_adapter.py`. When Alpaca takes it, `refresh` cancels it at once by its order id (`probe_accepted`, then `probe_cancelled`, or `probe_cancel_failed` with a loud line and a retry first thing in the next run). A probe that raised counts in the run as kind `probe`; an accepted one ends the state. Why: the owner's answer of 2026-12-14, "Probe with a far-off limit buy, but when this [...] reaches the log, label it", and the 2026-12-13 buy that Alpaca took with its stop refused 3 seconds later. A probe is never an entry: the pot, the day report, the weekly session count and the alerts do not count it, and each that lists it says "probe". The flatten cancels a probe left resting. What did not change: every limit, config and strategy rule, the governor, the stop and sell probes of a held coin, decision D27. Result: `tests/test_crypto_order.py`, `tests/test_crypto_flatten.py`, `tests/test_alpaca_adapter_crypto.py`, `tests/test_broker_refusing.py`, `tests/test_crypto_probe_counts.py` and `tests/test_crypto_trader_skill.py` pass with the rest of the crypto tests; no order was sent to check it.

Review fixes to chunk 37.23 (2026-12-15): the probe clock now holds for every probe attempt, not only a raised send (a probe refused by the governor or the stop flag, or rejected at once by Alpaca, also waits 30 minutes), and a probe is never worth more than $20 (a coin whose minimum order would make it more falls back to BTC/USD, else `probe_too_large` and nothing is sent).
`refresh` also finds and cancels a probe whose send raised but that Alpaca had taken (one read of open orders, only while a raised probe has no `order_final`; a failed read is reported as `probe_open_read` and changes nothing else).

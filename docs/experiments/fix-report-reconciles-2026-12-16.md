# fix-report-reconciles: the day-trading and crypto day reports reconcile again and the crypto report pairs each day's trades

Paper only. No order path, limit, config file or strategy rule changed. Found on 2026-12-16 from the open pull requests #278, #279, #280, the `paper-run` runs 49437943473 and 49691386262, and the `crypto-ledger`, `daytrade-ledger` and `paper-ledger` branches.

## Failures seen, 2026-12-14 to 2026-12-16

| # | Where | Failure | Cause | State |
|---|---|---|---|---|
| 1 | `paper-run` 2026-12-15 01:24 and 2026-12-16 01:17 UTC (#276) | `REFUSED: day-trading orders hold BTC/USD that the account does not list`, exit 2; no decision on `paper-ledger` for 2026-12-14 or 2026-12-15 | Coin remainders under one quantity step (fixed in 2a40fd4, `fix-coin-remainder-2026-12-15.md`). That fix reached `main` at 04:17 UTC on 2026-12-16 (PR #281), three hours after the second run, which ran on cda055d | Fixed on `main`. Replaying every `cdt-` BTC/USD fill from the account (2026-12-11 to 2026-12-15, 10 fills) leaves 0.000000001645 beyond the fees against a step slack of 0.00000001: the next run passes this check. Not re-run, nothing back-filled |
| 2 | `daytrade_report.py`, flatten run and session of 2026-12-14 and 2026-12-15 (#278, #279) | exit 1, `daily_ledger_unreadable` | `engine/daytrade/report.py` counted every non-`dt-` order of the day as one to look up in the daily ledger; the crypto pot's `cdt-` orders (spec 37, same paper account) are on every day, and the flatten job does not check out `paper-ledger` | Fixed here |
| 3 | `crypto_report.py`, 2026-12-15 (#280) | `reconciled: false`, 114 `missing_in_account` | The 114 sends of 2026-12-13 and 14 that raised (`submit outcome unknown`) and later ended `order_final` / `not_received` (Alpaca never had them) were still expected in the account; only `refusal` records were taken out | Fixed here: 133 ledger orders less 114 = 19, the account's 19 |
| 4 | `crypto_report.py` and `crypto_analytics.py`, 2026-12-15 (#280) | Report showed 2 trades with entries of other days; analytics `trades: 0` | A sale floors its quantity to 9 decimals while the coins held (buy less the 0.25% fee) have more, so 0.020643661 sold of 0.0206436615 held left 5e-10 above the 1e-12 dust line: the trade never closed and the next days' buys were added to it. A trade's stop was also the last stop placed on the symbol before its buy, an earlier trade's | Fixed here |
| 5 | Crypto session 2026-12-15 | `sell-target` refused once, `trade_unavailable` | The latest trade print was 267 s old (limit 120 s): the guard working | No change |
| 6 | Crypto and stock session stamps | `model: unknown` | Sessions may not put a model id in a pushed file | No change |
| 7 | Crypto session 2026-12-15 | Entries made after two CDT-0001 gross-failure lines were met on 2026-12-13 and 14 | No owner decision on main says the stage may go on | Owner's call; not changed here |

## What changed

- `engine/daytrade/report.py`: an order whose client order id starts with `dt_filter.CRYPTO_PREFIX` is counted in `checked.crypto_pot_orders` and is neither a daily-ledger candidate nor foreign. Any other non-`dt-` order of the day is handled as before.
- `engine/cryptotrade/report.py`, reconcile: a send whose `order_final` note has status `not_received` is treated as a refusal (not expected in the account). A send still `submit outcome unknown` is still expected.
- `engine/cryptotrade/report.py`, trades: a trade closes when what was sold is within one quantity step (1e-9) a sale of the coins held. A trade's stop is its buy order's stop, else the first `stop_placed` after its buy, never an earlier trade's.

## Result

Rebuilt from `origin/crypto-ledger` (no broker read): 2026-12-15 gives 4 trades, BTC 15:55 stop 44860 (stop, -10.96), ETH 16:25 stop 1378.4 (stop, -12.92), ETH 17:50 stop 1386.9 (target, +7.05), BTC 19:10 stop 45170 (open); realized -16.84, the session note's figures.

Tests: `tests/test_daytrade_report.py::test_crypto_pot_orders_alone_need_no_daily_ledger_and_are_not_foreign`; `tests/test_crypto_trade_report.py` gained `test_a_send_alpaca_never_received_is_not_expected_in_the_account`, `test_a_sale_floored_to_the_step_closes_the_trade_and_the_next_buy_is_a_new_trade`, `test_a_trades_stop_is_the_one_placed_after_its_buy_never_an_earlier_trades`, `test_a_sale_short_by_more_than_a_step_leaves_the_trade_open`. The first three failed on the base; the full suite passes (8018).

Not done here: the reports of 2026-12-13 to 2026-12-15 already in `results/` are not rewritten. Failure 7 is the owner's.

## Follow-up, 2026-12-17

- `paper-run` 01:17 UTC (run 49949186587): not refused (#276 fixed). Its reconcile, the first since the starting-cash repair of 2026-12-16 15:03 UTC, showed the slice's cash 9.37 low (issue #289). The crypto pot sold 3,736.09 between the two; Alpaca takes 0.25% of a crypto sale in dollars (9.34), and `engine/dt_filter.py` took the pot's sales out at their gross amount. Fixed: a crypto pot sale is taken out net of the taker fee share; a stock pot sale stays gross. Tests in `tests/test_dt_filter_crypto_pot.py`.
- Day-trading flatten at 15:50 ET on 2026-12-16 (issue #285): two runs exited `read_failed` (the account's `dt-` orders or positions could not be read); the session flattened at 15:55 and the pot ended flat. The cause is not known: the run kept only the exception's type. `scripts/daytrade_flatten.py` now keeps an `AdapterError`'s own text (the adapter's reason, e.g. a full page); any other exception stays type only.

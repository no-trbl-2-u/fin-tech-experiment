# Cockpit fixtures

One small made-up history of the three paper tracks in one paper account, in the shapes the broker and the three
ledger branches really have. Every id and amount is changed from the real ones; the ids are plainly fake
(for example `5a000000-0000-4000-8000-000000000001`). No key, secret or account number is in any file, and
`tests/test_cockpit_fixtures.py` scans every file here and fails if one gets in.

The files are written by `make_fixtures.py` (the ledgers are hash-chained, so they are not edited by hand). Run
`python3 cockpit/test/fixtures/make_fixtures.py` to write them again.

## The history

"Now" is Saturday 2026-12-12 23:30 UTC (the stock market is closed; crypto is open). The paper account started at
$100,000 with each pot at its $2,000 start (ADR-0024, ADR-0049, ADR-0056, ADR-0058).

| Track | Id told apart by | What happened |
|---|---|---|
| Daily ETF loop | bare UUID | 12-10 buy QQQ for $500 (0.78125 at 640.00); 12-11 buy 0.5 QQQ at 642.00 ($321). Still held. |
| Stock day trader | `dt-` | 12-11 AAL bracket, 45 at 12.67, target leg filled at 13.11 (stop leg cancelled). 12-11 DAL bracket, 5 at 50.00, stop leg filled at 47.95 (a gap through the 48.00 stop). One refusal (ALK, `price_moved`), no order. Flat. |
| Crypto day trader | `cdt-` | 12-11 BTC/USD buy 0.02 at 46800 with a resting stop `<parent>-stop`, the stop sold 0.01995 at 46400. 12-12 ETH/USD buy 0.5 at 1450 with a resting stop, still open. |

Numbers (from the engine's own pots on these ledgers, marks QQQ 640.00 and ETH/USD 1456.00):

| Track | Cash | Equity | P&L | Of which |
|---|---|---|---|---|
| ETF (`engine/slice.py`) | 1179.00 | 1999.00 | -1.00 | unrealized -1.00 |
| Stock (`engine/daytrade/pot.py`) | 2009.52 | 2009.52 | +9.52 | realized +19.78 and -10.26 (fees 0.02 and 0.01 included) |
| Crypto (`engine/cryptotrade/pot.py`) | 1262.37 | 1988.55 | -11.45 | realized -12.63 (fees 2.34 and 2.31 included), unrealized +1.18 |

The account: cash 98450.89, equity 99997.07, last equity (12-11 close) 99995.89. The four pots' P&L (the options pot is flat: no spread order, an empty ledger) add up to
-2.93, which is the account's equity less its $100,000 base, to the cent. The positions are QQQ 1.28125 and ETHUSD
0.49875 (what the pots hold: the ETH buy fee was taken in the coin).

## Files

| File | Shape of | Route |
|---|---|---|
| `account.json` | `GET /v2/account` | `/api/live` |
| `positions.json` | `GET /v2/positions` (crypto symbol without the slash, `ETHUSD`) | `/api/live` |
| `orders-open.json` | `GET /v2/orders?status=open&nested=true`: the resting ETH stop | `/api/live` |
| `clock.json` | `GET /v2/clock` | `/api/live` |
| `orders.json` | `GET /v2/orders?status=all&nested=true&direction=asc`: every order, oldest first; the two stock brackets carry their legs under `legs` | `/api/orders` |
| `fees.json` | `GET /v2/account/activities?activity_types=FEE,CFEE`: stock sell fees and crypto fees | `/api/fees` |
| `account-history.json` | `GET /v2/account/portfolio/history?timeframe=1D` | `/api/account-history` |
| `bars-stock.json` | `GET /v2/stocks/bars?timeframe=1Day` (SPY, QQQ, AAL, DAL; 12-10 and 12-11) | `/api/bars` |
| `bars-crypto.json` | `GET /v1beta3/crypto/us/bars?timeframe=1Hour` (BTC/USD, ETH/USD) | `/api/bars` |
| `bars-intraday-stock.json` | `GET /v2/stocks/bars?timeframe=5Min` (AAL, DAL, QQQ; 12-10 and 12-11, 14:30-21:00 UTC) | `/api/bars-intraday` |
| `bars-intraday-crypto.json` | `GET /v1beta3/crypto/us/bars?timeframe=5Min` (BTC/USD 12-11 13:00-21:00; ETH/USD 12-12 13:00-23:30) | `/api/bars-intraday` |
| `ledger-etf.jsonl` | `paper-ledger:ledger.jsonl`: decision, order, fill, note, reconcile | `/api/ledger/etf` |
| `ledger-stock.jsonl` | `daytrade-ledger:ledger.jsonl`: decision, order, fill, refusal, note | `/api/ledger/stock` |
| `ledger-crypto.jsonl` | `crypto-ledger:ledger.jsonl`: decision, order, fill, note (`stop_placed`) | `/api/ledger/crypto` |
| `real-money.json` | the rows of the D1 table `real_money` (`cockpit/schema.sql`), positions as a list: two fake accounts, last4 `0000` (copied 2 h before now, so live) and `1111` (40 h before, so stale), with older copies for the history | `/api/real` (through a fake `DB`) |
| `loop-decisions.jsonl` | `paper-config:log/decisions.jsonl` (not hash-chained) | `/api/loop-decisions` |

| `orders-options.json` | `GET /v2/orders?status=all&nested=true` for the options spread pot (written by `make_options_fixtures.py`): five two-leg `mleg` parents with `osp-` ids, each with its two OCC-symbol legs under `legs` (one partly closed, one part-filled and still open, one cancelled) | `/api/orders` |
| `positions-options.json` | `GET /v2/positions`: the pot's six option legs, `us_option`, with `current_price` | `/api/live` |
| `ledger-options.jsonl` | `spread-ledger:ledger.jsonl` of the same history: decision, order, fill, refusal (one with `facts` and `order_size`, one in the old shape), note (`order_final`, `marks` on 12-10 and 12-11 with a shadow part, `close_request` with `why` for a session close and a guard close, `shadow_open`, `agent_hold`, `guard_run` twice). Written by `make_options_fixtures.py`; the guard's due date in the story is made up | `/api/ledger/options` |
| `ledger-options-halt.jsonl` | the same ledger with an `assignment_seen` note and the `safety_latch_set` note it sets (the halt), for the tests of the latch | `/api/ledger/options` (through `mutate`) |
| `analytics-options-2026-12-11.json` | the day file for 2026-12-11 in the spreadtrade analytics folder, written by `scripts/spread_analytics.py --date 2026-12-11` on `ledger-options.jsonl` with one departures line (trades, units_open, shadow, departures, missing) | `/api/analytics/options` |

The 5-minute bars are made-up paths that pass through each fill's own price, so every fill's price lies within the
high and low of the 5-minute bar its time falls in. The crypto ledger ends with one agent `target_sell` note (an early
sell whose send never reached the broker: no order carries its client_order_id, ETH is still held); the pot reads it as
information only.

`/api/stop-flag` has no fixture: `main:config/STOP` is a 404 when the flag is not set, and a file of text when it is.

The options files are apart from the three tracks' history on purpose: the numbers above stay as they are. The pot's
numbers on its own history (`engine/spreadtrade/pot.py`, "now" 2026-12-12 23:30 UTC): cash 1710.00, free cash 110.00
(less 1,000 held back for the QQQ credit's width and 600 for the IWM order's three contracts still to fill), equity
2200.00 at the note's marks, open spread risk 1,925.00. The options files are paper figures.

## How the files fit

- Each ledger fill matches a broker order by `order_id` (the broker's `id`), `client_order_id`, quantity and price;
  the test checks it. The broker lists eight orders and four bracket legs; the ledgers hold nine fills (two ETF, four
  stock, three crypto): every filled order, and the two bracket exits, which the broker nests as legs.
- A stock bracket's legs have ids of their own and no `dt-` prefix; they belong to the parent. A crypto stop is a
  top-level order whose id is `<parent>-stop`.
- Stock sell fills in the ledger carry `fee` (the pot reads it, `engine/daytrade/pot.py`); crypto fills carry
  `fee_usd` as a decimal string and `filled_at` (the pot reads them, `engine/cryptotrade/pot.py`). The real ledger
  fills written so far carry neither, so a replay from the broker's orders and `fees.json` and a replay of the
  ledger give the same cents here by construction. Chunk 41.2 decides how to attribute a fee: a `FEE` has the sold
  symbol and a date, a crypto `CFEE` has the coin (a buy) or `USD` (a sell).
- The ETF ledger's reconcile record says `ok: false` with "no starting-cash record", as the real paper ledger does
  (spec 31 owns that fix).

## What is not verified

The `FEE` and `CFEE` rows of `fees.json` follow Alpaca's documented shape and were not read live. The real rows, read on
2026-12-17, differ: a daily `FEE` has no symbol, a coin fee has `net_amount` 0, a sale's `CFEE` has no symbol, and a
`CFEE`'s `date` is a settlement date. `cockpit/test/live-shapes.test.mjs` holds the real shapes; `core.js` reads both.

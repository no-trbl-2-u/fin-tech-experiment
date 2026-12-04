# 04 — Notional buys on Alpaca paper

> A fractional buy on the paper account spends the dollars the
> simulator would, so paper results can be compared with it.

## Why

`plan/CURRENT-STATE.md` item G (from experiment 0005): the
simulator fills what the cash buys when the open is higher than
the signal close, but `engine/alpaca_adapter.py` still sends
quantity orders (checked 2026-12-04). Paper and simulation
then differ for a reason that is not the strategy.

Checked 2026-12-04 against the code, before chunking:

- Built: the simulator's side. `SimBroker.submit` in
  `engine/broker.py` clips a fractional us_equity buy to what
  the cash buys and logs a `clipped_buy` note.
- Not built: anything in the adapter. `_alpaca_request` builds
  `MarketOrderRequest(symbol, qty, side, time_in_force,
  client_order_id)` for every order.
- The paper run sizes orders on a virtual $2,000 inside a
  larger paper balance (ADR-0024;
  `scripts/daily_paper_run.py`, `VIRTUAL_EQUITY_USD`). So a
  quantity buy is not short of cash at Alpaca: it fills the
  whole share count at the open and can spend more than the
  $2,000 the simulator has. That is the difference this spec
  removes.
- `_alpaca_request` is marked "needs alpaca-py" and every test
  injects its own `request_builder`. No test sees what would
  be sent, so A1 needs the choice of dollars or shares moved
  into code a test can call.
- alpaca-py, looked up 2026-12-04: `MarketOrderRequest` takes
  `notional`, "the base currency value of the shares to
  trade", for market orders, and it "does not work with qty".
- `docs/specs/alpaca-adapter.md` still says "Only us_equity
  market orders" in one bullet. The code also sends crypto.

## Design

- Fractional market buys go to Alpaca as notional (dollar)
  orders. Sells and whole-share orders stay quantity orders.
- The governor checks the order before it is sent, as now.
- Look up the current alpaca-py docs for notional orders
  before writing the request.
- Paper only. The adapter keeps refusing any mode but paper.

Decisions made upfront (do not ask):

- **Which orders.** Notional when `asset_class` is
  `us_equity`, `side` is `buy`, `qty` is not a whole number
  and `est_price` is set. Every other order is a quantity
  order, exactly as now: sells, whole-share buys, all crypto.
- **How many dollars.** `qty * est_price`, rounded down to
  whole cents: the dollars the order was sized for at the
  signal close. `Order` keeps its fields, and
  `weights_to_orders` and the runner are not changed. Check
  Alpaca's rule for decimals on `notional` in the docs at
  build time and record it in the commit body.
- **One place decides.** A new pure function in
  `engine/alpaca_adapter.py`,
  `request_fields(order, client_order_id=None)`, returns a
  plain dict: `symbol`, `side`, `time_in_force` (`"day"` or
  `"gtc"`), `client_order_id`, and exactly one of `qty` or
  `notional`. It imports nothing from alpaca-py.
  `_alpaca_request` only turns that dict into a
  `MarketOrderRequest`. A `request_builder` passed to the
  constructor works as before, with one or two arguments.
- **Order of checks in `submit`** stays: stop flag, adapter
  refusals (the $1 minimum on `qty * est_price` included),
  governor, then the request. The governor sees the same
  `qty` and `est_price` as now.
- **Ledger.** The record format does not change. The `order`
  record's payload gains `sent_as` (`"notional"` or `"qty"`)
  and, for a notional order, `notional_usd`. Fills are
  recorded as now, from Alpaca's `filled_qty` and
  `filled_avg_price`.
- **What still differs from the simulator**, to be written in
  `docs/specs/alpaca-adapter.md`: the simulator buys the
  share count at the open when the cash covers it, so it
  spends `qty` times the open; paper now spends `qty` times
  the signal close. Paper never spends more than the dollars
  the order was sized for; the simulator never more than its
  cash. The gap is the overnight move on one buy. Changing the simulator to dollar-sized buys would move
  every backtest number and is not in this spec.

## Contracts

- `docs/specs/alpaca-adapter.md`, updated in the same pull
  request.
- `scripts/daily_paper_run.py`'s command line.
- The ledger's record format and hash chain.

## Acceptance

- **A1** A fractional buy is sent as a notional market order,
  proven against the fake client in `tests/`.
- **A2** Sells, whole-share orders and crypto orders are sent
  as before.
- **A3** The ledger records the fill with quantity and price,
  and reconciliation still passes on a test ledger.

## Open questions

(None for the owner. The dollar rule and what still differs
from the simulator are engineering calls; 04.1 queues them
for the owner's review, as ADR-0031 asks.)

## Chunks
Measure: 3 open · 0 closed · next A4

- [ ] **04.1** A fractional equity buy reaches Alpaca as a
  dollar order; every other order as before · M · closes A1,
  A2 · needs —
  - Contract first: `docs/specs/alpaca-adapter.md` gains the
    rules in Design (which orders, how many dollars,
    `request_fields`, the two payload keys, what still
    differs from the simulator), and its "Only us_equity
    market orders" bullet is corrected.
  - `engine/alpaca_adapter.py`: add `request_fields`;
    `_alpaca_request` builds from it; `submit` writes
    `sent_as` and `notional_usd` on the `order` record.
  - Look up alpaca-py's `MarketOrderRequest` first (`notional`
    cannot be sent with `qty`).
  - A1: with `request_builder=request_fields` and the
    `FakeClient` of `tests/test_alpaca_adapter.py`, a buy of
    1.5 shares at an `est_price` of 100.37 reaches
    `submit_order` with `notional` 150.55 and no `qty`.
  - A2: the same way, a sell, a whole-share buy, a crypto buy
    and a crypto sell reach it with `qty` and no `notional`,
    with the time in force they have today. The existing
    tests in `tests/test_alpaca_adapter.py`,
    `tests/test_fractional_crypto.py` and
    `tests/test_daily_paper_run.py` pass unedited.
  - A governor refusal and the $1 refusal still send nothing.
  - Queue the dollar rule and the remaining difference for
    the owner's review: a `[needs-user-call]` row for
    `plan/AUDIT.md`, through `plan/pending/`.
  - Fake client and made-up prices only. No network, no call
    to Alpaca, no bar data. Paper only: the adapter's refusal
    of any other mode is not touched. No file under `config/`
    is edited.
- [ ] **04.2** A dollar buy's fill is in the ledger with its
  shares and price, and reconciles · S · closes A3 · needs 04.1
  - Tests only, unless one fails. A notional buy the fake
    client reports filled at once, and one it reports filled
    later (through `refresh_pending`), each leave one `fill`
    record with the shares and price Alpaca reported, not the
    dollars asked for.
  - `engine.reconcile.reconcile` over that ledger, with the
    fake account's cash and position, is ok within the
    tolerance the existing reconcile test uses; a wrong cash
    figure is still a mismatch.
  - If a fix is needed in `engine/alpaca_adapter.py` or
    `engine/reconcile.py`, update `docs/specs/alpaca-adapter.md`
    or `docs/specs/reconcile.md` with it.
  - The ledger's record format does not change. Fake client
    and made-up numbers only; no network, no call to Alpaca.

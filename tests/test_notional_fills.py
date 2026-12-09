"""Spec 04, chunk 04.2 (A3): the fill of a dollar buy is in the ledger with the shares and the
average price Alpaca reports, and the ledger reconciles on those shares, never on the sized qty.
Fake client and made-up numbers only."""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as NS

import pytest

from engine.alpaca_adapter import BROKER
from engine.broker import Fill, Order, Pending, Rejection
from engine.ledger import Ledger
from engine.reconcile import reconcile, record_starting_cash
from test_alpaca_adapter import FakeClient, api_order
from test_notional_buys import build

SIZED_QTY, EST_PRICE, DOLLARS = 1.5, 100.37, 150.55     # the order as sized, and what is sent
SHARES, AVG = 1.4937, 100.79                            # what "Alpaca" says the dollars bought
START = 10_000.0
RECORD_KEYS = {"seq", "ts_utc", "kind", "payload", "prev_hash", "hash"}
FILL_KEYS = {"symbol", "side", "qty", "price", "order_id", "client_order_id", "status", "broker"}
LATER_FILL_KEYS = FILL_KEYS | {"cumulative_qty", "cumulative_avg_price"}


def dollar_buy():
    return Order("SPY", "buy", SIZED_QTY, est_price=EST_PRICE)


def fills(led):
    return [r["payload"] for r in led if r["kind"] == "fill"]


def finals(led):
    return [r["payload"] for r in led if r["payload"].get("msg") == "order_final"]


def pending_dollar_buy(tmp_path):
    """A dollar buy that Alpaca accepted and has not filled yet."""
    c = FakeClient()
    br, led = build(tmp_path, client=c)
    record_starting_cash(led, START)
    assert isinstance(br.submit(dollar_buy()), Pending)
    (sent,) = c.submitted
    assert sent["notional"] == DOLLARS and "qty" not in sent
    return br, led, c, sent["client_order_id"]


def check_format(led, fill_keys):
    recs = list(led)
    assert all(set(r) == RECORD_KEYS for r in recs)
    assert all(set(f) == fill_keys for f in fills(led))
    assert all("notional" not in f and "notional_usd" not in f for f in fills(led))
    order = next(r for r in recs if r["kind"] == "order")["payload"]
    assert order["order"]["qty"] == SIZED_QTY               # the order record keeps the sized qty
    assert order["sent_as"] == "notional" and order["notional_usd"] == DOLLARS
    assert Ledger(led.path).verify() == (True, None)


# -- filled at once ------------------------------------------------------------
def test_a3_dollar_buy_filled_at_once_records_alpacas_shares_and_price(tmp_path):
    c = FakeClient(result=NS(id="n1", status=NS(value="filled"), filled_qty=str(SHARES),
                             filled_avg_price=str(AVG)))
    br, led = build(tmp_path, client=c)
    record_starting_cash(led, START)
    r = br.submit(dollar_buy())
    assert c.submitted[0]["notional"] == DOLLARS and "qty" not in c.submitted[0]
    assert isinstance(r, Fill) and r.qty == SHARES and r.price == AVG and r.order_id == "n1"
    (f,) = fills(led)
    assert f["qty"] == SHARES and f["price"] == AVG         # not 1.5, not 150.55, not 100.37
    assert f["symbol"] == "SPY" and f["side"] == "buy" and f["status"] == "filled"
    assert f["client_order_id"] == c.submitted[0]["client_order_id"] and f["broker"] == BROKER
    assert br.refresh_pending(30).still_open == [] and len(fills(led)) == 1     # nothing to follow up
    check_format(led, FILL_KEYS)

    rep = reconcile(led, {"SPY": SHARES}, START - SHARES * AVG, tolerance=0.01, record=False)
    assert rep.ok and rep.differences == []
    assert rep.ledger_positions == {"SPY": SHARES}          # the FILLED shares
    assert rep.ledger_cash == pytest.approx(START - SHARES * AVG)


# -- filled later --------------------------------------------------------------
def test_a3_dollar_buy_filled_later_is_recorded_once_by_refresh_pending(tmp_path):
    br, led, c, coid = pending_dollar_buy(tmp_path)
    assert fills(led) == []
    c.orders[coid] = api_order(coid, "new")
    assert br.refresh_pending(30).still_open == [coid] and fills(led) == []
    c.orders[coid] = api_order(coid, "filled", str(SHARES), str(AVG))
    assert br.refresh_pending(30).updated == [coid]
    n = len(list(led))
    r = br.refresh_pending(30)                              # idempotent
    assert r.updated == [] and r.still_open == [] and len(list(led)) == n
    (f,) = fills(led)
    assert f["qty"] == SHARES and f["price"] == pytest.approx(AVG)
    assert f["cumulative_qty"] == SHARES and f["cumulative_avg_price"] == AVG and f["status"] == "filled"
    (fin,) = finals(led)
    assert fin["status"] == "filled" and fin["filled_qty"] == SHARES and fin["avg_price"] == AVG
    check_format(led, LATER_FILL_KEYS)


def test_a3_reconcile_uses_the_filled_shares_never_the_sized_qty(tmp_path):
    br, led, c, coid = pending_dollar_buy(tmp_path)
    c.orders[coid] = api_order(coid, "filled", str(SHARES), str(AVG))
    br.refresh_pending(30)
    cash = round(START - SHARES * AVG, 2)                   # a broker reports cash in cents
    c.pos = [NS(symbol="SPY", qty=str(SHARES), asset_class=NS(value="us_equity"))]
    c.acct.cash = str(cash)

    ok = reconcile(led, br.positions(), br.cash(), tolerance=0.01)
    assert ok.ok and ok.differences == [] and ok.ledger_positions == {"SPY": SHARES}

    sized = reconcile(led, {"SPY": SIZED_QTY}, cash, tolerance=0.01)        # broker holding the sized qty
    assert not sized.ok
    (d,) = sized.differences
    assert d["item"] == "position:SPY" and d["ledger"] == SHARES and d["broker"] == SIZED_QTY
    assert d["diff"] == pytest.approx(SIZED_QTY - SHARES)

    wrong = reconcile(led, {"SPY": SHARES}, cash - 5.0, tolerance=0.01)     # a wrong cash figure
    assert not wrong.ok and [x["item"] for x in wrong.differences] == ["cash"]
    assert wrong.differences[0]["diff"] == pytest.approx(-5.0, abs=0.01)
    assert not reconcile(led, {}, cash, tolerance=0.01).ok                  # the position is missing

    recs = [r["payload"]["ok"] for r in led if r["kind"] == "reconcile"]
    assert recs == [True, False, False, False]
    assert Ledger(led.path).verify() == (True, None)


# -- partial fills -------------------------------------------------------------
def test_dollar_buy_filled_in_two_steps_records_the_deltas(tmp_path):
    br, led, c, coid = pending_dollar_buy(tmp_path)
    c.orders[coid] = api_order(coid, "partially_filled", "0.5", "100.6")
    br.refresh_pending(30)
    assert [f["qty"] for f in fills(led)] == [0.5] and finals(led) == []
    mid = reconcile(led, {"SPY": 0.5}, START - 0.5 * 100.6, tolerance=0.01, record=False)
    assert mid.ok and mid.ledger_positions == {"SPY": 0.5}

    c.orders[coid] = api_order(coid, "filled", str(SHARES), str(AVG))       # cumulative figures
    br.refresh_pending(30)
    br.refresh_pending(30)
    fs = fills(led)
    assert len(fs) == 2 and fs[0]["price"] == 100.6
    assert fs[1]["qty"] == pytest.approx(SHARES - 0.5, abs=1e-12)
    assert sum(f["qty"] for f in fs) == pytest.approx(SHARES, abs=1e-12)
    assert sum(f["qty"] * f["price"] for f in fs) == pytest.approx(SHARES * AVG)   # Alpaca's average kept
    assert fs[1]["cumulative_qty"] == SHARES and fs[1]["cumulative_avg_price"] == AVG
    assert len(finals(led)) == 1 and finals(led)[0]["filled_qty"] == SHARES

    rep = reconcile(led, {"SPY": SHARES}, START - SHARES * AVG, tolerance=0.01)
    assert rep.ok and rep.differences == []
    assert not reconcile(led, {"SPY": SIZED_QTY}, START - SHARES * AVG, tolerance=0.01).ok
    check_format(led, LATER_FILL_KEYS)


def test_dollar_buy_partly_filled_at_submit_then_finished_later(tmp_path):
    c = FakeClient(result=NS(id="n2", status=NS(value="partially_filled"), filled_qty="0.5",
                             filled_avg_price="100.6"))
    br, led = build(tmp_path, client=c)
    record_starting_cash(led, START)
    r = br.submit(dollar_buy())
    assert isinstance(r, Fill) and r.qty == 0.5
    coid = c.submitted[0]["client_order_id"]
    c.orders[coid] = api_order(coid, "filled", str(SHARES), str(AVG), oid="n2")
    r = br.refresh_pending(30)
    assert r.updated == [coid] and r.still_open == []
    fs = fills(led)
    assert len(fs) == 2 and sum(f["qty"] for f in fs) == pytest.approx(SHARES, abs=1e-12)
    assert reconcile(led, {"SPY": SHARES}, START - SHARES * AVG, tolerance=0.01).ok


# -- no fill at all ------------------------------------------------------------
@pytest.mark.parametrize("status", ["rejected", "canceled", "expired"])
def test_dollar_buy_that_ends_unfilled_leaves_no_fill_and_no_position(tmp_path, status):
    br, led, c, coid = pending_dollar_buy(tmp_path)
    c.orders[coid] = api_order(coid, status)
    assert br.refresh_pending(30).updated == [coid]
    assert br.refresh_pending(30).updated == []
    assert fills(led) == []
    (fin,) = finals(led)
    assert fin["status"] == status and fin["filled_qty"] == 0 and fin["avg_price"] is None
    rep = reconcile(led, {}, START, tolerance=0.01)
    assert rep.ok and rep.ledger_positions == {} and rep.ledger_cash == START
    assert not reconcile(led, {"SPY": SIZED_QTY}, START, tolerance=0.01).ok     # nothing was bought
    assert not reconcile(led, {}, START - DOLLARS, tolerance=0.01).ok           # nothing was spent
    assert Ledger(led.path).verify() == (True, None)


def test_dollar_buy_rejected_at_submit_is_a_refusal_and_is_not_followed_up(tmp_path):
    # Alpaca answers with status rejected (chunk 24.9, S5-H): a refusal, closed, never looked up.
    c = FakeClient(result=NS(id="n1", status=NS(value="rejected"), filled_qty="0", filled_avg_price=None))
    br, led = build(tmp_path, client=c)
    record_starting_cash(led, START)
    r = br.submit(dollar_buy())
    assert isinstance(r, Rejection) and r.source == "alpaca"
    f = br.refresh_pending(30)                              # would raise KeyError in the fake if looked up
    assert f.updated == [] and f.still_open == [] and f.errors == []
    assert fills(led) == []
    assert reconcile(led, {}, START, tolerance=0.01).ok


def test_dollar_buy_whose_send_raised_and_never_arrived_closes_as_not_received(tmp_path):
    # Chunk 24.9 (S5-B, D27): a send that raises is followed up; not found once old, it is not received.
    from engine.alpaca_adapter import NOT_RECEIVED, UNKNOWN

    class NotFound(Exception):
        status_code = 404

    c = FakeClient(boom=RuntimeError("asset is not fractionable"))
    c.get_order_by_client_id = lambda coid: (_ for _ in ()).throw(NotFound())
    br, led = build(tmp_path, client=c)
    record_starting_cash(led, START)
    r = br.submit(dollar_buy())
    assert isinstance(r, Pending) and r.status == UNKNOWN
    f = br.refresh_pending(30, now=datetime.now(timezone.utc) + timedelta(minutes=45))
    assert f.errors == [] and len(f.updated) == 1
    (fin,) = finals(led)
    assert fin["status"] == NOT_RECEIVED and fin["filled_qty"] == 0
    assert fills(led) == [] and "not fractionable" not in open(led.path).read()
    assert reconcile(led, {}, START, tolerance=0.01).ok
    assert Ledger(led.path).verify() == (True, None)


def test_dollar_buy_cancelled_as_stale_keeps_its_partial_fill(tmp_path):
    br, led, c, coid = pending_dollar_buy(tmp_path)
    c.orders[coid] = api_order(coid, "canceled", "0.5", "100.6")
    br.cancel_stale(30, now=datetime.now(timezone.utc) + timedelta(minutes=45))
    assert c.cancelled == ["abc-1"]
    assert [f["qty"] for f in fills(led)] == [0.5] and finals(led)[0]["status"] == "canceled"
    assert reconcile(led, {"SPY": 0.5}, START - 0.5 * 100.6, tolerance=0.01).ok
    assert not reconcile(led, {"SPY": SIZED_QTY}, START - 0.5 * 100.6, tolerance=0.01).ok


# -- nine decimals -------------------------------------------------------------
def test_nine_decimal_fills_do_not_give_false_mismatches(tmp_path):
    """Alpaca reports up to 9 decimals. Deltas of floats carry noise far under the existing
    qty_tolerance (1e-6 shares, the default of reconcile), which is not loosened here."""
    br, led, c, coid = pending_dollar_buy(tmp_path)
    steps = [("partially_filled", "0.100000001", "100.110000001"),
             ("partially_filled", "0.300000004", "100.270000003"),
             ("partially_filled", "0.700000009", "100.330000007"),
             ("filled", "1.493712345", "100.787654321")]
    for status, cum, avg in steps:
        c.orders[coid] = api_order(coid, status, cum, avg)
        br.refresh_pending(30)
        br.refresh_pending(30)                              # a second look writes nothing
        rep = reconcile(led, {"SPY": cum}, START - float(cum) * float(avg), tolerance=0.01, record=False)
        assert rep.ok and rep.differences == []
    fs = fills(led)
    assert len(fs) == len(steps) and len(finals(led)) == 1
    assert sum(f["qty"] for f in fs) == pytest.approx(1.493712345, abs=1e-12)
    assert sum(f["qty"] * f["price"] for f in fs) == pytest.approx(1.493712345 * 100.787654321, abs=1e-9)

    # the existing rule still bites: more than 1e-6 shares apart is a mismatch, less is not
    cash = START - 1.493712345 * 100.787654321
    assert reconcile(led, {"SPY": "1.493712845"}, cash, tolerance=0.01, record=False).ok       # 5e-7
    off = reconcile(led, {"SPY": "1.493714345"}, cash, tolerance=0.01, record=False)           # 2e-6
    assert not off.ok and off.differences[0]["item"] == "position:SPY"

    # selling every share the fills added up to leaves no position, not a float crumb
    c.pos = [NS(symbol="SPY", qty="1.493712345", asset_class=NS(value="us_equity"))]
    c.result = NS(id="s1", status=NS(value="filled"), filled_qty="1.493712345", filled_avg_price="101.25")
    assert isinstance(br.submit(Order("SPY", "sell", 1.493712345, est_price=101.25)), Fill)
    assert c.submitted[-1]["qty"] == 1.493712345 and "notional" not in c.submitted[-1]
    flat = reconcile(led, {}, cash + 1.493712345 * 101.25, tolerance=0.01)
    assert flat.ok and flat.ledger_positions == {}
    assert Ledger(led.path).verify() == (True, None)

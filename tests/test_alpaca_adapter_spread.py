"""Plan 43, chunk 43.7, acceptance A7: the adapter's two-leg spread methods, with a fake client (no network)."""
import copy
import sys
from datetime import date
from types import SimpleNamespace as NS

import pytest

from engine.alpaca_adapter import (AdapterError, AlpacaPaperBroker, SpreadOrder, UNKNOWN, _mleg_limit_price,
                                   spread_request_fields)
from engine.broker import Fill, Order, Pending, Rejection
from engine.governor import check_spread, load_limits, spread_key
from engine.ledger import Ledger
from helpers import relaxed_limits

ENV = {"APCA_API_KEY_ID": "dummy-id-for-tests", "APCA_API_SECRET_KEY": "dummy-secret-for-tests"}
PRE = "osp-"
BROKER = "alpaca_paper_osp"
LIM = {**relaxed_limits(), "spread_max_loss_pct": 5, "spread_open_risk_pct": 75}
GOV = {"equity": 2000.0, "cash": 2000.0, "positions": {}, "cumulative_loss_usd": 0.0, "today_loss_usd": 0.0,
       "orders_today": 0, "free_cash": 2000.0, "open_spread_risk_usd": 0.0, "spreads": {}}


@pytest.fixture(autouse=True)
def _forget_alpaca_py():
    """Other tests assert that alpaca-py is not loaded unless a client needs it: forget what a test here loaded."""
    before = set(sys.modules)
    yield
    for m in set(sys.modules) - before:     # alpaca-py only: numpy and other C extensions cannot be re-imported
        if m == "alpaca" or m.startswith("alpaca."):
            del sys.modules[m]

# kind, right -> (long strike, short strike, long symbol, short symbol)
KINDS = {
    ("debit", "call"): (700, 710, "XYZ261218C00700000", "XYZ261218C00710000"),
    ("debit", "put"): (710, 700, "XYZ261218P00710000", "XYZ261218P00700000"),
    ("credit", "call"): (710, 700, "XYZ261218C00710000", "XYZ261218C00700000"),
    ("credit", "put"): (700, 710, "XYZ261218P00700000", "XYZ261218P00710000"),
}


def so(kind="debit", right="call", intent="open", qty=1, net=None, coid="osp-2026-12-17-1-ab12cd34", **kw):
    ls, ss, lsym, ssym = KINDS[(kind, right)]
    net = (0.5 if kind == "debit" else 9.5) if net is None else net      # a most possible loss of $50 a contract
    d = dict(unit=spread_key({"underlying": "XYZ", "expiry": "2026-12-18", "right": right, "long_strike": ls,
                              "short_strike": ss}),
             underlying="XYZ", expiry="2026-12-18", right=right, long_symbol=lsym, short_symbol=ssym,
             long_strike=ls, short_strike=ss, qty=qty, net_side=kind, limit_net=net, intent=intent, coid=coid,
             max_loss_usd=qty * 100 * (net if kind == "debit" else 10 - net))
    if intent == "open":
        d.update(target_net=3.0 if kind == "debit" else 1.0, stop_net=1.0 if kind == "debit" else 4.0,
                 exit_by="2026-12-16")
    d.update(kw)
    return SpreadOrder(**d)


def held(o, n=1):
    return {**GOV, "spreads": {o.unit: n}}


class FakeClient:
    def __init__(self):
        self.acct = NS(equity="10000", cash="10000", last_equity="10000")
        self.submitted, self.cancelled, self.orders, self.by_coid, self.by_id = [], [], [], {}, {}
        self.boom = None
        self.result = NS(id="o-1", status=NS(value="accepted"), filled_qty="0", filled_avg_price=None, legs=None)

    def get_account(self):
        return self.acct

    def get_all_positions(self):
        return []

    def submit_order(self, order_data):
        if self.boom:
            raise self.boom
        self.submitted.append(order_data)
        return self.result

    def get_orders(self, filter=None):
        return list(self.orders)

    def get_order_by_client_id(self, coid):
        v = self.by_coid[coid]
        return v.pop(0) if isinstance(v, list) and len(v) > 1 else (v[0] if isinstance(v, list) else v)

    def get_order_by_id(self, oid, filter=None):
        return self.by_id[oid]

    def cancel_order_by_id(self, oid):
        self.cancelled.append(oid)


def build(tmp_path, **kw):
    cl = FakeClient()
    led = Ledger(tmp_path / "l.jsonl")
    br = AlpacaPaperBroker(led, LIM, 10_000, client=cl, env=ENV, stop_path=tmp_path / "NOSTOP",
                           broker_name=BROKER, **kw)
    br._spread_builder = lambda f: copy.deepcopy(f)       # a plain dict stands in for the alpaca-py request
    br._filter_builder = lambda **k: NS(**k)
    return br, led, cl


def of(led, kind):
    return [r["payload"] for r in led if r["kind"] == kind]


def kinds(led):
    return [r["kind"] for r in led]


def leg(o, which, q, px, status="filled", intent=None, side=None, at="2026-12-17T15:00:00+00:00"):
    sym = o.long_symbol if which == "long" else o.short_symbol
    opens = o.intent == "open"
    bought = (which == "long") == opens
    return NS(id=f"{o.coid}-{which}", symbol=sym, side=NS(value=side or ("buy" if bought else "sell")),
              filled_qty=str(q), filled_avg_price=None if px is None else str(px), status=NS(value=status),
              position_intent=NS(value=intent or (("buy" if bought else "sell") + "_to_" + ("open" if opens else "close"))),
              filled_at=at, client_order_id=None, group_id=None, group_role=None, legs=None, qty=str(q))


def order_obj(o, status, q, lq, lpx, sq, spx, oid="o-1", legs=True):
    return NS(id=oid, client_order_id=o.coid, status=NS(value=status), filled_qty=str(q), filled_avg_price=None,
              symbol=None, side=None, group_id=None, group_role=None, type=NS(value="limit"), qty=str(o.qty),
              legs=[leg(o, "long", lq, lpx, status), leg(o, "short", sq, spx, status)] if legs else None)


# -- the request ---------------------------------------------------------------------------------------------
@pytest.mark.parametrize("kind", ["debit", "credit"])
@pytest.mark.parametrize("right", ["call", "put"])
def test_open_and_close_requests(kind, right):
    ls, ss, lsym, ssym = KINDS[(kind, right)]
    f = spread_request_fields(so(kind, right, qty=3, net=2.5 if kind == "debit" else 4.0))
    assert (f["order_class"], f["type"], f["time_in_force"], f["qty"]) == ("mleg", "limit", "day", 3)
    assert "symbol" not in f
    assert f["legs"] == [{"symbol": lsym, "ratio_qty": "1", "side": "buy", "position_intent": "buy_to_open"},
                         {"symbol": ssym, "ratio_qty": "1", "side": "sell", "position_intent": "sell_to_open"}]
    assert f["limit_price"] == (2.5 if kind == "debit" else -4.0)
    c = spread_request_fields(so(kind, right, intent="close", qty=3, net=2.5 if kind == "debit" else 4.0))
    assert c["legs"] == [{"symbol": lsym, "ratio_qty": "1", "side": "sell", "position_intent": "sell_to_close"},
                         {"symbol": ssym, "ratio_qty": "1", "side": "buy", "position_intent": "buy_to_close"}]
    assert c["limit_price"] == (-2.5 if kind == "debit" else 4.0)


def test_the_limit_price_sign_lives_in_one_function():
    assert _mleg_limit_price("open", "debit", 1.25) == 1.25
    assert _mleg_limit_price("close", "credit", 1.25) == 1.25
    assert _mleg_limit_price("open", "credit", 1.25) == -1.25
    assert _mleg_limit_price("close", "debit", 1.25) == -1.25
    assert "unconfirmed" in _mleg_limit_price.__doc__.lower()


def test_the_real_alpaca_request_is_an_mleg_limit_day_order():
    pytest.importorskip("alpaca")
    from alpaca.trading.enums import OrderClass, OrderSide, PositionIntent, TimeInForce
    from engine.alpaca_adapter import _alpaca_spread_request
    o = so("credit", "put", qty=2, net=4.0)
    r = _alpaca_spread_request(spread_request_fields(o))
    assert r.order_class == OrderClass.MLEG and r.time_in_force == TimeInForce.DAY and r.qty == 2
    assert r.limit_price == -4.0 and r.client_order_id == o.coid and r.symbol is None
    assert [g.symbol for g in r.legs] == [o.long_symbol, o.short_symbol]
    assert [g.side for g in r.legs] == [OrderSide.BUY, OrderSide.SELL]
    assert [g.position_intent for g in r.legs] == [PositionIntent.BUY_TO_OPEN, PositionIntent.SELL_TO_OPEN]
    assert [float(g.ratio_qty) for g in r.legs] == [1.0, 1.0]


# -- sending ---------------------------------------------------------------------------------------------------
def test_open_is_ledger_first_and_the_order_record_has_the_contract_fields(tmp_path):
    br, led, cl = build(tmp_path)
    seen = []
    orig = cl.submit_order
    cl.submit_order = lambda order_data: (seen.append(kinds(led)), orig(order_data))[1]
    o = so()
    res = br.submit_spread(o, PRE, GOV)
    assert isinstance(res, Pending) and res.order_id == "o-1"
    assert seen == [["order"]]                     # the order record was on the ledger before the send
    p = of(led, "order")[0]
    assert set(p) == {"client_order_id", "intent", "unit", "underlying", "expiry", "right", "long_symbol",
                      "short_symbol", "long_strike", "short_strike", "qty", "net_side", "limit_net",
                      "max_loss_usd", "order_class", "target_net", "stop_net", "exit_by", "broker"}
    assert p["order_class"] == "mleg" and p["broker"] == BROKER and p["unit"] == o.unit
    assert cl.submitted[0]["legs"][0]["position_intent"] == "buy_to_open"
    assert of(led, "note")[-1]["msg"] == "order submitted, not yet filled"


def test_a_close_record_has_no_open_only_fields(tmp_path):
    br, led, cl = build(tmp_path)
    o = so(intent="close")
    assert isinstance(br.submit_spread(o, PRE, held(o)), Pending)
    p = of(led, "order")[0]
    assert p["intent"] == "close" and not {"target_net", "stop_net", "exit_by"} & set(p)


def test_governor_refusal_writes_a_refusal_and_sends_nothing(tmp_path):
    br, led, cl = build(tmp_path)
    o = so(qty=50, net=5.0)          # a loss far above 5% of $2,000
    res = br.submit_spread(o, PRE, GOV)
    assert isinstance(res, Rejection) and res.source == "governor"
    assert cl.submitted == [] and kinds(led) == ["refusal"]
    assert of(led, "refusal")[0]["reasons"] == list(res.reasons) and res.reasons
    assert of(led, "refusal")[0]["client_order_id"] == o.coid


def test_a_close_with_no_held_unit_is_refused_by_the_governor(tmp_path):
    br, led, cl = build(tmp_path)
    res = br.submit_spread(so(intent="close"), PRE, GOV)
    assert isinstance(res, Rejection) and cl.submitted == []


def test_the_limits_without_spread_keys_refuse_every_spread(tmp_path):
    cl, led = FakeClient(), Ledger(tmp_path / "l.jsonl")
    br = AlpacaPaperBroker(led, relaxed_limits(), 10_000, client=cl, env=ENV, stop_path=tmp_path / "NOSTOP")
    assert isinstance(br.submit_spread(so(), PRE, GOV), Rejection) and cl.submitted == []


def test_not_paper_refuses_and_sends_nothing(tmp_path):
    br, led, cl = build(tmp_path)
    cl.paper = False
    res = br.submit_spread(so(), PRE, GOV)
    assert isinstance(res, Rejection) and "paper only" in res.reasons[0] and cl.submitted == []
    br2, led2, cl2 = build(tmp_path / "x") if (tmp_path / "x").mkdir() is None else None
    br2._paper_only = False
    assert isinstance(br2.submit_spread(so(), PRE, GOV), Rejection) and cl2.submitted == []
    with pytest.raises(AdapterError):
        AlpacaPaperBroker(Ledger(tmp_path / "m.jsonl"), LIM, 10_000, paper=False, client=FakeClient(), env=ENV)


def test_a_coid_without_the_prefix_and_a_bad_unit_are_refused(tmp_path):
    br, led, cl = build(tmp_path)
    assert isinstance(br.submit_spread(so(coid="dt-1"), PRE, GOV), Rejection)
    assert isinstance(br.submit_spread(so(unit="XYZ|2026-12-18|call|1|2"), PRE, GOV), Rejection)
    assert isinstance(br.submit_spread(so(), "o", GOV), Rejection)          # a prefix under 3 characters
    assert isinstance(br.submit_spread(so(net=2.001), PRE, GOV), Rejection)  # not whole cents
    assert isinstance(br.submit_spread(so(), PRE, None), Rejection)         # no pot state: nothing is judged blind
    assert cl.submitted == []


def test_the_stop_flag_refuses_an_open_but_not_a_close(tmp_path):
    (tmp_path / "STOP").write_text("x")
    cl, led = FakeClient(), Ledger(tmp_path / "l.jsonl")
    br = AlpacaPaperBroker(led, LIM, 10_000, client=cl, env=ENV, stop_path=tmp_path / "STOP", broker_name=BROKER)
    br._spread_builder = lambda f: f
    assert isinstance(br.submit_spread(so(), PRE, GOV), Rejection) and cl.submitted == []
    c = so(intent="close")
    assert isinstance(br.submit_spread(c, PRE, held(c)), Pending) and len(cl.submitted) == 1


def test_unbuildable_request_is_a_refusal_after_the_order_record(tmp_path):
    br, led, cl = build(tmp_path)
    br._spread_builder = lambda f: 1 / 0
    res = br.submit_spread(so(), PRE, GOV)
    assert isinstance(res, Rejection) and kinds(led) == ["order", "refusal"] and cl.submitted == []


def test_a_send_that_raises_is_unknown_not_a_refusal(tmp_path):
    br, led, cl = build(tmp_path)
    cl.boom = TimeoutError("read timed out")
    res = br.submit_spread(so(), PRE, GOV)
    assert isinstance(res, Pending) and res.order_id is None and res.status == UNKNOWN
    assert kinds(led) == ["order", "note"] and of(led, "note")[0]["msg"] == UNKNOWN


def test_rejected_at_once_is_a_rejection(tmp_path):
    br, led, cl = build(tmp_path)
    cl.result = NS(id="o-9", status=NS(value="rejected"), filled_qty="0", filled_avg_price=None, legs=None)
    res = br.submit_spread(so(), PRE, GOV)
    assert isinstance(res, Rejection) and res.source == "alpaca"
    assert kinds(led) == ["order", "refusal"] and of(led, "refusal")[0]["status"] == "rejected"
    assert br.refresh_pending(60).still_open == []      # the refusal closes it


def test_filled_at_once_writes_the_fill_and_the_final(tmp_path):
    br, led, cl = build(tmp_path)
    o = so(qty=2, net=0.5)
    cl.result = order_obj(o, "filled", 2, 2, 5.10, 2, 3.05)
    res = br.submit_spread(o, PRE, GOV)
    assert isinstance(res, Fill) and res.qty == 2 and res.price == pytest.approx(2.05)
    f = of(led, "fill")[0]
    assert f["qty"] == 2 and f["net_side"] == "debit" and f["net_price"] == pytest.approx(2.05)
    assert (f["long_price"], f["short_price"], f["fees_usd"]) == (5.1, 3.05, 0.0)
    assert of(led, "note")[-1] == {"msg": "order_final", "client_order_id": o.coid, "status": "filled", "broker": BROKER}
    assert br.refresh_pending(60).updated == []


# -- following ------------------------------------------------------------------------------------------------
def test_fill_record_shape_and_net_price_for_each_kind_and_intent(tmp_path):
    cases = [("debit", "open", 5.10, 3.05, 2.05), ("credit", "open", 3.05, 5.10, 2.05),
             ("debit", "close", 5.50, 3.00, 2.50), ("credit", "close", 3.00, 5.50, 2.50)]
    for i, (kind, intent, lpx, spx, net) in enumerate(cases):
        d = tmp_path / str(i)
        d.mkdir()
        br, led, cl = build(d)
        o = so(kind, "call", intent=intent, coid=f"osp-x-{i}")
        st = GOV if intent == "open" else held(o)
        assert isinstance(br.submit_spread(o, PRE, st), Pending)
        cl.by_coid[o.coid] = [order_obj(o, "filled", 1, 1, lpx, 1, spx)]
        out = br.refresh_pending(60)
        assert out.updated == [o.coid] and out.still_open == []
        f = of(led, "fill")[0]
        assert set(f) == {"client_order_id", "intent", "unit", "qty", "net_side", "net_price", "long_price",
                          "short_price", "fees_usd", "filled_at", "broker"}
        assert (f["intent"], f["net_side"], f["unit"]) == (intent, kind, o.unit)
        assert f["net_price"] == pytest.approx(net) and f["net_price"] >= 0
        assert f["filled_at"] == "2026-12-17T15:00:00+00:00" and f["broker"] == BROKER
        assert of(led, "note")[-1]["msg"] == "order_final"
        assert br.refresh_pending(60).updated == []        # idempotent
        assert len(of(led, "fill")) == 1


def test_a_partial_fill_in_two_steps_writes_the_new_quantity_and_price_only(tmp_path):
    br, led, cl = build(tmp_path)
    o = so(qty=3, net=0.3)
    br.submit_spread(o, PRE, GOV)
    cl.by_coid[o.coid] = [order_obj(o, "partially_filled", 1, 1, 5.00, 1, 3.00)]
    out = br.refresh_pending(60)
    assert out.updated == [o.coid] and out.still_open == [o.coid]
    assert [f["qty"] for f in of(led, "fill")] == [1] and not [n for n in of(led, "note") if n["msg"] == "order_final"]
    cl.by_coid[o.coid] = [order_obj(o, "filled", 3, 3, 5.20, 3, 3.00)]    # cumulative averages
    out = br.refresh_pending(60)
    fills = of(led, "fill")
    assert [f["qty"] for f in fills] == [1, 2]
    assert fills[1]["long_price"] == pytest.approx((3 * 5.20 - 5.00) / 2)
    assert fills[1]["short_price"] == pytest.approx(3.00)
    assert fills[1]["net_price"] == pytest.approx(fills[1]["long_price"] - 3.00)
    assert of(led, "note")[-1]["msg"] == "order_final" and br.refresh_pending(60).updated == []


def test_uneven_legs_write_no_fill_warn_once_and_keep_the_order_open(tmp_path):
    br, led, cl = build(tmp_path)
    o = so(qty=2)
    br.submit_spread(o, PRE, GOV)
    cl.by_coid[o.coid] = [order_obj(o, "partially_filled", 1, 2, 5.0, 1, 3.0)]
    out = br.refresh_pending(60)
    assert of(led, "fill") == [] and out.warnings and out.warnings[0][0] == o.coid
    assert out.still_open == [o.coid]
    notes = [n for n in of(led, "note") if n["msg"] == "spread_legs_uneven"]
    assert len(notes) == 1 and (notes[0]["long_filled_qty"], notes[0]["short_filled_qty"]) == (2.0, 1.0)
    br.refresh_pending(60)
    assert len([n for n in of(led, "note") if n["msg"] == "spread_legs_uneven"]) == 1     # not one a refresh
    cl.by_coid[o.coid] = [order_obj(o, "canceled", 1, 2, 5.0, 1, 3.0)]        # final, but still uneven
    out = br.refresh_pending(60)
    assert of(led, "fill") == [] and out.still_open == [o.coid] and out.warnings
    assert not [n for n in of(led, "note") if n["msg"] == "order_final"]      # never closed on half a unit


def test_legs_are_fetched_nested_when_the_lookup_has_none(tmp_path):
    br, led, cl = build(tmp_path)
    o = so()
    br.submit_spread(o, PRE, GOV)
    full = order_obj(o, "filled", 1, 1, 5.0, 1, 3.0)
    cl.by_coid[o.coid] = [order_obj(o, "filled", 1, 1, 5.0, 1, 3.0, legs=False)]
    cl.by_id["o-1"] = full
    br.refresh_pending(60)
    assert of(led, "fill")[0]["net_price"] == pytest.approx(2.0)


@pytest.mark.parametrize("status", ["canceled", "expired", "rejected"])
def test_order_final_on_cancel_expiry_and_rejection_with_nothing_filled(tmp_path, status):
    br, led, cl = build(tmp_path)
    o = so()
    br.submit_spread(o, PRE, GOV)
    cl.by_coid[o.coid] = [order_obj(o, status, 0, 0, None, 0, None)]
    out = br.refresh_pending(60)
    assert out.updated == [o.coid] and out.still_open == [] and of(led, "fill") == []
    assert of(led, "note")[-1] == {"msg": "order_final", "client_order_id": o.coid, "status": status, "broker": BROKER}


def test_a_cancel_after_a_partial_fill_keeps_the_fill_and_ends_the_order(tmp_path):
    br, led, cl = build(tmp_path)
    o = so(qty=2)
    br.submit_spread(o, PRE, GOV)
    cl.by_coid[o.coid] = [order_obj(o, "canceled", 1, 1, 5.0, 1, 3.0)]
    br.refresh_pending(60)
    assert [f["qty"] for f in of(led, "fill")] == [1]
    assert of(led, "note")[-1]["status"] == "canceled"


def test_an_unknown_send_is_found_later_and_followed(tmp_path):
    br, led, cl = build(tmp_path)
    o = so()
    cl.boom = TimeoutError("x")
    br.submit_spread(o, PRE, GOV)
    cl.by_coid[o.coid] = [order_obj(o, "accepted", 0, 0, None, 0, None)]
    out = br.refresh_pending(60)
    assert out.still_open == [o.coid] and of(led, "note")[-1]["msg"] == "order found"
    cl.by_coid[o.coid] = [order_obj(o, "filled", 1, 1, 5.0, 1, 3.0)]
    br.refresh_pending(60)
    assert len(of(led, "fill")) == 1


def test_stock_and_spread_orders_follow_together(tmp_path):
    br, led, cl = build(tmp_path)
    o = so()
    br.submit_spread(o, PRE, GOV)
    cl.result = NS(id="s-1", status=NS(value="accepted"), filled_qty="0", filled_avg_price=None)
    assert isinstance(br.submit(Order("SPY", "buy", 1, 100.0), client_order_id="dt-1"), Pending)
    cl.by_coid[o.coid] = [order_obj(o, "filled", 1, 1, 5.0, 1, 3.0)]
    cl.by_coid["dt-1"] = [NS(id="s-1", status=NS(value="filled"), filled_qty="1", filled_avg_price="100")]
    out = br.refresh_pending(60)
    assert sorted(out.updated) == sorted([o.coid, "dt-1"]) and out.errors == []
    assert of(led, "fill")[-1]["symbol"] == "SPY"


# -- cancel by id and the other paths ---------------------------------------------------------------------------
def test_cancel_by_id_cancels_an_osp_mleg_order_and_refuses_another_prefix(tmp_path):
    br, led, cl = build(tmp_path)
    o = so()
    br.submit_spread(o, PRE, GOV)
    mine = order_obj(o, "accepted", 0, 0, None, 0, None, oid="m-1")
    theirs = NS(id="t-1", client_order_id="dt-9", status=NS(value="accepted"), filled_qty="0", legs=None,
                group_id=None, side=NS(value="buy"), symbol="SPY", qty="1")
    cl.orders = [mine, theirs]
    cl.by_coid[o.coid] = [order_obj(o, "canceled", 0, 0, None, 0, None, oid="m-1")]
    r = br.cancel_by_id("m-1", PRE)
    assert r.ok and r.client_order_id == o.coid and cl.cancelled == ["m-1"]
    assert of(led, "note")[-1]["msg"] == "order_final"            # the follow-up after the cancel
    r2 = br.cancel_by_id("t-1", PRE)
    assert not r2.ok and cl.cancelled == ["m-1"] and kinds(led)[-1] == "refusal"


def test_submit_still_refuses_a_us_option_order(tmp_path):
    br, led, cl = build(tmp_path)
    res = br.submit(Order("SPY261218C00700000", "buy", 1, 1.0, asset_class="us_option"), client_order_id="osp-1")
    assert isinstance(res, Rejection) and cl.submitted == []


# -- units by prefix ------------------------------------------------------------------------------------------------
def test_units_by_prefix_net_opens_and_closes_across_two_pots(tmp_path):
    br, led, cl = build(tmp_path)
    a = so(coid="osp-a")
    a_close = so(intent="close", coid="osp-b")
    b = so("credit", "put", qty=2, net=4.0, coid="osp-c")
    other = so(coid="xsp-1", qty=5)                                   # another pot's prefix
    cl.orders = [order_obj(a, "filled", 3, 3, 5.0, 3, 3.0, oid="1"),
                 order_obj(a_close, "filled", 1, 1, 5.2, 1, 3.0, oid="2"),
                 order_obj(b, "filled", 2, 2, 3.0, 2, 7.0, oid="3"),
                 order_obj(so(coid="osp-d"), "canceled", 0, 0, None, 0, None, oid="4"),
                 order_obj(other, "filled", 5, 5, 5.0, 5, 3.0, oid="5")]
    got = br.spread_units_by_prefix(PRE)
    assert got == {a.unit: 2, b.unit: 2}
    assert br.spread_units_by_prefix("xsp-") == {other.unit: 5}


def test_units_by_prefix_fails_closed_on_uneven_legs_and_on_net_below_zero(tmp_path):
    br, led, cl = build(tmp_path)
    a = so(coid="osp-a")
    cl.orders = [order_obj(a, "partially_filled", 1, 2, 5.0, 1, 3.0)]
    with pytest.raises(AdapterError):
        br.spread_units_by_prefix(PRE)
    cl.orders = [order_obj(so(intent="close", coid="osp-b"), "filled", 1, 1, 5.0, 1, 3.0)]
    with pytest.raises(AdapterError):
        br.spread_units_by_prefix(PRE)
    cl.orders = [order_obj(a, "filled", 1, 1, None, 1, 3.0)]
    with pytest.raises(AdapterError):
        br.spread_units_by_prefix(PRE)


def test_a_full_page_of_orders_raises(tmp_path):
    br, led, cl = build(tmp_path)
    cl.orders = [order_obj(so(coid=f"osp-{i}"), "canceled", 0, 0, None, 0, None, oid=str(i)) for i in range(500)]
    with pytest.raises(AdapterError):
        br.spread_units_by_prefix(PRE)


def test_the_adapter_names_no_pot():
    from pathlib import Path
    src = (Path(__file__).resolve().parent.parent / "engine" / "alpaca_adapter.py").read_text(encoding="utf-8")
    for name in ("engine.spreadtrade", "engine.cryptotrade", "engine.daytrade"):
        assert f"import {name}" not in src and f"from {name}" not in src

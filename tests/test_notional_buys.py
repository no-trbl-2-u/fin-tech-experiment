"""Spec 04, chunk 04.1: a fractional us_equity buy goes to Alpaca as a dollar (notional) order;
every other order goes as a quantity order, as before. Fake client and made-up prices only."""
import sys
from types import ModuleType
from types import SimpleNamespace as NS

import pytest

from engine import alpaca_adapter
from engine.alpaca_adapter import AdapterError, AlpacaPaperBroker, request_fields
from engine.broker import Order, Pending, Rejection
from engine.ledger import Ledger
from helpers import relaxed_limits
from test_alpaca_adapter import ENV, FakeClient

COMMON = {"symbol", "side", "time_in_force", "client_order_id"}


def build(tmp_path, client=None, limits=None, stop_path=None):
    """The adapter with request_fields as its builder, so the fake client sees what would be sent."""
    led = Ledger(tmp_path / "l.jsonl")
    br = AlpacaPaperBroker(led, limits or relaxed_limits(), 10_000, client=client or FakeClient(),
                           env=ENV, request_builder=request_fields,
                           stop_path=stop_path or tmp_path / "NOSTOP")
    return br, led


def crypto(side, qty=0.01, est_price=50_000.0):
    return Order("BTC/USD", side, qty, est_price=est_price, asset_class="crypto")


# -- A1: a fractional equity buy is a dollar order ----------------------------
def test_a1_fractional_equity_buy_reaches_the_client_as_notional(tmp_path):
    c = FakeClient()
    br, led = build(tmp_path, client=c)
    assert isinstance(br.submit(Order("SPY", "buy", 1.5, est_price=100.37)), Pending)
    (sent,) = c.submitted
    assert sent["notional"] == 150.55 and "qty" not in sent      # 150.555 rounded DOWN to cents
    assert sent["symbol"] == "SPY" and sent["side"] == "buy" and sent["time_in_force"] == "day"
    assert len(sent["client_order_id"]) == 36
    assert set(sent) == COMMON | {"notional"}


@pytest.mark.parametrize("qty, est_price, dollars", [
    (1.5, 100.37, 150.55),        # 150.555: down, not to the nearest cent
    (1.1, 3.0, 3.30),             # float product is 3.3000000000000003
    (0.29, 100.0, 29.00),         # float product is 28.999999999999996; flooring that would lose a cent
    (0.07, 100.0, 7.00),          # float product is 7.000000000000001
    (1.234567, 500.0, 617.28),    # 617.2835
    (2.999999, 199.99, 599.96),   # 599.96980001
    (0.5, 2.0, 1.00),             # exactly the $1 minimum
    (1.5, 100, 150.00),           # an int price
])
def test_notional_is_qty_times_est_price_rounded_down_to_cents(qty, est_price, dollars):
    f = request_fields(Order("SPY", "buy", qty, est_price=est_price), "coid-1")
    assert f["notional"] == dollars and "qty" not in f
    assert round(f["notional"], 2) == f["notional"]              # never more than 2 decimals
    assert f["notional"] <= qty * est_price + 1e-9               # never more than it was sized for


# -- A2: every other order is a quantity order, as before ---------------------
def test_a2_sell_whole_buy_and_crypto_reach_the_client_as_qty(tmp_path):
    c = FakeClient(positions=[NS(symbol="SPY", qty="5", asset_class=NS(value="us_equity")),
                              NS(symbol="BTCUSD", qty="0.02", asset_class=NS(value="crypto"))])
    br, led = build(tmp_path, client=c)
    orders = [Order("SPY", "sell", 1.5, est_price=100.37),       # fractional sell
              Order("SPY", "sell", 2, est_price=100.37),         # whole sell
              Order("SPY", "buy", 2, est_price=100.37),          # whole-share buy
              Order("SPY", "buy", 3.0, est_price=100.37),        # whole number held as a float
              crypto("buy", est_price=5_000.0), crypto("sell", est_price=5_000.0)]
    for o in orders:
        assert isinstance(br.submit(o), Pending)
    assert [(s["symbol"], s["side"], s["qty"], s["time_in_force"]) for s in c.submitted] == [
        ("SPY", "sell", 1.5, "day"), ("SPY", "sell", 2, "day"), ("SPY", "buy", 2, "day"),
        ("SPY", "buy", 3.0, "day"), ("BTC/USD", "buy", 0.01, "gtc"), ("BTC/USD", "sell", 0.01, "gtc")]
    for s in c.submitted:
        assert "notional" not in s and set(s) == COMMON | {"qty"}
    assert len({s["client_order_id"] for s in c.submitted}) == len(orders)


def test_fractional_buy_without_est_price_stays_a_qty_order():
    f = request_fields(Order("SPY", "buy", 1.5), "c")
    assert f["qty"] == 1.5 and "notional" not in f and f["time_in_force"] == "day"


def test_fractional_crypto_buy_is_never_notional():
    f = request_fields(crypto("buy", qty=0.123456, est_price=61_234.5), "c")
    assert f["qty"] == 0.123456 and "notional" not in f and f["time_in_force"] == "gtc"


def test_request_fields_always_has_exactly_one_of_qty_and_notional():
    seen = set()
    for asset_class, symbol in (("us_equity", "SPY"), ("crypto", "BTC/USD")):
        for side in ("buy", "sell"):
            for qty in (1, 2.0, 1.5, 0.433333, 12.000001):
                for est_price in (None, 3.0, 100.37, 50_000.0):
                    f = request_fields(Order(symbol, side, qty, est_price=est_price,
                                             asset_class=asset_class), "c")
                    assert ("qty" in f) != ("notional" in f)
                    assert set(f) - {"qty", "notional"} == COMMON
                    notional = (asset_class == "us_equity" and side == "buy"
                                and qty != int(qty) and est_price is not None)
                    assert ("notional" in f) == notional
                    seen.add("notional" in f)
    assert seen == {True, False}


def test_request_fields_client_order_id_is_optional_and_nothing_from_alpaca_py_is_needed(monkeypatch):
    monkeypatch.setitem(sys.modules, "alpaca", None)       # any import of alpaca-py now fails
    assert request_fields(Order("SPY", "buy", 1))["client_order_id"] is None
    assert request_fields(Order("SPY", "buy", 1), "x")["client_order_id"] == "x"
    assert request_fields(Order("SPY", "buy", 1.5, est_price=100.37), "x")["notional"] == 150.55


# -- fail closed: no dollar order under Alpaca's $1 minimum --------------------
def test_request_fields_refuses_a_notional_under_one_dollar():
    for qty, est_price in ((0.001, 500.0), (0.1, 3.0), (0.000001, 100.0), (0.5, 0.0)):
        with pytest.raises(AdapterError):
            request_fields(Order("SPY", "buy", qty, est_price=est_price), "c")


@pytest.mark.parametrize("est_price", [float("nan"), float("inf"), -100.0])
def test_request_fields_refuses_a_price_that_gives_no_dollar_amount(est_price):
    with pytest.raises(AdapterError):
        request_fields(Order("SPY", "buy", 1.5, est_price=est_price), "c")


def test_one_dollar_refusal_still_sends_nothing(tmp_path):
    c = FakeClient()
    br, led = build(tmp_path, client=c)
    r = br.submit(Order("SPY", "buy", 0.001, est_price=500.0))
    assert isinstance(r, Rejection) and r.source == "broker" and "under $1" in r.reasons[0]
    assert c.submitted == [] and [x["kind"] for x in led] == ["refusal"]


def test_dollars_that_floor_under_one_dollar_are_refused_before_the_governor(tmp_path, monkeypatch):
    """The float product can be 1.0 while the cents, rounded down, are 0.99."""
    qty, est_price = 0.660066, 1.51500001515     # float product 1.0 exactly; true product 0.9999999999999999
    assert qty * est_price >= 1.0                # so the old check on the float product lets it through
    with pytest.raises(AdapterError):
        request_fields(Order("SPY", "buy", qty, est_price=est_price), "c")
    called = []
    monkeypatch.setattr(alpaca_adapter, "check", lambda *a: called.append(a))
    c = FakeClient()
    br, led = build(tmp_path, client=c)
    r = br.submit(Order("SPY", "buy", qty, est_price=est_price))
    assert isinstance(r, Rejection) and r.source == "broker" and "under $1" in r.reasons[0]
    assert c.submitted == [] and called == [] and [x["kind"] for x in led] == ["refusal"]


# -- the governor and the stop flag are in front, as before -------------------
def test_governor_refusal_of_a_fractional_buy_sends_nothing(tmp_path):
    c = FakeClient()
    br, led = build(tmp_path, client=c, limits=relaxed_limits(blocked_symbols=["SPY"]))
    r = br.submit(Order("SPY", "buy", 1.5, est_price=100.37))
    assert isinstance(r, Rejection) and r.source == "governor" and c.submitted == []
    assert [x["kind"] for x in led] == ["refusal"]


def test_governor_sees_qty_and_est_price_not_the_dollars(tmp_path, monkeypatch):
    seen = []

    def spy(order, state, limits):
        seen.append(order)
        return NS(allowed=True, reasons=())

    monkeypatch.setattr(alpaca_adapter, "check", spy)
    br, led = build(tmp_path)
    o = Order("SPY", "buy", 1.5, est_price=100.37)
    assert isinstance(br.submit(o), Pending)
    assert seen == [o.to_governor()] and "notional" not in seen[0]


def test_stop_flag_refuses_a_fractional_buy_before_anything_else(tmp_path):
    stop = tmp_path / "STOP"
    stop.write_text("stop")
    c = FakeClient()
    br, led = build(tmp_path, client=c, stop_path=stop)
    r = br.submit(Order("SPY", "buy", 1.5, est_price=100.37))
    assert isinstance(r, Rejection) and r.source == "stop" and c.submitted == []


# -- ledger: two more payload keys, same record format ------------------------
def test_order_record_says_how_the_order_was_sent(tmp_path):
    c = FakeClient(positions=[NS(symbol="SPY", qty="5", asset_class=NS(value="us_equity"))])
    br, led = build(tmp_path, client=c)
    frac = Order("SPY", "buy", 1.5, est_price=100.37)
    for o in (frac, Order("SPY", "buy", 2, est_price=100.37), Order("SPY", "sell", 1.5, est_price=100.37),
              crypto("buy")):
        br.submit(o)
    recs = [r for r in led if r["kind"] == "order"]
    assert [r["payload"]["sent_as"] for r in recs] == ["notional", "qty", "qty", "qty"]
    assert recs[0]["payload"]["notional_usd"] == 150.55
    assert all("notional_usd" not in r["payload"] for r in recs[1:])
    # what was there before is still there, unchanged
    assert recs[0]["payload"]["order"] == frac.to_payload() and recs[0]["payload"]["broker"] == "alpaca_paper"
    assert recs[0]["payload"]["client_order_id"] == c.submitted[0]["client_order_id"]
    assert set(recs[0]) == {"seq", "ts_utc", "kind", "payload", "prev_hash", "hash"}
    assert Ledger(led.path).verify() == (True, None)


def test_ledger_matches_what_the_client_got(tmp_path):
    c = FakeClient()
    br, led = build(tmp_path, client=c)
    br.submit(Order("SPY", "buy", 1.234567, est_price=500.0))
    p = next(r for r in led if r["kind"] == "order")["payload"]
    assert p["sent_as"] == "notional" and p["notional_usd"] == c.submitted[0]["notional"] == 617.28


# -- _alpaca_request only wraps request_fields --------------------------------
@pytest.fixture
def fake_alpaca_py(monkeypatch):
    """Stand-ins for the two alpaca-py modules _alpaca_request imports. Not the real package."""
    class _Enum:
        def __init__(self, value):
            if value not in self.values:
                raise ValueError(value)
            self.value = value

    class OrderSide(_Enum):
        values = ("buy", "sell")

    class TimeInForce(_Enum):
        values = ("day", "gtc", "ioc")

    class MarketOrderRequest:
        def __init__(self, **kw):
            if kw.get("qty") is not None and kw.get("notional") is not None:
                raise ValueError("qty and notional")
            self.kw = kw

    enums, requests = ModuleType("alpaca.trading.enums"), ModuleType("alpaca.trading.requests")
    enums.OrderSide, enums.TimeInForce = OrderSide, TimeInForce
    requests.MarketOrderRequest = MarketOrderRequest
    for name, mod in (("alpaca", ModuleType("alpaca")), ("alpaca.trading", ModuleType("alpaca.trading")),
                      ("alpaca.trading.enums", enums), ("alpaca.trading.requests", requests)):
        monkeypatch.setitem(sys.modules, name, mod)


def test_alpaca_request_builds_the_market_order_from_request_fields(fake_alpaca_py):
    cases = [Order("SPY", "buy", 1.5, est_price=100.37), Order("SPY", "buy", 2, est_price=100.37),
             Order("SPY", "sell", 1.5, est_price=100.37), crypto("buy"), crypto("sell")]
    for o in cases:
        want = request_fields(o, "coid-9")
        kw = dict(alpaca_adapter._alpaca_request(o, "coid-9").kw)
        got = {k: getattr(v, "value", v) for k, v in kw.items()}
        assert got == want                       # same keys: the other of qty/notional is not passed at all
    kw = alpaca_adapter._alpaca_request(cases[0], "coid-9").kw
    assert kw["notional"] == 150.55 and "qty" not in kw and kw["time_in_force"].value == "day"

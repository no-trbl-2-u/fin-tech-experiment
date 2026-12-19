"""Chunk 37.5: the paper adapter's crypto methods, with a fake client (no network, no alpaca-py needed)."""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from decimal import Decimal
from types import SimpleNamespace as NS

import pytest

from engine.alpaca_adapter import (AdapterError, AlpacaPaperBroker, CancelConfirm, crypto_request_fields)
from engine.broker import Fill, Pending, Rejection
from engine.ledger import Ledger
from helpers import relaxed_limits

ROOT = Path(__file__).resolve().parent.parent

ENV = {"APCA_API_KEY_ID": "dummy-id-for-tests", "APCA_API_SECRET_KEY": "dummy-secret-for-tests"}
GOV = {"equity": 10_000.0, "cash": 10_000.0, "cumulative_loss_usd": 0.0, "today_loss_usd": 0.0,
       "orders_today": 0, "positions": {}}


class FakeClient:
    def __init__(self):
        self.acct = NS(equity="10000", cash="10000", last_equity="10000")
        self.submitted, self.cancelled, self.orders, self.by_id = [], [], [], {}
        self.boom = None
        self.result = NS(id="o-1", status=NS(value="accepted"), filled_qty="0", filled_avg_price=None)
        self.reads = []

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

    def get_order_by_id(self, oid, filter=None):
        self.reads.append(oid)
        v = self.by_id[oid]
        return v.pop(0) if isinstance(v, list) and len(v) > 1 else (v[0] if isinstance(v, list) else v)

    def cancel_order_by_id(self, oid):
        self.cancelled.append(oid)


def build(tmp_path, stop=None, **kw):
    cl = FakeClient()
    led = Ledger(tmp_path / "l.jsonl")
    br = AlpacaPaperBroker(led, relaxed_limits(), 10_000, client=cl, env=ENV,
                           stop_path=stop or tmp_path / "NOSTOP", **kw)
    br._crypto_builder = lambda f: dict(f)       # a plain dict stands in for the alpaca-py request
    br._filter_builder = lambda **k: NS(**k)     # likewise the orders filter (never import alpaca-py in-process)
    return br, led, cl


def kinds(led):
    return [r["kind"] for r in led]


def of(led, kind):
    return [r["payload"] for r in led if r["kind"] == kind]


def od(oid, coid, side, qty, px, status="filled", sym="BTC/USD", legs=None):
    return NS(id=oid, client_order_id=coid, side=NS(value=side), filled_qty=qty, filled_avg_price=px,
              status=NS(value=status), symbol=sym, asset_class=NS(value="crypto" if "/" in sym else "us_equity"),
              qty=qty, type=NS(value="market"), legs=legs, group_id=None, group_role=None)


# -- buy ---------------------------------------------------------------------------------------------------
def test_buy_request_fields_and_ledger_first(tmp_path):
    br, led, cl = build(tmp_path)
    seen = {}

    def spy(f):
        seen["kinds"] = kinds(led)       # the "order" record must exist before the request is even built
        return dict(f)
    br._crypto_builder = spy
    r = br.submit_crypto_buy("BTC/USD", Decimal("0.01234500"), "cdt-1", est_price=Decimal("50000"), gov_state=GOV)
    assert isinstance(r, Pending) and r.order_id == "o-1"
    assert "order" in seen["kinds"]
    assert cl.submitted == [{"symbol": "BTC/USD", "side": "buy", "qty": "0.012345", "type": "market",
                             "time_in_force": "gtc", "client_order_id": "cdt-1"}]
    rec = of(led, "order")[0]
    assert rec["sent_as"] == "qty" and rec["qty_str"] == "0.012345" and rec["broker"] == "alpaca_paper"
    assert rec["order"]["asset_class"] == "crypto" and rec["client_order_id"] == "cdt-1"
    json.dumps(rec)


def test_buy_fill_at_once(tmp_path):
    br, led, cl = build(tmp_path)
    cl.result = NS(id="o-2", status=NS(value="filled"), filled_qty="0.5", filled_avg_price="100")
    r = br.submit_crypto_buy("ETH/USD", "0.5", "cdt-2", est_price="100", gov_state=GOV)
    assert isinstance(r, Fill) and r.qty == 0.5
    assert of(led, "fill")[0]["client_order_id"] == "cdt-2"


@pytest.mark.parametrize("sym,qty,px", [("AAPL", "1", "10"), ("BTC/USD", "0", "10"), ("BTC/USD", "-1", "10"),
                                        ("BTC/USD", 0.5, "10"), ("BTC/USD", "1.0000000001", "10"),
                                        ("BTC/USD", "1", None), ("BTC/USD", "1", "0"), ("BTCUSD", "1", "10")])
def test_buy_refusals_send_nothing(tmp_path, sym, qty, px):
    br, led, cl = build(tmp_path)
    r = br.submit_crypto_buy(sym, qty, "cdt-1", est_price=px, gov_state=GOV)
    assert isinstance(r, Rejection) and not cl.submitted
    assert "order" not in kinds(led) and "refusal" in kinds(led)


def test_buy_stop_flag(tmp_path):
    flag = tmp_path / "STOP"
    flag.write_text("x")
    br, led, cl = build(tmp_path, stop=flag)
    r = br.submit_crypto_buy("BTC/USD", "0.01", "cdt-1", est_price="50000", gov_state=GOV)
    assert isinstance(r, Rejection) and r.source == "stop" and not cl.submitted and "order" not in kinds(led)


def test_buy_governor_refusal_and_gov_state_used(tmp_path):
    br, led, cl = build(tmp_path)
    bad = dict(GOV, orders_today=10_000)
    r = br.submit_crypto_buy("BTC/USD", "0.01", "cdt-1", est_price="50000", gov_state=bad)
    assert isinstance(r, Rejection) and r.source == "governor" and not cl.submitted
    cl.acct = None                       # the account is never read when gov_state is given
    assert isinstance(br.submit_crypto_buy("BTC/USD", "0.01", "cdt-2", est_price="50000", gov_state=GOV), Pending)


def test_buy_stop_price_applies_risk_limb(tmp_path):
    br, led, cl = build(tmp_path)
    r = br.submit_crypto_buy("BTC/USD", "0.1", "cdt-1", est_price="50000", stop_price="40000", gov_state=GOV)
    assert isinstance(r, Rejection) and r.source == "governor"      # 1,000 at risk > risk_per_trade_pct
    r = br.submit_crypto_buy("BTC/USD", "0.1", "cdt-1", est_price="50000", stop_price="50000", gov_state=GOV)
    assert isinstance(r, Rejection) and r.source == "broker"       # stop not below the price


def test_unknown_send_is_pending_not_refusal(tmp_path):
    br, led, cl = build(tmp_path)
    cl.boom = TimeoutError("x")
    r = br.submit_crypto_buy("BTC/USD", "0.01", "cdt-1", est_price="50000", gov_state=GOV)
    assert isinstance(r, Pending) and r.status == "submit outcome unknown"
    assert "order" in kinds(led) and "refusal" not in kinds(led)


def test_ended_at_once_is_rejection(tmp_path):
    br, led, cl = build(tmp_path)
    cl.result = NS(id="o-3", status=NS(value="rejected"), filled_qty="0", filled_avg_price=None)
    assert isinstance(br.submit_crypto_buy("BTC/USD", "0.01", "cdt-1", est_price="50000", gov_state=GOV), Rejection)
    assert of(led, "refusal")[0]["order_id"] == "o-3"


# -- sells -------------------------------------------------------------------------------------------------
def test_stop_limit_sell_fields_and_record(tmp_path):
    br, led, cl = build(tmp_path)
    r = br.submit_crypto_stop_limit_sell("BTC/USD", Decimal("0.0123"), "49000.50", Decimal("48900"), "cdt-s1")
    assert isinstance(r, Pending)
    assert cl.submitted == [{"symbol": "BTC/USD", "side": "sell", "qty": "0.0123", "type": "stop_limit",
                             "time_in_force": "gtc", "client_order_id": "cdt-s1",
                             "stop_price": "49000.5", "limit_price": "48900"}]
    rec = of(led, "order")[0]
    assert rec["sent_as"] == "stop_limit" and rec["stop_price"] == "49000.5" and rec["limit_price"] == "48900"


def test_stop_limit_equal_prices_ok_and_bad_ones_refused(tmp_path):
    br, led, cl = build(tmp_path)
    assert isinstance(br.submit_crypto_stop_limit_sell("BTC/USD", "1", "100", "100", "cdt-a"), Pending)
    n = len(cl.submitted)
    for args in [("BTC/USD", "1", "100", "100.01"), ("BTC/USD", "0", "100", "99"), ("BTC/USD", "-1", "100", "99"),
                 ("AAPL", "1", "100", "99"), ("BTC/USD", "1", "0", "0"), ("BTC/USD", "1", "x", "99")]:
        assert isinstance(br.submit_crypto_stop_limit_sell(*args, "cdt-b"), Rejection), args
    assert len(cl.submitted) == n
    assert isinstance(br.submit_crypto_stop_limit_sell("BTC/USD", "2", "100", "99", "cdt-c", max_qty="1"), Rejection)


def test_market_sell_and_bypass_of_stop_flag(tmp_path):
    flag = tmp_path / "STOP"
    flag.write_text("x")
    br, led, cl = build(tmp_path, stop=flag)     # a sell only reduces risk: it still goes
    r = br.submit_crypto_market_sell("SOL/USD", "3.5", "cdt-m1", max_qty=Decimal("3.5"))
    assert isinstance(r, Pending)
    assert cl.submitted == [{"symbol": "SOL/USD", "side": "sell", "qty": "3.5", "type": "market",
                             "time_in_force": "gtc", "client_order_id": "cdt-m1"}]
    assert of(led, "order")[0]["sent_as"] == "qty"
    assert isinstance(br.submit_crypto_market_sell("SOL/USD", "3.6", "cdt-m2", max_qty="3.5"), Rejection)
    assert isinstance(br.submit_crypto_market_sell("SPY", "1", "cdt-m3"), Rejection)
    assert len(cl.submitted) == 1


def test_paper_guard_every_method(tmp_path):
    br, led, cl = build(tmp_path)
    br._paper_only = False
    assert isinstance(br.submit_crypto_buy("BTC/USD", "1", "cdt-1", est_price="1", gov_state=GOV), Rejection)
    assert isinstance(br.submit_crypto_stop_limit_sell("BTC/USD", "1", "2", "1", "cdt-2"), Rejection)
    assert isinstance(br.submit_crypto_market_sell("BTC/USD", "1", "cdt-3"), Rejection)
    assert not br.cancel_order_by_id("o-1").ok
    assert not cl.submitted and not cl.cancelled
    cl2 = FakeClient()
    cl2.paper = False
    led2 = Ledger(tmp_path / "l2.jsonl")
    b2 = AlpacaPaperBroker(led2, relaxed_limits(), 10_000, client=cl2, env=ENV, stop_path=tmp_path / "NOSTOP")
    assert isinstance(b2.submit_crypto_market_sell("BTC/USD", "1", "cdt-4"), Rejection) and not cl2.submitted
    with pytest.raises(AdapterError):
        AlpacaPaperBroker(led, relaxed_limits(), 10_000, paper=False, client=cl, env=ENV)


def test_real_alpaca_requests_build():
    if importlib.util.find_spec("alpaca") is None:   # find_spec does not import: only the subprocess holds alpaca
        pytest.skip("alpaca-py is not installed")
    code = (
        "from decimal import Decimal\n"
        "from alpaca.trading.requests import MarketOrderRequest, StopLimitOrderRequest\n"
        "from engine.alpaca_adapter import _alpaca_crypto_request, crypto_request_fields\n"
        "m = _alpaca_crypto_request(crypto_request_fields('BTC/USD', 'buy', Decimal('0.5'), 'cdt-1'))\n"
        "s = _alpaca_crypto_request(crypto_request_fields('BTC/USD', 'sell', Decimal('0.5'), 'cdt-2',"
        " Decimal('99'), Decimal('98')))\n"
        "assert isinstance(m, MarketOrderRequest) and m.qty == 0.5 and m.time_in_force.value == 'gtc'\n"
        "assert isinstance(s, StopLimitOrderRequest) and s.stop_price == 99 and s.limit_price == 98\n"
        "assert s.type.value == 'stop_limit'\n")
    r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


# -- cancel ------------------------------------------------------------------------------------------------
def test_cancel_by_id_and_prefix(tmp_path):
    br, led, cl = build(tmp_path)
    cl.by_id["o-9"] = od("o-9", "cdt-x", "sell", "0", None, "new")
    cl.by_id["o-8"] = od("o-8", "dt-x", "sell", "0", None, "new")
    assert not br.cancel_order_by_id("o-8", prefix="cdt-").ok and not cl.cancelled
    r = br.cancel_order_by_id("o-9", prefix="cdt-")
    assert r.ok and r.client_order_id == "cdt-x" and cl.cancelled == ["o-9"]
    assert [p["msg"] for p in of(led, "note")] == ["cancel_requested", "cancel_result"]
    assert not br.cancel_order_by_id("").ok


def test_confirm_cancel_retries_then_confirms(tmp_path):
    br, led, cl = build(tmp_path)
    cl.by_id["o-1"] = [od("o-1", "c", "sell", "0", None, "pending_cancel"), od("o-1", "c", "sell", "0", None, "new"),
                       od("o-1", "c", "sell", "0", None, "canceled")]
    sleeps = []
    c = br.confirm_cancel("o-1", tries=5, wait_s=0.5, sleep=sleeps.append)
    assert c == CancelConfirm(True, "canceled", 3, "0") and sleeps == [0.5, 0.5]
    assert of(led, "note")[-1]["msg"] == "cancel_confirmed"


def test_confirm_cancel_gives_up_and_reports_filled(tmp_path):
    br, led, cl = build(tmp_path)
    cl.by_id["o-1"] = od("o-1", "c", "sell", "0", None, "pending_cancel")
    sleeps = []
    c = br.confirm_cancel("o-1", tries=3, sleep=sleeps.append)
    assert not c.confirmed and c.tries == 3 and len(sleeps) == 2
    assert of(led, "note")[-1]["msg"] == "cancel_unconfirmed"
    cl.by_id["o-2"] = od("o-2", "c", "sell", "0.4", "99", "filled")
    c = br.confirm_cancel("o-2", sleep=sleeps.append)
    assert c.confirmed and c.status == "filled" and c.filled_qty == "0.4"
    c = br.confirm_cancel("missing", tries=2, sleep=sleeps.append)       # read errors count as tries
    assert not c.confirmed and c.tries == 2


# -- fractional positions by prefix ------------------------------------------------------------------------
def test_crypto_positions_prefixes_kept_apart_and_fee(tmp_path):
    br, led, cl = build(tmp_path)
    cl.orders = [
        od("1", "cdt-a", "buy", "0.5", "100"),
        od("2", "cdt-b", "buy", "0.25", "200", sym="BTC/USD"),
        od("3", "cdt-c", "sell", "0.1", "110"),
        od("4", "cdt-d", "buy", "1", "10", sym="ETH/USD"),
        od("6", "dt-a", "buy", "100", "5", sym="SPY"),                      # stock pot's order: not ours
        od("7", "dt-b", "buy", "9", "5", sym="BTC/USD"),                    # another prefix on the same coin
        od("8", "cdt-f", "buy", "0", None, status="new", sym="SOL/USD"),      # unfilled: ignored
        od("9", "cdt-g", "buy", "100", "5", sym="SPY"),                     # a stock with our prefix is ignored
    ]
    pos = br.crypto_positions_by_prefix("cdt-")
    assert set(pos) == {"BTC/USD", "ETH/USD"}
    b = pos["BTC/USD"]
    assert b["gross_qty"] == Decimal("0.65") and b["net_qty"] == Decimal("0.65")
    assert b["avg_entry_price"] == (Decimal("50") + Decimal("50")) / Decimal("0.75")
    fee = br.crypto_positions_by_prefix("cdt-", fee_taker_bps=25)
    assert fee["BTC/USD"]["gross_qty"] == Decimal("0.65")
    assert fee["BTC/USD"]["net_qty"] == Decimal("0.75") * Decimal("0.9975") - Decimal("0.1")
    assert fee["ETH/USD"]["net_qty"] == Decimal("0.9975") and fee["ETH/USD"]["gross_qty"] == 1
    assert set(br.crypto_positions_by_prefix("dt-")) == {"BTC/USD"}
    assert br.crypto_positions_by_prefix("dt-")["BTC/USD"]["gross_qty"] == Decimal("9")


def test_crypto_positions_net_short_and_bad_fee(tmp_path):
    br, led, cl = build(tmp_path)
    cl.orders = [od("1", "cdt-a", "buy", "0.5", "100"), od("2", "cdt-b", "sell", "0.6", "100")]
    with pytest.raises(AdapterError):
        br.crypto_positions_by_prefix("cdt-")
    for bad in (-1, 10000, "x", 1.5):
        with pytest.raises(AdapterError):
            br.crypto_positions_by_prefix("cdt-", fee_taker_bps=bad)


def test_selling_the_net_leaves_nothing(tmp_path):
    br, led, cl = build(tmp_path)
    cl.orders = [od("1", "cdt-a", "buy", "0.123456789", "100")]
    net = br.crypto_positions_by_prefix("cdt-", 25)["BTC/USD"]["net_qty"]
    cl.orders.append(od("2", "cdt-b", "sell", str(net), "101"))
    assert br.crypto_positions_by_prefix("cdt-", 25) == {}


# ---- chunk 37.22: crypto_qty_available -------------------------------------------------------------------------------

def _pos(symbol, asset, qty, avail="unset"):
    p = NS(symbol=symbol, asset_class=NS(value=asset), qty=qty)
    if avail != "unset":
        p.qty_available = avail
    return p


def test_crypto_qty_available_maps_symbols_keeps_decimals_and_ignores_stocks(tmp_path):
    br, _, cl = build(tmp_path)
    cl.get_all_positions = lambda: [_pos("BTCUSD", "crypto", "0.020643662", "0.020643661"),
                                    _pos("AAPL", "us_equity", "5", "5"), _pos("ETHUSD", "crypto", "1.5", "1.5")]
    out = br.crypto_qty_available()
    assert out == {"BTC/USD": Decimal("0.020643661"), "ETH/USD": Decimal("1.5")}
    assert all(isinstance(v, Decimal) for v in out.values())


def test_crypto_qty_available_falls_back_to_qty(tmp_path):
    br, _, cl = build(tmp_path)
    cl.get_all_positions = lambda: [_pos("BTCUSD", "crypto", "0.25"), _pos("ETHUSD", "crypto", "2", None),
                                    _pos("SOLUSD", "crypto", "3", "not-a-number")]
    assert br.crypto_qty_available() == {"BTC/USD": Decimal("0.25"), "ETH/USD": Decimal("2"),
                                         "SOL/USD": Decimal("3")}


def test_crypto_qty_available_names_only_the_exception_type_and_sends_nothing(tmp_path):
    br, led, cl = build(tmp_path)

    def boom():
        raise RuntimeError("secret-bearing text")
    cl.get_all_positions = boom
    n = len(list(led))
    with pytest.raises(AdapterError) as e:
        br.crypto_qty_available()
    assert "RuntimeError" in str(e.value) and "secret" not in str(e.value)
    assert cl.submitted == [] and len(list(led)) == n


# -- chunk 37.23: the probe, a labelled far-off limit buy -------------------------------------------------------
def test_limit_request_fields_have_a_limit_price_and_no_stop_price():
    f = crypto_request_fields("BTC/USD", "buy", Decimal("0.0002"), "cdt-probe-1", limit_price=Decimal("23500.5"))
    assert f == {"symbol": "BTC/USD", "side": "buy", "qty": "0.0002", "type": "limit", "time_in_force": "gtc",
                 "client_order_id": "cdt-probe-1", "limit_price": "23500.5"}


def test_real_alpaca_limit_request_builds():
    if importlib.util.find_spec("alpaca") is None:
        pytest.skip("alpaca-py is not installed")
    code = (
        "from decimal import Decimal\n"
        "from alpaca.trading.requests import LimitOrderRequest\n"
        "from engine.alpaca_adapter import _alpaca_crypto_request, crypto_request_fields\n"
        "m = _alpaca_crypto_request(crypto_request_fields('BTC/USD', 'buy', Decimal('0.0002'), 'cdt-probe-1',"
        " limit_price=Decimal('23500.5')))\n"
        "assert isinstance(m, LimitOrderRequest) and m.limit_price == 23500.5 and m.time_in_force.value == 'gtc'\n"
        "assert m.type.value == 'limit' and m.side.value == 'buy' and m.client_order_id == 'cdt-probe-1'\n")
    r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


def test_probe_buy_sends_one_gtc_limit_and_labels_the_order_record(tmp_path):
    br, led, cl = build(tmp_path)
    r = br.submit_crypto_probe_buy("BTC/USD", Decimal("0.0004"), Decimal("23500.5"), "cdt-probe-2026-12-14-ab12cd34",
                                   probe_prefix="cdt-probe-", gov_state=GOV)
    assert isinstance(r, Pending) and r.order_id == "o-1"
    assert cl.submitted == [{"symbol": "BTC/USD", "side": "buy", "qty": "0.0004", "type": "limit",
                             "time_in_force": "gtc", "client_order_id": "cdt-probe-2026-12-14-ab12cd34",
                             "limit_price": "23500.5"}]
    rec = of(led, "order")[0]
    assert rec["probe"] is True and rec["type"] == "limit" and rec["limit_price"] == "23500.5"
    assert rec["order"]["order_type"] == "limit" and rec["order"]["est_price"] == 23500.5 and rec["qty_str"] == "0.0004"
    assert of(led, "note")[0]["msg"] == "order submitted, not yet filled"


@pytest.mark.parametrize("coid", ["cdt-1", "cdt-2026-12-14-1-ab", "probe-x", None])
def test_probe_buy_refuses_an_id_that_does_not_say_probe(tmp_path, coid):
    br, led, cl = build(tmp_path)
    r = br.submit_crypto_probe_buy("BTC/USD", "0.0004", "23500.5", coid, probe_prefix="cdt-probe-", gov_state=GOV)
    assert isinstance(r, Rejection) and not cl.submitted
    assert of(led, "refusal") and of(led, "refusal")[0].get("probe") is True


def test_probe_buy_stop_flag_sends_nothing_and_records_a_labelled_refusal(tmp_path):
    flag = tmp_path / "STOP"
    flag.write_text("x")
    br, led, cl = build(tmp_path, stop=flag)
    r = br.submit_crypto_probe_buy("BTC/USD", "0.0004", "23500.5", "cdt-probe-1", probe_prefix="cdt-probe-", gov_state=GOV)
    assert isinstance(r, Rejection) and r.source == "stop" and not cl.submitted
    assert of(led, "refusal")[0]["probe"] is True and not of(led, "order")


def test_probe_buy_governor_refusal_sends_nothing(tmp_path):
    br, led, cl = build(tmp_path)
    r = br.submit_crypto_probe_buy("BTC/USD", "0.0004", "23500.5", "cdt-probe-1", probe_prefix="cdt-probe-",
                                   gov_state={**GOV, "orders_today": 10_000})
    assert isinstance(r, Rejection) and r.source == "governor" and not cl.submitted
    assert of(led, "refusal")[0]["probe"] is True


def test_probe_buy_that_raises_writes_the_usual_unknown_note_with_the_answer(tmp_path):
    br, led, cl = build(tmp_path)

    class E(Exception):
        status_code, code, message = 403, 40310000, "request is forbidden"
    cl.boom = E()
    r = br.submit_crypto_probe_buy("BTC/USD", "0.0004", "23500.5", "cdt-probe-1", probe_prefix="cdt-probe-", gov_state=GOV)
    assert isinstance(r, Pending) and r.order_id is None and r.status == "submit outcome unknown"
    n = of(led, "note")[0]
    assert n["msg"] == "submit outcome unknown" and n["http_status"] == 403 and n["broker_code"] == 40310000
    assert "request_id" in n and "broker_message" in n and of(led, "order")[0]["probe"] is True
    assert br.send_detail("cdt-probe-1")["http_status"] == 403


def test_a_probe_that_filled_is_a_real_fill_labelled_probe(tmp_path):
    br, led, cl = build(tmp_path)
    cl.result = NS(id="o-3", status=NS(value="filled"), filled_qty="0.0004", filled_avg_price="23500.5")
    r = br.submit_crypto_probe_buy("BTC/USD", "0.0004", "23500.5", "cdt-probe-1", probe_prefix="cdt-probe-", gov_state=GOV)
    assert isinstance(r, Fill)
    assert of(led, "fill")[0]["probe"] is True and of(led, "fill")[0]["qty"] == 0.0004


def test_a_probe_that_fills_later_is_booked_as_a_probe_fill_by_refresh_pending(tmp_path):
    br, led, cl = build(tmp_path)
    br.submit_crypto_probe_buy("BTC/USD", "0.0004", "23500.5", "cdt-probe-1", probe_prefix="cdt-probe-", gov_state=GOV)
    cl.get_order_by_client_id = lambda c: NS(id="o-1", status=NS(value="filled"), filled_qty="0.0004",
                                             filled_avg_price="23500.5")
    br.refresh_pending(30)
    f = of(led, "fill")
    assert len(f) == 1 and f[0]["probe"] is True and f[0]["client_order_id"] == "cdt-probe-1"


@pytest.mark.parametrize("prefix", [None, "cdt-", "probe", "", 5])
def test_probe_buy_refuses_a_prefix_that_does_not_end_with_probe(tmp_path, prefix):
    br, led, cl = build(tmp_path)
    r = br.submit_crypto_probe_buy("BTC/USD", "0.0004", "23500.5", "cdt-probe-1", probe_prefix=prefix, gov_state=GOV)
    assert isinstance(r, Rejection) and not cl.submitted


# -- 42.6 (A6): the sells take an optional exit reason, written on the order record -------------------------------
sys.path.insert(0, str(ROOT / "tests"))
from ledger_fields import drop_added_fields  # noqa: E402

STOP_WHY = {"kind": "stop", "rule": "decision stop", "at": "2026-12-10T14:00:00+00:00", "stop_price": 49000.5,
            "parent_client_order_id": "cdt-p1", "source": "crypto_order"}
FLAT_WHY = {"kind": "flatten", "rule": "flat_from 20:50", "at": "2026-12-10T20:50:00+00:00", "stop_price": None,
            "parent_client_order_id": None, "source": "crypto_flatten"}


def _strip(recs):
    return [{k: v for k, v in r.items() if k not in ("ts_utc", "hash", "prev_hash")} for r in recs]


def test_42_6_stop_limit_sell_writes_why(tmp_path):
    br, led, cl = build(tmp_path)
    assert isinstance(br.submit_crypto_stop_limit_sell("BTC/USD", "1", "100", "99", "cdt-s", why=STOP_WHY), Pending)
    assert of(led, "order")[0]["why"] == STOP_WHY


def test_42_6_market_sell_writes_why(tmp_path):
    br, led, cl = build(tmp_path)
    assert isinstance(br.submit_crypto_market_sell("SOL/USD", "3.5", "cdt-m", max_qty="3.5", why=FLAT_WHY), Pending)
    assert of(led, "order")[0]["why"] == FLAT_WHY


def test_42_6_without_why_the_records_and_the_request_are_as_before(tmp_path):
    outs = []
    for name, kw in (("a", {}), ("b", {"why": STOP_WHY})):
        (tmp_path / name).mkdir()
        br, led, cl = build(tmp_path / name)
        br.submit_crypto_stop_limit_sell("BTC/USD", "1", "100", "99", "cdt-s", **kw)
        br.submit_crypto_market_sell("SOL/USD", "3.5", "cdt-m", **{k: v for k, v in kw.items()})
        outs.append((cl.submitted, list(led)))
    (sent_a, recs_a), (sent_b, recs_b) = outs
    assert all("why" not in r["payload"] for r in recs_a)
    assert sent_a == sent_b
    assert _strip(drop_added_fields(recs_b)) == _strip(recs_a)


def test_42_6_a_refused_crypto_sell_writes_no_why(tmp_path):
    br, led, cl = build(tmp_path)
    assert isinstance(br.submit_crypto_market_sell("SOL/USD", "4", "cdt-m", max_qty="3.5", why=FLAT_WHY), Rejection)
    assert cl.submitted == [] and all("why" not in r["payload"] for r in led)

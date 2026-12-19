"""Plan 42.3, acceptance A3: the adapter's governor refusal carries facts and order_size; no other refusal does,
and nothing but those two added fields differs from what was written before (tests/ledger_fields.py)."""
import pytest

from engine.broker import Rejection
from ledger_fields import drop_added_fields
from helpers import relaxed_limits
import test_alpaca_adapter as ta
import test_alpaca_adapter_crypto as tc

KEYS = {"code", "rule", "limit_key", "limit", "cap", "measured", "unit"}
SIZE_KEYS = {"symbol", "side", "qty", "est_price", "notional_usd"}


def sub(tmp_path, name):
    (tmp_path / name).mkdir()
    return tmp_path / name


def refusal(led):
    (r,) = [x["payload"] for x in led if x["kind"] == "refusal"]
    return r


def check_shape(p, code, symbol, side, qty, px, notional):
    assert p["source"] == "governor"
    assert p["facts"] and all(set(f) == KEYS for f in p["facts"])
    assert code in [f["code"] for f in p["facts"]]
    assert set(p["order_size"]) == SIZE_KEYS
    assert p["order_size"] == {"symbol": symbol, "side": side, "qty": qty, "est_price": px, "notional_usd": notional}


def test_submit_governor_refusal_has_facts_and_size(tmp_path):
    br, led = ta.build(tmp_path, limits=relaxed_limits(max_order_usd=50))
    r = br.submit(ta.order(qty=2, est_price=100.0))
    assert isinstance(r, Rejection) and r.source == "governor"
    p = refusal(led)
    check_shape(p, "max_order", "SPY", "buy", 2, 100.0, 200.0)
    (f,) = [f for f in p["facts"] if f["code"] == "max_order"]
    assert (f["limit_key"], f["limit"], f["cap"], f["measured"]) == ("max_order_usd", 50, 50, 200.0)


def test_bracket_governor_refusal_has_facts_and_size(tmp_path):
    br, led = ta.bbuild(tmp_path)
    r = br.submit_bracket(ta.bracket(qty=100, est_price=100.0, stop_price=95.0, target_price=110.0), ta.DT)
    assert isinstance(r, Rejection) and r.source == "governor"
    check_shape(refusal(led), "risk_per_trade", "SPY", "buy", 100, 100.0, 10_000.0)


def test_crypto_buy_and_probe_governor_refusals_have_facts_and_size(tmp_path):
    br, led, cl = tc.build(tmp_path)
    bad = dict(tc.GOV, orders_today=10_000)
    r = br.submit_crypto_buy("BTC/USD", "0.01", "cdt-1", est_price="50000", gov_state=bad)
    assert isinstance(r, Rejection) and r.source == "governor"
    check_shape(refusal(led), "max_orders_per_day", "BTC/USD", "buy", 0.01, 50000.0, 500.0)
    br, led, cl = tc.build(sub(tmp_path, "p"))
    r = br.submit_crypto_probe_buy("BTC/USD", "0.01", "50000", "cdt-probe-1", probe_prefix="cdt-probe-", gov_state=bad)
    assert isinstance(r, Rejection) and r.source == "governor"
    p = refusal(led)
    assert p["probe"] is True
    check_shape(p, "max_orders_per_day", "BTC/USD", "buy", 0.01, 50000.0, 500.0)


def test_a_refusal_that_is_not_the_governors_carries_none(tmp_path):
    br, led = ta.build(tmp_path)
    r = br.submit(ta.order(qty=0.0001, est_price=100.0))        # fractional under the minimum: the adapter's own
    assert isinstance(r, Rejection) and r.source == "broker"
    p = refusal(led)
    assert "facts" not in p and "order_size" not in p
    br, led = ta.build(sub(tmp_path, "b"), limits=relaxed_limits(blocked_symbols=["SPY"]))
    br._stop_path = tmp_path / "STOP"
    (tmp_path / "STOP").write_text("x")
    r = br.submit(ta.order())
    assert r.source == "stop" and "facts" not in refusal(led)


def test_only_the_two_added_fields_differ_and_the_request_is_the_same(tmp_path):
    """The added fields are the only difference: dropping them leaves exactly the record written before 42.3."""
    br, led = ta.build(tmp_path, limits=relaxed_limits(blocked_symbols=["SPY"]))
    br.submit(ta.order())
    (rec,) = list(led)
    stripped = drop_added_fields(rec)
    assert set(stripped["payload"]) == {"source", "reasons", "order", "broker"}
    assert stripped["payload"]["reasons"] == rec["payload"]["reasons"]
    # a sent order is unchanged in the request and in its records
    c = ta.FakeClient()
    br2, led2 = ta.build(sub(tmp_path, "ok"), client=c)
    br2.submit(ta.order(qty=1))
    assert [x["kind"] for x in led2][0] == "order"
    assert all("facts" not in x["payload"] and "order_size" not in x["payload"] for x in led2)
    assert c.submitted == [("REQ", "SPY", "buy", 1, c.submitted[0][4])]

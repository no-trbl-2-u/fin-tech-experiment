import json
import sys
from types import SimpleNamespace as NS

import pytest

from engine.alpaca_adapter import AdapterError, AlpacaPaperBroker
from engine.broker import Fill, Order, Pending, Rejection
from engine.ledger import Ledger
from helpers import relaxed_limits

ENV = {"APCA_API_KEY_ID": "dummy-id-for-tests", "APCA_API_SECRET_KEY": "dummy-secret-for-tests"}


class FakeClient:
    """Stands in for alpaca TradingClient. Records calls; never touches a network."""

    def __init__(self, equity=10_000.0, cash=10_000.0, last_equity=10_000.0, positions=None,
                 result=None, boom=None):
        self.acct = NS(equity=str(equity), cash=str(cash), last_equity=str(last_equity))
        self.pos = positions or []
        self.submitted = []
        self.boom = boom
        self.result = result or NS(id="abc-1", status=NS(value="accepted"), filled_qty="0",
                                   filled_avg_price=None)

    def get_account(self):
        return self.acct

    def get_all_positions(self):
        return self.pos

    def submit_order(self, order_data):
        if self.boom:
            raise self.boom
        self.submitted.append(order_data)
        return self.result


def build(tmp_path, client=None, limits=None, env=ENV, **kw):
    led = Ledger(tmp_path / "l.jsonl")
    br = AlpacaPaperBroker(led, limits or relaxed_limits(), 10_000, client=client or FakeClient(),
                           env=env, request_builder=lambda o: ("REQ", o.symbol, o.side, o.qty), **kw)
    return br, led


def order(**kw):
    d = dict(symbol="SPY", side="buy", qty=1, est_price=100.0)
    d.update(kw)
    return Order(**d)


def test_refuses_when_paper_is_not_true(tmp_path):
    for bad in (False, None, "true", 1):
        with pytest.raises(AdapterError):
            build(tmp_path, paper=bad)


@pytest.mark.parametrize("env", [{}, {"APCA_API_KEY_ID": "x"}, {"APCA_API_SECRET_KEY": "x"},
                                 {"APCA_API_KEY_ID": "", "APCA_API_SECRET_KEY": "x"}])
def test_refuses_without_both_keys(tmp_path, env):
    with pytest.raises(AdapterError):
        build(tmp_path, env=env)


def test_refuses_live_mode_limits_and_bad_deposit(tmp_path):
    with pytest.raises(AdapterError):
        build(tmp_path, limits=relaxed_limits(mode="live"))
    with pytest.raises(AdapterError):
        AlpacaPaperBroker(Ledger(tmp_path / "x.jsonl"), relaxed_limits(), 0, client=FakeClient(), env=ENV)


def test_construction_does_not_import_alpaca_when_client_injected(tmp_path):
    build(tmp_path)
    assert "alpaca" not in sys.modules


def test_state_reads_from_client(tmp_path):
    c = FakeClient(equity=9_500.0, cash=4_000.0, positions=[NS(symbol="SPY", qty="5")])
    br, _ = build(tmp_path, client=c)
    assert br.equity() == 9_500.0 and br.cash() == 4_000.0 and br.positions() == {"SPY": 5.0}


def test_allowed_order_is_sent_and_logged_pending(tmp_path):
    c = FakeClient()
    br, led = build(tmp_path, client=c)
    r = br.submit(order())
    assert isinstance(r, Pending) and r.order_id == "abc-1" and r.status == "accepted"
    assert c.submitted == [("REQ", "SPY", "buy", 1)]
    assert [x["kind"] for x in led] == ["order", "note"]


def test_filled_order_returns_fill_and_logs_fill(tmp_path):
    c = FakeClient(result=NS(id="z9", status=NS(value="filled"), filled_qty="2", filled_avg_price="101.5"))
    br, led = build(tmp_path, client=c)
    r = br.submit(order(qty=2))
    assert isinstance(r, Fill) and r.qty == 2 and r.price == 101.5 and r.order_id == "z9"
    assert [x["kind"] for x in led] == ["order", "fill"]


def test_governor_refusal_blocks_submit_and_writes_refusal(tmp_path):
    c = FakeClient()
    br, led = build(tmp_path, client=c, limits=relaxed_limits(blocked_symbols=["SPY"]))
    r = br.submit(order())
    assert isinstance(r, Rejection) and r.source == "governor"
    assert c.submitted == []                              # the client was never called
    recs = list(led)
    assert [x["kind"] for x in recs] == ["refusal"] and recs[0]["payload"]["source"] == "governor"


def test_governor_sees_account_losses(tmp_path):
    c = FakeClient(equity=7_000.0, cash=7_000.0)          # deposited 10,000 -> lost 3,000
    br, led = build(tmp_path, client=c, limits=relaxed_limits(permanent_stop_usd=2_000))
    assert isinstance(br.submit(order()), Rejection)
    assert c.submitted == []


def test_daily_order_count_comes_from_ledger(tmp_path):
    c = FakeClient()
    br, led = build(tmp_path, client=c, limits=relaxed_limits(max_orders_per_day=1))
    assert isinstance(br.submit(order()), Pending)
    assert isinstance(br.submit(order()), Rejection)
    br2 = AlpacaPaperBroker(led, relaxed_limits(max_orders_per_day=1), 10_000, client=c, env=ENV,
                            request_builder=lambda o: "REQ")        # "restart" with same ledger
    assert isinstance(br2.submit(order()), Rejection)


def test_only_us_equity_market_orders(tmp_path):
    br, led = build(tmp_path)
    assert isinstance(br.submit(order(asset_class="crypto")), Rejection)
    assert isinstance(br.submit(order(order_type="limit")), Rejection)


def test_client_error_becomes_rejection_without_message(tmp_path):
    c = FakeClient(boom=RuntimeError("secret detail dummy-secret-for-tests"))
    br, led = build(tmp_path, client=c)
    r = br.submit(order())
    assert isinstance(r, Rejection) and r.source == "alpaca"
    assert "dummy-secret" not in json.dumps(list(led))


def test_keys_never_reach_the_ledger(tmp_path):
    br, led = build(tmp_path)
    br.submit(order())
    text = open(led.path).read()
    assert "dummy-id-for-tests" not in text and "dummy-secret-for-tests" not in text

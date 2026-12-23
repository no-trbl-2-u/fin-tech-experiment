import json
import sys
from types import SimpleNamespace as NS

import pytest

from engine.alpaca_adapter import AdapterError, AlpacaPaperBroker
from engine.broker import Fill, Order, Pending, Rejection
from datetime import datetime, timedelta, timezone

from engine.ledger import Ledger
from engine.reconcile import record_starting_cash, reconcile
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
        self.orders = {}          # client_order_id -> order object the broker "reports"
        self.cancelled = []
        self.cancel_boom = None
        self.open_orders = []     # what get_orders() reports as still open at the broker
        self.orders_boom = None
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

    def get_order_by_client_id(self, coid):
        return self.orders[coid]

    def get_orders(self, filter=None):
        if self.orders_boom:
            raise self.orders_boom
        return list(self.open_orders)

    def cancel_order_by_id(self, oid):
        if self.cancel_boom:
            raise self.cancel_boom
        self.cancelled.append(oid)


def build(tmp_path, client=None, limits=None, env=ENV, **kw):
    led = Ledger(tmp_path / "l.jsonl")
    br = AlpacaPaperBroker(led, limits or relaxed_limits(), 10_000, client=client or FakeClient(),
                           env=env, request_builder=lambda o, c: ("REQ", o.symbol, o.side, o.qty, c), **kw)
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
    assert c.submitted[0][:4] == ("REQ", "SPY", "buy", 1) and len(c.submitted[0][4]) == 36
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


def test_only_us_equity_and_crypto_market_orders(tmp_path):
    br, led = build(tmp_path)
    assert isinstance(br.submit(order(asset_class="us_option")), Rejection)
    assert isinstance(br.submit(order(order_type="limit")), Rejection)


def test_client_error_on_send_is_outcome_unknown_without_message(tmp_path):
    # Was a Rejection before chunk 24.9; a send that raises may have reached Alpaca (S5-B, D27).
    from engine.alpaca_adapter import UNKNOWN
    c = FakeClient(boom=RuntimeError("secret detail dummy-secret-for-tests"))
    br, led = build(tmp_path, client=c)
    r = br.submit(order())
    assert isinstance(r, Pending) and r.status == UNKNOWN
    assert "dummy-secret" not in json.dumps(list(led)) and "secret detail" not in json.dumps(list(led))


def test_keys_never_reach_the_ledger(tmp_path):
    br, led = build(tmp_path)
    br.submit(order())
    text = open(led.path).read()
    assert "dummy-id-for-tests" not in text and "dummy-secret-for-tests" not in text


# -- follow-up, cancel, stop, reconcile --------------------------------------
def api_order(coid, status, qty="0", avg=None, oid="abc-1"):
    return NS(id=oid, client_order_id=coid, status=NS(value=status), filled_qty=qty, filled_avg_price=avg)


def submit_pending(tmp_path, **kw):
    c = FakeClient()
    br, led = build(tmp_path, client=c, **kw)
    assert isinstance(br.submit(order(qty=10)), Pending)
    coid = next(r for r in led if r["kind"] == "order")["payload"]["client_order_id"]
    assert c.submitted[0][4] == coid                       # the id we sent is the id we logged
    return br, led, c, coid


def kinds(led):
    return [(r["kind"], r["payload"].get("msg")) for r in led]


def test_pending_then_filled_is_recorded_once(tmp_path):
    br, led, c, coid = submit_pending(tmp_path)
    c.orders[coid] = api_order(coid, "new")
    r = br.refresh_pending(30)
    assert r.still_open == [coid] and r.updated == []      # nothing new to write
    c.orders[coid] = api_order(coid, "filled", "10", "100.5")
    r = br.refresh_pending(30)
    assert r.updated == [coid]
    recs = list(led)
    fill = [x for x in recs if x["kind"] == "fill"][0]["payload"]
    assert fill["qty"] == 10 and fill["price"] == 100.5 and fill["order_id"] == "abc-1"
    final = [x for x in recs if x["payload"].get("msg") == "order_final"][0]["payload"]
    assert final["status"] == "filled" and final["filled_qty"] == 10 and final["avg_price"] == 100.5


def test_refresh_is_idempotent(tmp_path):
    br, led, c, coid = submit_pending(tmp_path)
    c.orders[coid] = api_order(coid, "filled", "10", "100.5")
    br.refresh_pending(30)
    n = len(list(led))
    r = br.refresh_pending(30)
    assert len(list(led)) == n and r.updated == [] and r.still_open == []
    br2, _ = build(tmp_path, client=c)                     # fresh broker object, same ledger path
    assert len(list(Ledger(led.path))) == n


def test_partial_fill_then_cancelled_records_deltas(tmp_path):
    br, led, c, coid = submit_pending(tmp_path)
    c.orders[coid] = api_order(coid, "partially_filled", "4", "100.0")
    br.refresh_pending(30)
    assert [r["payload"]["qty"] for r in led if r["kind"] == "fill"] == [4]
    assert not any(r["payload"].get("msg") == "order_final" for r in led)   # still open
    c.orders[coid] = api_order(coid, "partially_filled", "7", "101.0")      # cum avg 101 over 7
    br.refresh_pending(30)
    c.orders[coid] = api_order(coid, "canceled", "7", "101.0")
    br.refresh_pending(30)
    br.refresh_pending(30)
    fills = [r["payload"] for r in led if r["kind"] == "fill"]
    assert [f["qty"] for f in fills] == [4, 3]
    assert sum(f["qty"] * f["price"] for f in fills) == pytest.approx(7 * 101.0)   # avg price preserved
    finals = [r["payload"] for r in led if r["payload"].get("msg") == "order_final"]
    assert len(finals) == 1 and finals[0]["status"] == "canceled" and finals[0]["filled_qty"] == 7


def test_immediately_filled_order_is_not_pending(tmp_path):
    c = FakeClient(result=NS(id="z9", status=NS(value="filled"), filled_qty="2", filled_avg_price="101.5"))
    br, led = build(tmp_path, client=c)
    br.submit(order(qty=2))
    assert br.refresh_pending(30).still_open == [] and len(list(led)) == 2


def test_lookup_error_reports_type_only_and_writes_nothing(tmp_path):
    br, led, c, coid = submit_pending(tmp_path)            # fake has no entry -> KeyError
    n = len(list(led))
    r = br.refresh_pending(30)
    assert r.errors == [(coid, "KeyError")] and len(list(led)) == n


def test_stale_orders_are_reported_by_refresh(tmp_path):
    br, led, c, coid = submit_pending(tmp_path)
    c.orders[coid] = api_order(coid, "new")
    later = datetime.now(timezone.utc) + timedelta(minutes=45)
    assert br.refresh_pending(30, now=later).stale == [coid]
    assert br.refresh_pending(30).stale == []


def test_cancel_stale_cancels_old_only_and_logs(tmp_path):
    br, led, c, coid = submit_pending(tmp_path)
    c.orders[coid] = api_order(coid, "partially_filled", "3", "100.0")
    br.cancel_stale(30)                                    # too young: nothing happens
    assert c.cancelled == []
    later = datetime.now(timezone.utc) + timedelta(minutes=45)
    c.orders[coid] = api_order(coid, "canceled", "3", "100.0")
    r = br.cancel_stale(30, now=later)
    assert c.cancelled == ["abc-1"] and r.errors == []
    msgs = [x["payload"].get("msg") for x in led]
    assert msgs.index("cancel_requested") < msgs.index("cancel_result") < msgs.index("order_final")
    assert [x["payload"]["qty"] for x in led if x["kind"] == "fill"] == [3]
    assert br.cancel_stale(30, now=later).updated == []    # finished: not cancelled again
    assert c.cancelled == ["abc-1"]


def test_cancel_failure_is_logged_without_message(tmp_path):
    br, led, c, coid = submit_pending(tmp_path)
    c.orders[coid] = api_order(coid, "new")
    c.cancel_boom = RuntimeError("dummy-secret-for-tests")
    r = br.cancel_stale(30, now=datetime.now(timezone.utc) + timedelta(minutes=45))
    res = [x["payload"] for x in led if x["payload"].get("msg") == "cancel_result"][0]
    assert res["result"] == "cancel failed: RuntimeError" and r.errors
    assert "dummy-secret" not in open(led.path).read()


def test_cancel_bypasses_governor_and_stop_flag(tmp_path):
    flag = tmp_path / "STOP"
    br, led, c, coid = submit_pending(tmp_path, stop_path=flag)
    flag.write_text("")
    c.orders[coid] = api_order(coid, "canceled")
    br.cancel_stale(30, now=datetime.now(timezone.utc) + timedelta(minutes=45))
    assert c.cancelled == ["abc-1"]


def test_stop_flag_refuses_new_orders(tmp_path):
    flag = tmp_path / "STOP"
    c = FakeClient()
    br, led = build(tmp_path, client=c, stop_path=flag)
    assert isinstance(br.submit(order()), Pending)
    flag.write_text("")
    r = br.submit(order())
    assert isinstance(r, Rejection) and r.source == "stop"
    assert len(c.submitted) == 1
    assert list(led)[-1]["kind"] == "refusal"
    flag.unlink()
    assert isinstance(br.submit(order()), Pending)


def test_unreadable_stop_flag_counts_as_stopped(tmp_path, monkeypatch):
    from engine import stop
    assert stop.is_stopped(tmp_path / "nope") is False
    assert stop.is_stopped(None) is True
    (tmp_path / "f").write_text("")
    assert stop.is_stopped(tmp_path / "f" / "STOP") is True        # parent is a file: cannot tell
    assert stop.is_stopped(tmp_path / "nodir" / "STOP") is True    # parent does not exist: cannot tell
    monkeypatch.chdir(tmp_path)
    assert stop.is_stopped("STOP") is False                        # bare name: parent is the current directory
    (tmp_path / "STOP").write_text("")
    assert stop.is_stopped("STOP") is True
    (tmp_path / "STOP").unlink()
    def deny(p):
        raise PermissionError
    monkeypatch.setattr(stop.os, "stat", deny)
    br, led = build(tmp_path, stop_path=tmp_path / "STOP")
    assert isinstance(br.submit(order()), Rejection)


def test_default_stop_path_is_config_stop():
    from engine.alpaca_adapter import DEFAULT_STOP_PATH
    assert DEFAULT_STOP_PATH.parts[-2:] == ("config", "STOP")


def test_reconcile_match_and_mismatch_with_alpaca_fills(tmp_path):
    br, led, c, coid = submit_pending(tmp_path)
    record_starting_cash(led, 10_000)
    c.orders[coid] = api_order(coid, "filled", "10", "100.0")
    br.refresh_pending(30)
    ok = reconcile(led, {"SPY": 10.0}, 9_000.0, tolerance=0.01)
    assert ok.ok and ok.ledger_cash == 9_000.0
    bad = reconcile(led, {"SPY": 9.0}, 8_990.0, tolerance=0.01)
    assert not bad.ok and {d["item"] for d in bad.differences} == {"cash", "position:SPY"}
    assert reconcile(led, {"SPY": 10.0}, 9_000.5, tolerance=1.0).ok       # inside tolerance
    recs = [r for r in led if r["kind"] == "reconcile"]
    assert [r["payload"]["ok"] for r in recs] == [True, False, True]
    assert led.verify() == (True, None)


# --- 24.2 (S5-C): an order still open at the broker counts in positions ---

def open_order(symbol="SPY", side="buy", qty="3", notional=None, filled="0", avg=None, status="new",
               coid="by-hand", asset_class="us_equity"):
    return NS(symbol=symbol, side=NS(value=side), qty=qty, notional=notional, filled_qty=filled,
              filled_avg_price=avg, status=NS(value=status), asset_class=NS(value=asset_class),
              client_order_id=coid)


def test_a5_open_order_unknown_to_the_ledger_counts_in_positions(tmp_path):
    c = FakeClient(positions=[NS(symbol="SPY", qty="2")])
    c.open_orders = [open_order(qty="3", filled="1")]           # 1 of 3 filled: already in the 2 held
    br, led = build(tmp_path, client=c)
    assert list(led) == []
    assert br.positions() == {"SPY": 4.0}                       # 2 held + 2 still to fill
    assert br.open_order_positions() == {"SPY": 2.0}


def test_open_sell_and_crypto_symbol_and_final_status(tmp_path):
    c = FakeClient(positions=[NS(symbol="BTCUSD", qty="0.5", asset_class=NS(value="crypto"))])
    c.open_orders = [open_order(symbol="BTC/USD", side="sell", qty="0.2", asset_class="crypto"),
                     open_order(symbol="QQQ", qty="5", status="filled")]      # a final status is not open
    br, _ = build(tmp_path, client=c)
    assert br.positions() == pytest.approx({"BTC/USD": 0.3})


def test_open_dollar_order_is_sized_by_the_price_given_else_the_position_price(tmp_path):
    from engine.alpaca_adapter import AdapterError
    c = FakeClient()
    c.open_orders = [open_order(qty=None, notional="1000", filled="1", avg="400")]
    br, _ = build(tmp_path, client=c)
    assert br.positions({"SPY": 500.0}) == pytest.approx({"SPY": 1.2})        # $600 left at $500
    with pytest.raises(AdapterError):                                        # no price anywhere: fail closed
        br.positions()
    c.pos = [NS(symbol="SPY", qty="1", current_price="300")]
    assert br.positions() == pytest.approx({"SPY": 3.0})


def test_open_dollar_order_falls_back_to_the_ledger_est_price(tmp_path):
    c = FakeClient()
    br, led = build(tmp_path, client=c)
    assert isinstance(br.submit(order(qty=2.5, est_price=400.0)), Pending)
    coid = [r for r in led if r["kind"] == "order"][0]["payload"]["client_order_id"]
    c.open_orders = [open_order(qty=None, notional="1000", coid=coid)]
    assert br.positions() == pytest.approx({"SPY": 2.5})


def test_listing_open_orders_fails_closed(tmp_path):
    from engine.alpaca_adapter import AdapterError
    c = FakeClient()
    c.orders_boom = RuntimeError("secret detail")
    br, led = build(tmp_path, client=c)
    with pytest.raises(AdapterError) as e:
        br.positions()
    assert "secret" not in str(e.value) and "RuntimeError" in str(e.value)
    r = br.submit(order())                                      # the governor never sees a short count
    assert isinstance(r, Rejection) and c.submitted == []


def test_a_full_page_of_open_orders_fails_closed(tmp_path):
    from engine.alpaca_adapter import AdapterError, OPEN_ORDERS_PAGE
    c = FakeClient()
    c.open_orders = [open_order(coid=f"c{i}") for i in range(OPEN_ORDERS_PAGE)]
    br, _ = build(tmp_path, client=c)
    with pytest.raises(AdapterError):
        br.positions()


def test_governor_position_cap_sees_the_open_order(tmp_path):
    c = FakeClient(equity=10_000.0)
    c.open_orders = [open_order(symbol="XYZ", qty="40")]        # $4,000 at $100 already on its way
    br, _ = build(tmp_path, client=c, limits=relaxed_limits(max_position_pct=50))
    assert isinstance(br.submit(order(symbol="XYZ", qty=5, est_price=100.0)), Pending)      # 45%: allowed
    c.submitted.clear()
    r = br.submit(order(symbol="XYZ", qty=20, est_price=100.0))   # +$2,000 would make 60% (SPY is exempt)
    assert isinstance(r, Rejection) and r.source == "governor" and c.submitted == []


# --- 24.2 fix: open buys and open sells are kept apart, so netting never loosens a check ---

def test_open_buy_does_not_let_a_crypto_sell_through(tmp_path):
    c = FakeClient()
    c.open_orders = [open_order(symbol="BTC/USD", side="buy", qty="1", asset_class="crypto")]
    br, _ = build(tmp_path, client=c)
    r = br.submit(order(symbol="BTC/USD", side="sell", qty=1, est_price=50_000.0, asset_class="crypto"))
    assert isinstance(r, Rejection) and "sold short" in r.reasons[0] and c.submitted == []


def test_open_buy_does_not_let_an_equity_sell_through(tmp_path):
    c = FakeClient()
    c.open_orders = [open_order(symbol="XYZ", side="buy", qty="1")]
    br, _ = build(tmp_path, client=c)
    r = br.submit(order(symbol="XYZ", side="sell", qty=1, est_price=100.0))
    assert isinstance(r, Rejection) and r.source == "governor" and c.submitted == []


def test_open_sell_does_not_loosen_the_position_cap_on_a_buy(tmp_path):
    c = FakeClient(equity=10_000.0, positions=[NS(symbol="XYZ", qty="40")])
    c.open_orders = [open_order(symbol="XYZ", side="sell", qty="40")]     # may never fill
    br, _ = build(tmp_path, client=c, limits=relaxed_limits(max_position_pct=50))
    r = br.submit(order(symbol="XYZ", qty=45, est_price=100.0))           # 85% of equity if the sell is cancelled
    assert isinstance(r, Rejection) and r.source == "governor" and c.submitted == []


def test_open_sell_still_counts_against_a_second_sell(tmp_path):
    c = FakeClient(positions=[NS(symbol="XYZ", qty="40")])
    c.open_orders = [open_order(symbol="XYZ", side="sell", qty="40")]
    br, _ = build(tmp_path, client=c)
    r = br.submit(order(symbol="XYZ", side="sell", qty=10, est_price=100.0))
    assert isinstance(r, Rejection) and c.submitted == []
    assert br.positions() == {"XYZ": 0.0}                                  # sizing still sees the net


def test_positions_are_read_then_orders_listed_then_positions_read_again(tmp_path):
    calls = []
    c = FakeClient()
    c.get_orders = lambda filter=None: calls.append("orders") or []
    c.get_all_positions = lambda: calls.append("positions") or []
    br, _ = build(tmp_path, client=c)
    br.positions()
    assert calls == ["positions", "orders", "positions"]


def test_open_order_with_neither_qty_nor_notional_is_an_adapter_error(tmp_path):
    c = FakeClient(positions=[NS(symbol="SPY", qty="1", current_price="300")])    # a price is known
    c.open_orders = [open_order(qty=None, notional=None)]
    br, _ = build(tmp_path, client=c)
    with pytest.raises(AdapterError):
        br.positions()


class FillsBetweenReads(FakeClient):
    """An open order fills right after get_orders(): gone from the open list and (for a buy) in the
    positions, or (for a sell) out of them. The positions read after the orders read sees it."""
    def __init__(self, held, open_o, held_after):
        super().__init__(equity=100_000.0, cash=100_000.0, last_equity=100_000.0, positions=held)
        self.open_orders = [open_o]
        self.held_after = held_after
        self.armed = True

    def get_orders(self, filter=None):
        out = list(self.open_orders)
        if self.armed:
            self.armed = False
            self.open_orders = []
            self.pos = self.held_after
        return out


@pytest.mark.parametrize("held,o,after", [
    ([NS(symbol="SPY", qty="10", current_price="100")], open_order(side="sell", qty="10"), []),
    ([], open_order(side="buy", qty="19"), [NS(symbol="SPY", qty="19", current_price="100")]),
])
@pytest.mark.parametrize("side", [None, "buy", "sell"])
def test_a_fill_between_the_orders_read_and_the_positions_read_fails_closed(tmp_path, held, o, after, side):
    c = FillsBetweenReads(held, o, after)
    br, _ = build(tmp_path, client=c)
    with pytest.raises(AdapterError):
        br.positions({"SPY": 100.0}, side)
    assert c.submitted == []


def test_steady_positions_across_the_reads_are_not_an_error(tmp_path):
    c = FakeClient(positions=[NS(symbol="SPY", qty="10", current_price="100")])
    c.open_orders = [open_order(side="buy", qty="5")]
    br, _ = build(tmp_path, client=c)
    assert br.positions({"SPY": 100.0}) == {"SPY": 15.0}


# -- 24.9: a send that raised is looked up again (S5-B, D27); a rejection at once is a rejection (S5-H) --
class NotFound(Exception):
    """Stands in for alpaca-py's APIError on a 404: carries status_code, as APIError does."""
    status_code = 404


class TakesThenTimesOut(FakeClient):
    """Port of s5-opus/s2_ambiguous_submit.py and s5-sonnet/t2_timeout.py: Alpaca takes the order,
    then the client's send call raises (a read timeout)."""
    def __init__(self, taken=True, **kw):
        super().__init__(**kw)
        self.taken = taken

    def submit_order(self, order_data):
        coid = order_data[4]
        self.submitted.append(order_data)
        if self.taken:
            self.orders[coid] = api_order(coid, "accepted")
        raise TimeoutError("read timed out dummy-secret-for-tests")

    def get_order_by_client_id(self, coid):
        if coid not in self.orders:
            raise NotFound("order not found")
        return self.orders[coid]


def _sent_coid(led):
    return next(r for r in led if r["kind"] == "order")["payload"]["client_order_id"]


def test_a17_send_that_raised_after_alpaca_took_it_is_followed_and_its_fill_reaches_the_ledger(tmp_path):
    c = TakesThenTimesOut()
    br, led = build(tmp_path, client=c)
    record_starting_cash(led, 10_000.0, broker="alpaca_paper")
    r = br.submit(order(qty=2, est_price=500.0))
    assert not isinstance(r, (Rejection, Fill)), "a send that raised is not a refusal"
    coid = _sent_coid(led)
    assert not any(x["kind"] == "refusal" for x in led)
    note = [x["payload"] for x in led if x["payload"].get("msg") == "submit outcome unknown"]
    assert len(note) == 1 and note[0]["client_order_id"] == coid and note[0]["error"] == "TimeoutError"
    assert "dummy-secret" not in open(led.path).read() and "timed out" not in open(led.path).read()
    # the next run: Alpaca filled it
    c.orders[coid] = api_order(coid, "filled", "2", "501", oid="oid-1")
    c.pos = [NS(symbol="SPY", qty="2")]
    c.acct = NS(equity="10000", cash=str(10_000 - 1002), last_equity="10000")
    assert br.refresh_pending(60).updated == [coid]
    fills = [x["payload"] for x in led if x["kind"] == "fill"]
    assert len(fills) == 1 and fills[0]["qty"] == 2 and fills[0]["price"] == 501.0
    assert br.refresh_pending(60).updated == []                      # idempotent
    assert reconcile(led, br.positions(), br.cash(), 0.01, broker="alpaca_paper", record=False).ok
    assert Ledger(led.path).verify() == (True, None)


def test_a17_send_that_raised_and_alpaca_never_got_is_closed_as_not_received(tmp_path):
    c = TakesThenTimesOut(taken=False)
    br, led = build(tmp_path, client=c)
    br.submit(order())
    coid = _sent_coid(led)
    # too young to conclude: the lookup is reported and the order stays open
    f = br.refresh_pending(60)
    assert f.errors == [(coid, "NotFound")] and f.updated == []
    assert not any(x["payload"].get("msg") == "order_final" for x in led)
    later = datetime.now(timezone.utc) + timedelta(minutes=90)
    f = br.refresh_pending(60, now=later)
    assert f.updated == [coid] and f.errors == []
    (fin,) = [x["payload"] for x in led if x["payload"].get("msg") == "order_final"]
    assert fin["status"] == "not_received" and fin["filled_qty"] == 0 and fin["client_order_id"] == coid
    assert br.refresh_pending(60, now=later).updated == []           # closed: not looked up again
    assert not any(x["kind"] == "fill" for x in led)


@pytest.mark.parametrize("boom", [RuntimeError("connection reset"), type("E500", (Exception,), {"status_code": 500})()])
def test_a17_a_lookup_that_fails_other_than_not_found_leaves_the_order_open(tmp_path, boom):
    c = TakesThenTimesOut(taken=False)
    br, led = build(tmp_path, client=c)
    br.submit(order())
    coid = _sent_coid(led)

    def fails(_):
        raise boom
    c.get_order_by_client_id = fails
    n = len(list(led))
    f = br.refresh_pending(60, now=datetime.now(timezone.utc) + timedelta(days=1))
    assert f.errors == [(coid, type(boom).__name__)] and len(list(led)) == n


def test_a17_not_found_for_an_order_alpaca_acknowledged_is_not_closed(tmp_path):
    br, led, c, coid = submit_pending(tmp_path)              # Alpaca answered with an id
    c.get_order_by_client_id = lambda _: (_ for _ in ()).throw(NotFound("gone"))
    n = len(list(led))
    f = br.refresh_pending(60, now=datetime.now(timezone.utc) + timedelta(days=1))
    assert f.errors == [(coid, "NotFound")] and len(list(led)) == n


def test_a17_a_request_that_cannot_be_built_is_a_refusal_and_nothing_is_sent(tmp_path):
    c = FakeClient()
    led = Ledger(tmp_path / "l.jsonl")

    def bad(o, coid):
        raise AdapterError("cannot build")
    br = AlpacaPaperBroker(led, relaxed_limits(), 10_000, client=c, env=ENV, request_builder=bad)
    r = br.submit(order())
    assert isinstance(r, Rejection) and r.source == "alpaca" and c.submitted == []
    assert not any(x["payload"].get("msg") == "submit outcome unknown" for x in led)


@pytest.mark.parametrize("status", ["rejected", "canceled", "expired"])
def test_a18_order_alpaca_ends_at_once_is_a_rejection_not_pending(tmp_path, status):
    # Port of s5-sonnet/t9_rej.py.
    c = FakeClient(result=NS(id="r1", status=NS(value=status), filled_qty="0", filled_avg_price=None))
    br, led = build(tmp_path, client=c)
    r = br.submit(order())
    assert isinstance(r, Rejection) and r.source == "alpaca" and status in r.reasons[0]
    coid = _sent_coid(led)
    (ref,) = [x["payload"] for x in led if x["kind"] == "refusal"]
    assert ref["client_order_id"] == coid and ref["order_id"] == "r1" and ref["status"] == status
    assert not any(x["payload"].get("msg") == "order submitted, not yet filled" for x in led)
    f = br.refresh_pending(30)                    # closed: not looked up (the fake would KeyError)
    assert f.updated == [] and f.still_open == [] and f.errors == []


def test_m1_unknown_send_found_open_is_noted_so_a_later_404_cannot_close_it(tmp_path):
    c = TakesThenTimesOut()
    br, led = build(tmp_path, client=c)
    br.submit(order(qty=2, est_price=500.0))
    coid = _sent_coid(led)
    assert br.refresh_pending(60).still_open == [coid]        # found open, nothing filled
    (found,) = [x["payload"] for x in led if x["payload"].get("msg") == "order found"]
    assert found["client_order_id"] == coid and found["order_id"]
    assert br.refresh_pending(60).updated == []               # idempotent: no second note
    # Alpaca now answers 404 well past max age: it had answered with an id, so it stays open
    del c.orders[coid]
    later = datetime.now(timezone.utc) + timedelta(minutes=500)
    f = br.refresh_pending(60, now=later)
    assert f.errors == [(coid, "NotFound")]
    assert not any(x["payload"].get("msg") == "order_final" for x in led)
    # a later lookup reports it filled: the fill is recorded
    c.orders[coid] = api_order(coid, "filled", "2", "501", oid="oid-1")
    assert br.refresh_pending(60, now=later).updated == [coid]
    fills = [x["payload"] for x in led if x["kind"] == "fill"]
    assert len(fills) == 1 and fills[0]["qty"] == 2


@pytest.mark.parametrize("status", ["filled", "replaced"])
def test_l1_zero_qty_filled_or_replaced_answer_is_pending_not_a_rejection(tmp_path, status):
    c = FakeClient(result=NS(id="z1", status=NS(value=status), filled_qty="0", filled_avg_price=None))
    br, led = build(tmp_path, client=c)
    r = br.submit(order())
    assert isinstance(r, Pending) and r.order_id == "z1"
    assert not any(x["kind"] == "refusal" for x in led)


# --- spec 28.3: today's loss from the account, and the age of a waiting order (MU-S, MU-Z) ---
def _mu_sub(tmp_path, name):
    d = tmp_path / name
    d.mkdir()
    return d


def _mu_limits(stop_pct=5):
    lim = relaxed_limits()
    lim.pop("daily_loss_stop_usd")
    lim["daily_loss_stop_pct"] = stop_pct
    return lim


# A stop of 5% of equity 9,400 is $470. last_equity 10,000 is a fall of 600 (6%): refused.
# last_equity 9,700 is a fall of 300 (3%): allowed.
def test_mu_s_daily_loss_stop_is_a_share_of_equity_and_a_rise_is_no_loss(tmp_path):
    c = FakeClient(equity=9_400.0, cash=9_400.0, last_equity=10_000.0)
    br, led = build(tmp_path, client=c, limits=_mu_limits())
    r = br.submit(order())
    assert isinstance(r, Rejection) and r.source == "governor"
    assert any("daily loss stop reached" in x for x in r.reasons)
    assert c.submitted == []
    assert br._account_state()["today_loss_usd"] == pytest.approx(600.0)
    # a 3% fall is under the stop: the buy goes through
    c = FakeClient(equity=9_400.0, cash=9_400.0, last_equity=9_700.0)
    br, led = build(_mu_sub(tmp_path, "three"), client=c, limits=_mu_limits())
    assert not isinstance(br.submit(order()), Rejection)
    assert len(c.submitted) == 1
    assert br._account_state()["today_loss_usd"] == pytest.approx(300.0)
    # last_equity equal to equity, far below it, or one dollar below it: never a loss
    for i, last_equity in enumerate([9_400.0, 9_000.0, 9_399.0]):
        c = FakeClient(equity=9_400.0, cash=9_400.0, last_equity=last_equity)
        br, _ = build(_mu_sub(tmp_path, f"flat{i}"), client=c, limits=_mu_limits())
        loss = br._account_state()["today_loss_usd"]
        assert loss == 0.0 and isinstance(loss, float)


def _mu_z_pending(tmp_path):
    br, led, c, coid = submit_pending(tmp_path)
    c.orders[coid] = api_order(coid, "new")
    t0 = datetime.fromisoformat(next(r for r in led if r["kind"] == "order")["ts_utc"])
    return br, c, coid, t0


def test_mu_z_waiting_order_age_is_in_minutes(tmp_path):
    # two minutes old: not stale, nothing cancelled
    br, c, coid, t0 = _mu_z_pending(_mu_sub(tmp_path, "young"))
    now = t0 + timedelta(minutes=2)
    assert br.refresh_pending(30, now=now).stale == []
    r = br.cancel_stale(30, now=now)
    assert c.cancelled == [] and r.still_open == [coid]
    # forty-five minutes old: stale and cancelled
    br, c, coid, t0 = _mu_z_pending(_mu_sub(tmp_path, "old"))
    now = t0 + timedelta(minutes=45)
    assert br.refresh_pending(30, now=now).stale == [coid]
    c.orders[coid] = api_order(coid, "canceled")
    br.cancel_stale(30, now=now)
    assert c.cancelled == ["abc-1"]
    # 30 minutes old with a 30-minute limit is not over it; 30.5 minutes is (30.5 * 60 / 61 = 30
    # would hide it if the divisor were 61)
    br, c, coid, t0 = _mu_z_pending(_mu_sub(tmp_path, "edge"))
    assert br.refresh_pending(30, now=t0 + timedelta(minutes=30)).stale == []
    assert br.refresh_pending(30, now=t0 + timedelta(minutes=30, seconds=30)).stale == [coid]
    assert br.cancel_stale(30, now=t0 + timedelta(minutes=30)).still_open == [coid]
    assert c.cancelled == []


# ---- 26.22 (MU-D, MU-H) ----------------------------------------------------------------------------------

def test_mu_d_the_daily_order_count_counts_this_brokers_order_rows_and_nothing_else(tmp_path):
    from engine.alpaca_adapter import BROKER
    br, led = build(tmp_path)
    o = order().to_payload()
    led.append("refusal", {"source": "governor", "reasons": ["x"], "order": o, "broker": BROKER})
    led.append("note", {"msg": "a note that carries the broker's mark", "broker": BROKER})
    led.append("fill", {"order": o, "broker": BROKER, "qty": 1, "price": 100.0})
    assert br._account_state()["orders_today"] == 0                       # refusals, notes and fills are no orders
    led.append("order", {"order": o, "broker": BROKER, "client_order_id": "a", "sent_as": "qty"})
    led.append("order", {"order": o, "broker": BROKER, "client_order_id": "b", "sent_as": "qty"})
    led.append("order", {"order": o, "broker": "sim", "client_order_id": "c", "sent_as": "qty"})   # not ours
    assert br._account_state()["orders_today"] == 2


def test_mu_h_when_the_governor_check_raises_the_submit_is_a_logged_refusal(tmp_path, monkeypatch):
    import engine.alpaca_adapter as aa

    def boom(*a, **k):
        raise ValueError("malformed account answer")
    monkeypatch.setattr(aa, "check", boom)
    c = FakeClient()
    br, led = build(tmp_path, client=c)
    r = br.submit(order())
    assert isinstance(r, Rejection) and r.source == "governor" and "error before check" in r.reasons[0]
    assert c.submitted == []
    rows = list(led)
    assert [x["kind"] for x in rows] == ["refusal"] and "error before check" in rows[0]["payload"]["reasons"][0]


# --- 32.5 (severity 3 pins; green on today's code) ---

def test_mu3_alpaca_adapter_16_crypto_symbol_is_normalised_only_for_crypto_without_a_slash(tmp_path):
    # Original: "crypto" in ac and "/" not in sym. Under `or`, a slashed crypto symbol becomes
    # "BTC//USD" and an equity whose name ends in a quote currency gets a slash.
    c = FakeClient(positions=[NS(symbol="BTCUSD", qty="1", asset_class=NS(value="crypto")),
                              NS(symbol="ETH/USD", qty="2", asset_class=NS(value="crypto")),
                              NS(symbol="ABUSD", qty="3", asset_class=NS(value="us_equity"))])
    br, _ = build(tmp_path, client=c)
    assert br.positions() == {"BTC/USD": 1.0, "ETH/USD": 2.0, "ABUSD": 3.0}


def _seed_order(led, coid, broker, ts="2026-01-01T00:00:00+00:00"):
    p = {"order": {"symbol": "SPY", "side": "buy", "qty": 1}}
    if broker is not None:
        p["broker"] = broker
    if coid is not None:
        p["client_order_id"] = coid
    led.append("order", p)


def test_mu3_alpaca_adapter_63_93_follow_up_reads_only_this_brokers_labelled_orders(tmp_path):
    # Three orders sit in the ledger: another broker's with a client id, ours with no client id,
    # and ours with a client id. Only the last is looked up and followed.
    c = FakeClient()
    br, led = build(tmp_path, client=c)
    _seed_order(led, "other-1", "some_other_broker")
    _seed_order(led, None, "alpaca_paper")
    _seed_order(led, "ours-1", "alpaca_paper")
    looked_up = []

    def lookup(coid):
        looked_up.append(coid)
        return api_order(coid, "new")
    c.get_order_by_client_id = lookup
    f = br.refresh_pending(60, now=datetime(2026, 1, 1, 0, 5, tzinfo=timezone.utc))
    assert looked_up == ["ours-1"]
    assert f.still_open == ["ours-1"] and f.errors == [] and f.updated == [] and f.stale == []


# ---------------------------------------------------------------------------
# Chunk 35.4 (plan 35, A4 and A5): bracket order, cancel by id, lists by id prefix.
# Fake client only; nothing here needs alpaca-py except the two tests that importorskip it.
# ---------------------------------------------------------------------------
from engine import alpaca_adapter as aa                       # noqa: E402
from engine.alpaca_adapter import BracketOrder, CancelResult   # noqa: E402

NOW = datetime(2026, 12, 10, 15, 0, tzinfo=timezone.utc)
DT = "dt-"


def ao(coid, oid, status="new", side="buy", qty="10", filled="0", avg=None, symbol="SPY", legs=None,
       group=None, role=None, typ="market", stop=None, limit=None, order_class="simple"):
    """One order as the broker reports it (the fields the adapter reads)."""
    return NS(id=oid, client_order_id=coid, status=NS(value=status), side=NS(value=side), qty=qty,
              filled_qty=filled, filled_avg_price=avg, symbol=symbol, legs=legs, group_id=group,
              group_role=role, type=typ, stop_price=stop, limit_price=limit, order_class=order_class)


class BracketClient(FakeClient):
    """FakeClient that also answers get_orders(filter) from `all_orders`, honouring the status asked for."""

    def __init__(self, **kw):
        super().__init__(**kw)
        self.all_orders = []
        self.filters = []
        self.by_id = {}

    def get_orders(self, filter=None):
        if filter is None:
            return list(self.open_orders)
        self.filters.append(filter)
        if self.orders_boom:
            raise self.orders_boom
        return list(self.all_orders)

    def get_order_by_id(self, order_id, filter=None):
        return self.by_id[order_id]


def bbuild(tmp_path, client=None, **kw):
    br, led = build(tmp_path, client=client or BracketClient(), **kw)
    br._bracket_builder = lambda b, c: ("BRACKET", aa.bracket_request_fields(b, c))
    br._filter_builder = lambda **k: NS(**k)
    br._nested_builder = lambda: None
    return br, led


def bracket(**kw):
    d = dict(symbol="SPY", qty=10, est_price=100.0, stop_price=99.5, target_price=101.0,
             client_order_id="dt-2026-12-10-1-aaaa")
    d.update(kw)
    return BracketOrder(**d)


def bracket_kinds(led):
    return [r["kind"] for r in led]


def fills(led):
    return [r["payload"] for r in led if r["kind"] == "fill"]


def test_bracket_is_sent_as_one_request_and_ledgered(tmp_path):
    c = BracketClient()
    br, led = bbuild(tmp_path, client=c)
    r = br.submit_bracket(bracket(), DT)
    assert isinstance(r, Pending) and r.order_id == "abc-1"
    assert len(c.submitted) == 1
    tag, f = c.submitted[0]
    assert tag == "BRACKET"
    assert f == {"symbol": "SPY", "side": "buy", "qty": 10, "time_in_force": "day",
                 "client_order_id": "dt-2026-12-10-1-aaaa", "order_class": "bracket",
                 "take_profit": {"limit_price": 101.0}, "stop_loss": {"stop_price": 99.5}}
    recs = list(led)
    assert bracket_kinds(led) == ["order", "note"]
    p = recs[0]["payload"]
    assert p["sent_as"] == "bracket" and p["broker"] == "alpaca_paper"
    assert p["client_order_id"] == "dt-2026-12-10-1-aaaa"
    assert p["stop_price"] == 99.5 and p["target_price"] == 101.0
    assert p["order"]["symbol"] == "SPY" and p["order"]["side"] == "buy" and p["order"]["qty"] == 10
    assert p["order"]["est_price"] == 100.0 and p["order"]["order_type"] == "market"


@pytest.mark.parametrize("kw,needle", [
    (dict(asset_class="crypto", symbol="BTC/USD"), "us_equity"),
    (dict(asset_class="us_option"), "us_equity"),
    (dict(side="sell"), "buy"),
    (dict(qty=0), "whole"),
    (dict(qty=-1), "whole"),
    (dict(qty=1.5), "whole"),
    (dict(qty=True), "whole"),
    (dict(qty="10"), "whole"),
    (dict(qty=float("nan")), "whole"),
    (dict(stop_price=100.0), "stop"),
    (dict(stop_price=101.5), "stop"),
    (dict(target_price=100.0), "target"),
    (dict(target_price=99.0), "target"),
    (dict(est_price=100.123), "cents"),
    (dict(stop_price=99.555), "cents"),
    (dict(target_price=101.005), "cents"),
    (dict(est_price=float("inf")), "price"),
    (dict(stop_price=float("nan")), "price"),
    (dict(stop_price=0), "price"),
    (dict(stop_price=True), "price"),
    (dict(target_price="101"), "price"),
    (dict(est_price=None), "price"),
    (dict(client_order_id="xx-2026-1"), "prefix"),
    (dict(client_order_id=""), "prefix"),
    (dict(client_order_id=None), "prefix"),
    (dict(client_order_id="dt-" + "x" * 130), "client_order_id"),
    (dict(symbol=""), "symbol"),
    (dict(symbol=None), "symbol"),
])
def test_bracket_that_cannot_be_built_is_refused_and_nothing_is_sent(tmp_path, kw, needle):
    c = BracketClient()
    br, led = bbuild(tmp_path, client=c)
    r = br.submit_bracket(bracket(**kw), DT)
    assert isinstance(r, Rejection) and r.source == "broker"
    assert needle in " ".join(r.reasons)
    assert c.submitted == [] and c.cancelled == []
    recs = list(led)
    assert bracket_kinds(led) == ["refusal"] and recs[0]["payload"]["source"] == "broker"
    assert recs[0]["payload"]["order"]["symbol"] in ("SPY", "", None, "BTC/USD")   # JSON-safe, whatever came in


@pytest.mark.parametrize("prefix", ["", "d", "dt", None, 5, "  "])
def test_bracket_refuses_a_missing_or_too_short_prefix(tmp_path, prefix):
    c = BracketClient()
    br, led = bbuild(tmp_path, client=c)
    r = br.submit_bracket(bracket(client_order_id="d"), prefix)
    assert isinstance(r, Rejection) and "prefix" in " ".join(r.reasons)
    assert c.submitted == [] and bracket_kinds(led) == ["refusal"]


def test_bracket_refused_by_the_governor_risk_limb(tmp_path):
    c = BracketClient()
    br, led = bbuild(tmp_path, client=c)
    # 100 shares x $5 at risk = $500 against 0.5% of $10,000 = $50
    r = br.submit_bracket(bracket(qty=100, est_price=100.0, stop_price=95.0, target_price=110.0), DT)
    assert isinstance(r, Rejection) and r.source == "governor"
    assert any("risk_per_trade_pct" in x for x in r.reasons)
    assert c.submitted == [] and bracket_kinds(led) == ["refusal"]


def test_bracket_refused_by_the_governor_for_a_blocked_symbol(tmp_path):
    c = BracketClient()
    br, led = bbuild(tmp_path, client=c, limits=relaxed_limits(blocked_symbols=["SPY"]))
    r = br.submit_bracket(bracket(), DT)
    assert isinstance(r, Rejection) and r.source == "governor" and c.submitted == []


def test_bracket_refused_when_limits_have_no_risk_per_trade(tmp_path):
    limits = relaxed_limits()
    limits.pop("risk_per_trade_pct")
    c = BracketClient()
    br, led = bbuild(tmp_path, client=c, limits=limits)
    r = br.submit_bracket(bracket(), DT)
    assert isinstance(r, Rejection) and "risk_per_trade_pct" in " ".join(r.reasons)
    assert c.submitted == [] and bracket_kinds(led) == ["refusal"]


def test_bracket_refused_while_the_stop_flag_is_set(tmp_path):
    flag = tmp_path / "STOP"
    flag.write_text("stop")
    c = BracketClient()
    br, led = bbuild(tmp_path, client=c, stop_path=flag)
    r = br.submit_bracket(bracket(), DT)
    assert isinstance(r, Rejection) and r.source == "stop" and c.submitted == []


def test_bracket_that_fails_to_build_after_the_order_record_is_a_refusal_with_its_id(tmp_path):
    c = BracketClient()
    br, led = bbuild(tmp_path, client=c)

    def boom(b, coid):
        raise ValueError("secret detail")
    br._bracket_builder = boom
    r = br.submit_bracket(bracket(), DT)
    assert isinstance(r, Rejection) and r.source == "alpaca" and "secret detail" not in str(r)
    assert c.submitted == []
    recs = list(led)
    assert bracket_kinds(led) == ["order", "refusal"]
    assert recs[1]["payload"]["client_order_id"] == "dt-2026-12-10-1-aaaa"


def test_bracket_send_that_raises_is_outcome_unknown_not_a_refusal(tmp_path):
    c = BracketClient()
    c.boom = TimeoutError("read timed out")
    br, led = bbuild(tmp_path, client=c)
    r = br.submit_bracket(bracket(), DT)
    assert isinstance(r, Pending) and r.order_id is None and r.status == "submit outcome unknown"
    recs = list(led)
    assert bracket_kinds(led) == ["order", "note"]
    assert recs[1]["payload"]["msg"] == "submit outcome unknown" and recs[1]["payload"]["error"] == "TimeoutError"
    assert recs[1]["payload"]["client_order_id"] == "dt-2026-12-10-1-aaaa"


def test_bracket_that_alpaca_rejects_at_once_is_a_rejection(tmp_path):
    c = BracketClient(result=NS(id="r-1", status=NS(value="rejected"), filled_qty="0", filled_avg_price=None))
    br, led = bbuild(tmp_path, client=c)
    r = br.submit_bracket(bracket(), DT)
    assert isinstance(r, Rejection) and r.source == "alpaca"
    assert bracket_kinds(led) == ["order", "refusal"] and list(led)[1]["payload"]["status"] == "rejected"


def test_bracket_entry_that_fills_at_once_is_a_fill(tmp_path):
    c = BracketClient(result=NS(id="f-1", status=NS(value="filled"), filled_qty="10", filled_avg_price="100.02"))
    br, led = bbuild(tmp_path, client=c)
    r = br.submit_bracket(bracket(), DT)
    assert isinstance(r, Fill) and r.qty == 10 and r.price == 100.02 and r.side == "buy"
    f = fills(led)
    assert len(f) == 1 and f[0]["client_order_id"] == "dt-2026-12-10-1-aaaa" and f[0]["side"] == "buy"
    assert bracket_kinds(led) == ["order", "fill"]


def _sent_bracket(tmp_path, **ckw):
    c = BracketClient(**ckw)
    br, led = bbuild(tmp_path, client=c)
    assert isinstance(br.submit_bracket(bracket(), DT), Pending)
    return br, led, c


COID = "dt-2026-12-10-1-aaaa"


def parent(status="filled", filled="10", avg="100.02", legs=None, **kw):
    return ao(COID, "p-1", status=status, qty="10", filled=filled, avg=avg, legs=legs,
              order_class="bracket", group="g-1", role="entry", **kw)


def stop_leg(status="held", filled="0", avg=None, oid="l-stop"):
    return ao("leg-uuid-1", oid, status=status, side="sell", qty="10", filled=filled, avg=avg, typ="stop",
              stop="99.5", group="g-1", role="stop_loss")


def target_leg(status="held", filled="0", avg=None, oid="l-tp"):
    return ao("leg-uuid-2", oid, status=status, side="sell", qty="10", filled=filled, avg=avg, typ="limit",
              limit="101.0", group="g-1", role="take_profit")


def test_refresh_learns_the_entry_fill_then_the_stop_leg_fill_once(tmp_path):
    br, led, c = _sent_bracket(tmp_path)
    c.orders[COID] = parent(legs=[stop_leg("new"), target_leg("held")])
    f = br.refresh_pending(60, now=NOW)
    assert f.updated == [COID] and f.still_open == [COID] and f.errors == []
    assert [x["qty"] for x in fills(led)] == [10] and fills(led)[0]["side"] == "buy"
    assert fills(led)[0]["price"] == pytest.approx(100.02)
    assert not [r for r in led if r["kind"] == "note" and r["payload"].get("msg") == "order_final"]
    n = len(list(led))
    f = br.refresh_pending(60, now=NOW)                       # nothing new: nothing written
    assert len(list(led)) == n and f.updated == [] and f.still_open == [COID]
    # the stop leg fills, the target is cancelled
    c.orders[COID] = parent(legs=[stop_leg("filled", "10", "99.48"), target_leg("canceled")])
    f = br.refresh_pending(60, now=NOW)
    assert f.updated == [COID] and f.still_open == []
    fl = fills(led)
    assert len(fl) == 2
    x = fl[1]
    assert x["side"] == "sell" and x["qty"] == 10 and x["price"] == pytest.approx(99.48)
    assert x["leg"] == "stop_loss" and x["client_order_id"] == COID and x["order_id"] == "l-stop"
    assert x["symbol"] == "SPY" and x["broker"] == "alpaca_paper"
    finals = [r["payload"] for r in led if r["kind"] == "note" and r["payload"].get("msg") == "order_final"]
    assert len(finals) == 1 and finals[0]["client_order_id"] == COID
    n = len(list(led))
    f = br.refresh_pending(60, now=NOW)                       # the group is final: not looked at again
    assert len(list(led)) == n and f.updated == [] and f.still_open == []


def test_refresh_learns_the_target_leg_fill_with_partial_then_rest(tmp_path):
    br, led, c = _sent_bracket(tmp_path)
    c.orders[COID] = parent(legs=[stop_leg("new"), target_leg("partially_filled", "4", "101.0")])
    br.refresh_pending(60, now=NOW)
    c.orders[COID] = parent(legs=[stop_leg("canceled"), target_leg("filled", "10", "101.1")])
    br.refresh_pending(60, now=NOW)
    sells = [x for x in fills(led) if x["side"] == "sell"]
    assert [x["qty"] for x in sells] == [4, 6] and all(x["leg"] == "take_profit" for x in sells)
    assert sells[1]["price"] == pytest.approx((10 * 101.1 - 4 * 101.0) / 6)
    assert sum(x["qty"] * x["price"] for x in sells) == pytest.approx(10 * 101.1)


def test_refresh_keeps_a_bracket_open_while_its_legs_are_open_even_when_entry_is_final(tmp_path):
    br, led, c = _sent_bracket(tmp_path)
    c.orders[COID] = parent(legs=[stop_leg("new"), target_leg("new")])
    for _ in range(3):
        f = br.refresh_pending(60, now=NOW)
    assert f.still_open == [COID]
    assert len(fills(led)) == 1


def test_refresh_closes_a_bracket_whose_entry_was_cancelled_with_its_legs(tmp_path):
    br, led, c = _sent_bracket(tmp_path)
    c.orders[COID] = parent(status="canceled", filled="0", avg=None,
                            legs=[stop_leg("canceled"), target_leg("canceled")])
    f = br.refresh_pending(60, now=NOW)
    assert f.updated == [COID] and f.still_open == [] and fills(led) == []
    finals = [r["payload"] for r in led if r["kind"] == "note" and r["payload"].get("msg") == "order_final"]
    assert len(finals) == 1 and finals[0]["status"] == "canceled"


def test_refresh_reads_legs_through_the_nested_lookup_when_the_order_has_none(tmp_path):
    br, led, c = _sent_bracket(tmp_path)
    c.orders[COID] = parent(legs=None)
    c.by_id["p-1"] = parent(legs=[stop_leg("filled", "10", "99.5"), target_leg("canceled")])
    f = br.refresh_pending(60, now=NOW)
    assert f.errors == [] and f.still_open == []
    assert [x["side"] for x in fills(led)] == ["buy", "sell"]


def test_refresh_keeps_a_filled_bracket_open_when_its_legs_cannot_be_read(tmp_path):
    br, led, c = _sent_bracket(tmp_path)
    c.orders[COID] = parent(legs=None)
    c.by_id["p-1"] = parent(legs=None)
    f = br.refresh_pending(60, now=NOW)
    assert f.still_open == [COID] and len(fills(led)) == 1


def test_refresh_of_a_bracket_whose_send_raised_finds_it_later(tmp_path):
    c = BracketClient()
    c.boom = TimeoutError()
    br, led = bbuild(tmp_path, client=c)
    br.submit_bracket(bracket(), DT)
    c.boom = None
    c.orders[COID] = parent(status="new", filled="0", avg=None, legs=[stop_leg(), target_leg()])
    f = br.refresh_pending(60, now=NOW)
    assert f.still_open == [COID] and f.errors == []
    assert [r["payload"].get("msg") for r in led if r["kind"] == "note"] == ["submit outcome unknown", "order found"]


def test_market_buy_and_sell_are_unchanged_by_the_bracket_work(tmp_path):
    """Pins request fields and ledger records of plain market orders (chunk 35.4)."""
    ns = lambda v, **k: NS(id="m-1", status=NS(value=v), **k)       # noqa: E731
    c = FakeClient(positions=[NS(symbol="SPY", qty="5")], result=ns("accepted", filled_qty="0", filled_avg_price=None))
    led = Ledger(tmp_path / "pin.jsonl")
    br = AlpacaPaperBroker(led, relaxed_limits(), 10_000, client=c, env=ENV, request_builder=aa.request_fields)
    assert isinstance(br.submit(order(qty=2)), Pending)
    c.result = ns("filled", filled_qty="2", filled_avg_price="101.5")
    assert isinstance(br.submit(order(side="sell", qty=2)), Fill)
    buy, sell = c.submitted
    assert buy == {"symbol": "SPY", "side": "buy", "time_in_force": "day", "client_order_id": buy["client_order_id"], "qty": 2}
    assert sell == {"symbol": "SPY", "side": "sell", "time_in_force": "day", "client_order_id": sell["client_order_id"], "qty": 2}
    assert len(buy["client_order_id"]) == 36 and buy["client_order_id"] != sell["client_order_id"]
    recs = list(led)
    assert bracket_kinds(led) == ["order", "note", "order", "fill"]
    o = {"symbol": "SPY", "qty": 2, "est_price": 100.0, "asset_class": "us_equity",
         "order_type": "market", "signal_date": None}
    assert recs[0]["payload"] == {"order": {**o, "side": "buy"}, "broker": "alpaca_paper",
                                  "client_order_id": buy["client_order_id"], "sent_as": "qty"}
    assert recs[1]["payload"] == {"msg": "order submitted, not yet filled", "order_id": "m-1", "status": "accepted",
                                  "client_order_id": buy["client_order_id"], "broker": "alpaca_paper"}
    assert recs[2]["payload"]["sent_as"] == "qty" and recs[2]["payload"]["order"]["side"] == "sell"
    assert recs[3]["payload"] == {"symbol": "SPY", "side": "sell", "qty": 2.0, "price": 101.5, "order_id": "m-1",
                                  "client_order_id": sell["client_order_id"], "status": "filled",
                                  "broker": "alpaca_paper"}


def test_submit_with_a_given_client_order_id_uses_it_and_default_still_makes_a_uuid(tmp_path):
    c = FakeClient()
    br, led = build(tmp_path, client=c)
    br.submit(order(), client_order_id="dt-x-1")
    br.submit(order())
    assert c.submitted[0][4] == "dt-x-1" and len(c.submitted[1][4]) == 36
    assert list(led)[0]["payload"]["client_order_id"] == "dt-x-1"


def test_constructing_still_refuses_unless_paper_is_exactly_true_and_stores_no_key(tmp_path):
    for bad in (False, None, "true", 1, 0):
        with pytest.raises(AdapterError):
            build(tmp_path, paper=bad)
    br, led = build(tmp_path)
    assert "dummy-secret-for-tests" not in repr(vars(br)) and "dummy-id-for-tests" not in repr(vars(br))


# -- cancel by id, lists by prefix ------------------------------------------------------------------------------

def book(c):
    """An account shared by two tracks. Ours: a bracket with a filled entry and live legs, plus a plain open
    limit-less order. Theirs (daily track): a uuid-id order for the same symbol."""
    c.all_orders = [
        parent(legs=[stop_leg("new"), target_leg("new")]),
        ao("dt-2026-12-10-2-bbbb", "p-2", status="new", symbol="QQQ", qty="3", order_class="bracket", group="g-2",
           role="entry", legs=[ao("leg-uuid-3", "l-2s", status="held", side="sell", qty="3", typ="stop",
                                  stop="49", group="g-2", role="stop_loss")]),
        ao("6f1c0000-0000-4000-8000-000000000001", "o-9", status="new", qty="7"),
        ao("6f1c0000-0000-4000-8000-000000000002", "o-8", status="filled", qty="100", filled="100", avg="99.0"),
    ]
    return c


def test_open_orders_by_prefix_returns_ours_with_legs_and_nothing_else(tmp_path):
    c = book(BracketClient())
    br, led = bbuild(tmp_path, client=c)
    out = br.open_orders_by_prefix(DT, now=NOW)
    ids = [o["order_id"] for o in out]
    assert ids == ["l-stop", "l-tp", "p-2", "l-2s"]      # filled entry p-1 is not open; its two legs are
    first = out[0]
    assert first == {"order_id": "l-stop", "client_order_id": "leg-uuid-1", "parent_client_order_id": COID,
                     "symbol": "SPY", "side": "sell", "qty": 10.0, "filled_qty": 0.0, "status": "new",
                     "type": "stop", "role": "stop_loss", "is_leg": True, "stop_price": 99.5, "limit_price": None}
    assert out[2]["is_leg"] is False and out[2]["parent_client_order_id"] == "dt-2026-12-10-2-bbbb"
    assert c.submitted == [] and c.cancelled == []
    f = c.filters[0]
    assert f.status == "all" and f.nested is True and f.limit == 500
    assert f.after == NOW - timedelta(days=aa.LOOKBACK_DAYS)


def test_open_orders_by_prefix_attributes_a_leg_listed_on_its_own_through_its_group(tmp_path):
    c = BracketClient()
    c.all_orders = [parent(legs=None), stop_leg("new"), target_leg("new"),
                    ao("leg-x", "z-1", side="sell", group="g-other", role="stop_loss", typ="stop")]
    br, _ = bbuild(tmp_path, client=c)
    assert [o["order_id"] for o in br.open_orders_by_prefix(DT, now=NOW)] == ["l-stop", "l-tp"]


def test_lists_fail_closed_on_a_full_page_or_a_read_error(tmp_path):
    c = BracketClient()
    c.all_orders = [ao(f"6f-{i}", f"o-{i}") for i in range(500)]
    br, _ = bbuild(tmp_path, client=c)
    for fn in (br.open_orders_by_prefix, br.positions_by_prefix):
        with pytest.raises(AdapterError, match="page"):
            fn(DT, now=NOW)
    c.all_orders, c.orders_boom = [], RuntimeError("secret")
    for fn in (br.open_orders_by_prefix, br.positions_by_prefix):
        with pytest.raises(AdapterError) as e:
            fn(DT, now=NOW)
        assert "secret" not in str(e.value)


@pytest.mark.parametrize("prefix", ["", "d", "dt", None, 3, " "])
def test_lists_refuse_a_missing_or_short_prefix(tmp_path, prefix):
    br, _ = bbuild(tmp_path)
    for fn in (br.open_orders_by_prefix, br.positions_by_prefix):
        with pytest.raises(AdapterError, match="prefix"):
            fn(prefix, now=NOW)


def test_positions_by_prefix_nets_our_fills_and_ignores_the_account_position_list(tmp_path):
    c = book(BracketClient(positions=[NS(symbol="SPY", qty="110"), NS(symbol="QQQ", qty="3")]))
    c.all_orders[0] = parent(legs=[stop_leg("filled", "4", "99.0"), target_leg("new")])   # 4 of our 10 sold
    c.all_orders.append(ao("dt-2026-12-10-3-cccc", "p-3", status="filled", qty="5", filled="5", avg="102.0"))
    c.all_orders.append(ao("dt-2026-12-09-1-dddd", "p-4", status="canceled", qty="5", filled="2", avg="50.0",
                           symbol="IWM"))
    br, _ = bbuild(tmp_path, client=c)
    pos = br.positions_by_prefix(DT, now=NOW)
    assert set(pos) == {"SPY", "IWM"}                          # QQQ: p-2 never filled; 6f1c... orders are not ours
    assert pos["SPY"]["qty"] == 11 and pos["IWM"]["qty"] == 2
    assert pos["SPY"]["avg_entry_price"] == pytest.approx((10 * 100.02 + 5 * 102.0) / 15)
    assert pos["IWM"]["avg_entry_price"] == 50.0


def test_positions_by_prefix_drops_a_flat_symbol_and_fails_closed_on_a_net_short(tmp_path):
    c = BracketClient()
    c.all_orders = [parent(legs=[stop_leg("filled", "10", "99.0"), target_leg("canceled")])]
    br, _ = bbuild(tmp_path, client=c)
    assert br.positions_by_prefix(DT, now=NOW) == {}
    c.all_orders = [parent(filled="4", legs=[stop_leg("filled", "10", "99.0"), target_leg("canceled")])]
    with pytest.raises(AdapterError, match="short"):
        br.positions_by_prefix(DT, now=NOW)


def test_cancel_by_id_cancels_an_open_prefixed_order_and_notes_it(tmp_path):
    c = book(BracketClient())
    c.orders["dt-2026-12-10-2-bbbb"] = ao("dt-2026-12-10-2-bbbb", "p-2", status="canceled", qty="3", symbol="QQQ")
    br, led = bbuild(tmp_path, client=c)
    r = br.cancel_by_id("p-2", DT, now=NOW)
    assert isinstance(r, CancelResult) and r.ok and r.order_id == "p-2" and r.client_order_id == "dt-2026-12-10-2-bbbb"
    assert c.cancelled == ["p-2"]
    notes = [x["payload"] for x in led if x["kind"] == "note"]
    assert [n["msg"] for n in notes] == ["cancel_requested", "cancel_result"]
    assert notes[0]["order_id"] == "p-2" and notes[0]["client_order_id"] == "dt-2026-12-10-2-bbbb"
    assert notes[1]["result"] == "cancel accepted" and notes[1]["broker"] == "alpaca_paper"


def test_cancel_by_id_of_a_leg_is_allowed_through_its_parent(tmp_path):
    c = book(BracketClient())
    br, led = bbuild(tmp_path, client=c)
    r = br.cancel_by_id("l-tp", DT, now=NOW)
    assert r.ok and c.cancelled == ["l-tp"] and r.client_order_id == COID


@pytest.mark.parametrize("oid", ["o-9", "nope", "o-8", "", None, 5])
def test_cancel_by_id_refuses_an_order_without_the_prefix_unknown_or_not_open(tmp_path, oid):
    c = book(BracketClient())
    br, led = bbuild(tmp_path, client=c)
    r = br.cancel_by_id(oid, DT, now=NOW)
    assert isinstance(r, CancelResult) and not r.ok and r.reasons
    assert c.cancelled == []                                     # nothing was sent
    recs = list(led)
    assert bracket_kinds(led) == ["refusal"] and recs[0]["payload"]["source"] == "broker"
    assert recs[0]["payload"]["action"] == "cancel"


@pytest.mark.parametrize("status", ["filled", "canceled", "expired", "rejected"])
def test_cancel_by_id_of_an_order_found_in_a_final_status_is_already_closed_not_a_refusal(tmp_path, status):
    """35.23: the partner leg was closed by the broker before the lookup; nothing is sent, nothing failed."""
    c = book(BracketClient())
    c.all_orders[0] = parent(legs=[stop_leg(status), target_leg("new")])
    br, led = bbuild(tmp_path, client=c)
    r = br.cancel_by_id("l-stop", DT, now=NOW)
    assert r.ok and r.result == "already_closed" and r.reasons == () and r.client_order_id == COID
    assert c.cancelled == []                                     # nothing was sent
    notes = [x["payload"] for x in led if x["kind"] == "note"]
    assert notes[-1]["msg"] == "cancel_result" and notes[-1]["result"] == "already_closed"
    assert notes[-1]["status"] == status and notes[-1]["leg_order_id"] == "l-stop"
    assert "refusal" not in bracket_kinds(led)


def test_cancel_by_id_of_a_replaced_order_found_in_the_lookup_stays_a_refusal(tmp_path):
    c = book(BracketClient())
    c.all_orders[0] = parent(legs=[stop_leg("replaced"), target_leg("new")])
    br, led = bbuild(tmp_path, client=c)
    r = br.cancel_by_id("l-stop", DT, now=NOW)
    assert not r.ok and r.reasons and c.cancelled == [] and bracket_kinds(led) == ["refusal"]


def test_a_refused_cancel_whose_status_read_says_replaced_stays_a_failure(tmp_path):
    c = book(BracketClient())
    _refusing(c, "replaced")
    br, led = bbuild(tmp_path, client=c)
    r = br.cancel_by_id("l-tp", DT, now=NOW)
    assert not r.ok and r.result == "cancel failed: RuntimeError"


def test_a_refused_cancel_whose_status_read_is_of_another_order_stays_a_failure(tmp_path):
    """35.27: the read must be of the order asked about, whatever status some other order has."""
    c = book(BracketClient())
    c.cancel_boom = RuntimeError("order is not cancelable")
    c.by_id["l-tp"] = ao("leg-zzz", "zzz", status="filled", qty="10")
    br, led = bbuild(tmp_path, client=c)
    r = br.cancel_by_id("l-tp", DT, now=NOW)
    assert not r.ok and r.result == "cancel failed: RuntimeError"
    assert [x["payload"] for x in led if x["kind"] == "note"][-1]["result"] == "cancel failed: RuntimeError"


def test_cancel_by_id_refuses_a_bad_prefix_and_reads_nothing(tmp_path):
    c = book(BracketClient())
    br, led = bbuild(tmp_path, client=c)
    r = br.cancel_by_id("p-2", "", now=NOW)
    assert not r.ok and c.cancelled == [] and c.filters == []


def test_cancel_by_id_fails_closed_when_orders_cannot_be_listed(tmp_path):
    c = book(BracketClient())
    c.orders_boom = RuntimeError("x")
    br, led = bbuild(tmp_path, client=c)
    with pytest.raises(AdapterError):
        br.cancel_by_id("p-2", DT, now=NOW)
    assert c.cancelled == []


def test_cancel_by_id_records_a_failed_cancel(tmp_path):
    c = book(BracketClient())
    c.cancel_boom = ConnectionError("net")
    br, led = bbuild(tmp_path, client=c)
    r = br.cancel_by_id("p-2", DT, now=NOW)
    assert not r.ok and r.result == "cancel failed: ConnectionError"
    notes = [x["payload"] for x in led if x["kind"] == "note"]
    assert notes[-1]["result"] == "cancel failed: ConnectionError"


def _refusing(c, status):
    """A client whose cancel raises (Alpaca's 422) and whose read of the leg says `status`."""
    c.cancel_boom = RuntimeError("order is not cancelable")
    c.by_id["l-tp"] = ao("leg-tp", "l-tp", status=status, qty="10")


@pytest.mark.parametrize("status", ["canceled", "filled", "expired", "rejected"])
def test_a_refused_cancel_of_a_leg_the_broker_already_closed_is_already_closed_not_a_failure(tmp_path, status):
    """A?dt-cancel-sibling: records 26, 30 and 34 of 2026-12-11 (the parent's cancel took the leg first)."""
    c = book(BracketClient())
    _refusing(c, status)
    br, led = bbuild(tmp_path, client=c)
    r = br.cancel_by_id("l-tp", DT, now=NOW)
    assert r.ok and r.result == "already_closed" and r.reasons == () and r.client_order_id == COID
    notes = [x["payload"] for x in led if x["kind"] == "note"]
    assert notes[-1]["msg"] == "cancel_result" and notes[-1]["result"] == "already_closed"
    assert notes[-1]["status"] == status and notes[-1]["leg_order_id"] == "l-tp"
    assert "cancel failed" not in json.dumps(notes)


@pytest.mark.parametrize("status", ["new", "held", "accepted", "pending_cancel"])
def test_a_refused_cancel_of_a_leg_still_open_stays_a_failure(tmp_path, status):
    c = book(BracketClient())
    _refusing(c, status)
    br, led = bbuild(tmp_path, client=c)
    r = br.cancel_by_id("l-tp", DT, now=NOW)
    assert not r.ok and r.result == "cancel failed: RuntimeError" and r.reasons == ("cancel failed: RuntimeError",)
    assert [x["payload"] for x in led if x["kind"] == "note"][-1]["result"] == "cancel failed: RuntimeError"


def test_a_refused_cancel_whose_status_cannot_be_read_stays_a_failure(tmp_path):
    c = book(BracketClient())
    c.cancel_boom = RuntimeError("order is not cancelable")             # by_id is empty: the read raises KeyError
    br, led = bbuild(tmp_path, client=c)
    r = br.cancel_by_id("l-tp", DT, now=NOW)
    assert not r.ok and r.result == "cancel failed: RuntimeError"


def sell_book(c):
    c.all_orders = [parent(legs=[stop_leg("new"), target_leg("new")]),
                    ao("6f1c-other", "o-8", status="filled", qty="100", filled="100", avg="99.0")]
    return c


def test_sell_by_prefix_sends_a_plain_market_sell_with_the_given_id(tmp_path):
    c = sell_book(BracketClient(positions=[NS(symbol="SPY", qty="110")]))
    br, led = bbuild(tmp_path, client=c)
    r = br.sell_by_prefix("SPY", 10, 100.0, "dt-flat-2026-12-10-SPY", DT, now=NOW)
    assert isinstance(r, Pending)
    assert c.submitted == [("REQ", "SPY", "sell", 10, "dt-flat-2026-12-10-SPY")]
    recs = list(led)
    assert recs[0]["kind"] == "order" and recs[0]["payload"]["sent_as"] == "qty"
    assert recs[0]["payload"]["client_order_id"] == "dt-flat-2026-12-10-SPY"


@pytest.mark.parametrize("kw,needle", [
    (dict(qty=11), "net position"),
    (dict(symbol="QQQ"), "net position"),
    (dict(qty=0), "whole"),
    (dict(qty=2.5), "whole"),
    (dict(qty=True), "whole"),
    (dict(client_order_id="flat-1"), "prefix"),
    (dict(client_order_id=None), "prefix"),
    (dict(est_price=None), "price"),
    (dict(est_price=-1.0), "price"),
    (dict(symbol=""), "symbol"),
])
def test_sell_by_prefix_refuses_and_sends_nothing(tmp_path, kw, needle):
    c = sell_book(BracketClient(positions=[NS(symbol="SPY", qty="110")]))
    br, led = bbuild(tmp_path, client=c)
    a = dict(symbol="SPY", qty=10, est_price=100.0, client_order_id="dt-flat-1")
    a.update(kw)
    r = br.sell_by_prefix(a["symbol"], a["qty"], a["est_price"], a["client_order_id"], DT, now=NOW)
    assert isinstance(r, Rejection) and needle in " ".join(r.reasons)
    assert c.submitted == []
    assert bracket_kinds(led) == ["refusal"]


def test_sell_by_prefix_cannot_sell_what_the_account_holds_for_the_other_track(tmp_path):
    c = BracketClient(positions=[NS(symbol="SPY", qty="100")])        # all of it is the other track's
    c.all_orders = [ao("6f1c-other", "o-8", status="filled", qty="100", filled="100", avg="99.0")]
    br, led = bbuild(tmp_path, client=c)
    r = br.sell_by_prefix("SPY", 1, 100.0, "dt-flat-1", DT, now=NOW)
    assert isinstance(r, Rejection) and c.submitted == []


def test_real_alpaca_py_requests_for_the_bracket_and_the_order_list():
    before = set(sys.modules)
    try:
        pytest.importorskip("alpaca")
        from alpaca.trading.enums import OrderClass, OrderSide, TimeInForce, QueryOrderStatus
        req = aa._alpaca_bracket_request(bracket(), COID)
        assert req.order_class == OrderClass.BRACKET and req.side == OrderSide.BUY
        assert req.time_in_force == TimeInForce.DAY and req.qty == 10 and req.symbol == "SPY"
        assert req.client_order_id == COID and req.type.value == "market"
        assert req.take_profit.limit_price == 101.0 and req.stop_loss.stop_price == 99.5
        assert req.stop_loss.limit_price is None and req.notional is None
        f = aa._orders_filter(status="all", limit=500, after=NOW)
        assert f.status == QueryOrderStatus.ALL and f.nested is True and f.limit == 500 and f.after == NOW
        assert aa._nested_filter().nested is True
    finally:   # other tests assert that alpaca-py is not imported unless a client needs it
        for m in set(sys.modules) - before:     # alpaca-py only: numpy and other C extensions cannot be re-imported
            if m == "alpaca" or m.startswith("alpaca."):
                del sys.modules[m]


# ---------------------------------------------------------------------------
# Chunk 35.5 (Part 1): the broker name is a constructor argument; submit_bracket can be given the pot's state.
# ---------------------------------------------------------------------------

def _drive(tmp_path, **kw):
    """A plain market buy, a bracket, and a fill follow-up, on a fresh ledger; returns (broker, ledger, client)."""
    c = BracketClient()
    br, led = bbuild(tmp_path, client=c, **kw)
    br.submit(order(), client_order_id="plain-1")
    br.submit_bracket(bracket(), DT)
    c.orders = {"plain-1": ao("plain-1", "p1", status="filled", filled="1", avg="100.0", qty="1"),
                "dt-2026-12-10-1-aaaa": ao("dt-2026-12-10-1-aaaa", "b1", status="filled", filled="10", avg="100.0",
                                           legs=[])}
    br.refresh_pending(30)
    return br, led, c


def test_the_default_broker_name_is_the_existing_constant_and_the_records_are_unchanged(tmp_path):
    assert aa.BROKER == "alpaca_paper"
    br, led, _ = _drive(tmp_path)
    recs = [(r["kind"], r["payload"]) for r in led]
    assert recs[0] == ("order", {"order": {"symbol": "SPY", "side": "buy", "qty": 1, "est_price": 100.0,
                                           "asset_class": "us_equity", "order_type": "market", "signal_date": None},
                                 "broker": "alpaca_paper", "client_order_id": "plain-1", "sent_as": "qty"})
    assert recs and all(p.get("broker") == "alpaca_paper" for _k, p in recs)
    assert br._account_state()["orders_today"] == 2          # the plain order and the bracket


def test_a_broker_name_is_written_into_every_record_and_filters_the_adapters_own_ledger(tmp_path):
    br, led, _ = _drive(tmp_path, broker_name="alpaca_paper_dt")
    recs = list(led)
    assert recs and {r["payload"].get("broker") for r in recs} == {"alpaca_paper_dt"}
    assert {"order", "fill", "note"} <= {r["kind"] for r in recs}
    assert br._account_state()["orders_today"] == 2
    # a record of another broker in the same file is neither counted nor followed up
    led.append("order", {"order": order().to_payload(), "broker": "alpaca_paper", "client_order_id": "x-1",
                         "sent_as": "qty"})
    assert br._account_state()["orders_today"] == 2 and "x-1" not in br._open_orders()


def test_the_default_adapter_ignores_records_of_another_broker_name(tmp_path):
    br, led = bbuild(tmp_path)
    led.append("order", {"order": order().to_payload(), "broker": "alpaca_paper_dt", "client_order_id": "dt-x",
                         "sent_as": "qty"})
    assert br._account_state()["orders_today"] == 0 and br._open_orders() == {}


@pytest.mark.parametrize("bad", ["", " ", " x", "x ", None, 5, b"x"])
def test_a_bad_broker_name_is_refused(tmp_path, bad):
    with pytest.raises(AdapterError):
        build(tmp_path, broker_name=bad)


def test_submit_bracket_takes_the_governor_state_it_is_given_and_reads_no_account(tmp_path):
    class NoAccount(BracketClient):
        def get_account(self):
            raise AssertionError("the account must not be read")

        def get_all_positions(self):
            raise AssertionError("the account must not be read")
    c = NoAccount()
    br, led = bbuild(tmp_path, client=c)
    st = {"equity": 2000.0, "cash": 2000.0, "positions": {}, "cumulative_loss_usd": 0.0, "today_loss_usd": 0.0,
          "orders_today": 0}
    r = br.submit_bracket(bracket(), DT, gov_state=st)
    assert isinstance(r, Pending) and len(c.submitted) == 1
    assert st["positions"] == {} and st["orders_today"] == 0          # the caller's dict is not changed


def test_the_state_given_to_submit_bracket_is_the_one_the_governor_judges(tmp_path):
    c = BracketClient()
    br, led = bbuild(tmp_path, client=c)
    st = {"equity": 2000.0, "cash": 2000.0, "positions": {}, "cumulative_loss_usd": 0.0, "today_loss_usd": 0.0,
          "orders_today": 0, "halt_latched": True}
    r = br.submit_bracket(bracket(), DT, gov_state=st)
    assert isinstance(r, Rejection) and r.source == "governor" and c.submitted == []
    assert any("halt" in x for x in r.reasons)
    st = dict(st, halt_latched=False, equity=-1.0)                      # malformed for the governor: refused, not sent
    assert isinstance(br.submit_bracket(bracket(), DT, gov_state=st), Rejection) and c.submitted == []
    assert isinstance(br.submit_bracket(bracket(), DT, gov_state="nope"), Rejection) and c.submitted == []


def test_without_a_state_submit_bracket_still_reads_the_account(tmp_path):
    c = BracketClient()
    reads = []
    c.get_account = lambda: (reads.append(1), c.acct)[1]
    br, _ = bbuild(tmp_path, client=c)
    assert isinstance(br.submit_bracket(bracket(), DT), Pending) and reads


# --- 42.6 (A6): sell_by_prefix takes an optional exit reason and writes it on the order record ---
from ledger_fields import drop_added_fields  # noqa: E402

FLAT_WHY = {"kind": "flatten", "rule": "flat_by 15:50", "at": "2026-12-10T20:50:00+00:00", "stop_price": None,
            "parent_client_order_id": None, "source": "daytrade_flatten"}


def _sell_run(tmp_path, **kw):
    c = sell_book(BracketClient(positions=[NS(symbol="SPY", qty="110")]))
    br, led = bbuild(tmp_path, client=c)
    r = br.sell_by_prefix("SPY", 10, 100.0, "dt-flat-2026-12-10-SPY", DT, now=NOW, **kw)
    return r, c, list(led)


def test_42_6_sell_by_prefix_writes_why_on_the_order_record(tmp_path):
    r, c, recs = _sell_run(tmp_path, why=FLAT_WHY)
    assert isinstance(r, Pending)
    assert recs[0]["kind"] == "order" and recs[0]["payload"]["why"] == FLAT_WHY


def test_42_6_without_why_the_record_is_the_one_written_before(tmp_path):
    r, c, recs = _sell_run(tmp_path)
    assert "why" not in recs[0]["payload"]
    (tmp_path / "again").mkdir()
    r2, c2, recs2 = _sell_run(tmp_path / "again", why=FLAT_WHY)
    # the request sent and every record apart from the added field are equal, byte for byte
    assert c.submitted == c2.submitted
    strip = lambda rs: [{**{k: v for k, v in r.items() if k not in ("ts_utc", "hash", "prev_hash")}} for r in rs]  # noqa: E731
    assert strip(drop_added_fields(recs2)) == strip(recs)


def test_42_6_a_why_with_odd_values_is_made_safe_and_a_non_dict_is_ignored(tmp_path):
    r, c, recs = _sell_run(tmp_path, why={"kind": "flatten", "rule": object, "extra": 1})
    w = recs[0]["payload"]["why"]
    assert set(w) == {"kind", "rule", "at", "stop_price", "parent_client_order_id", "source"} and w["at"] is None
    assert isinstance(w["rule"], str) and isinstance(r, Pending)
    (tmp_path / "x").mkdir()
    r, c, recs = _sell_run(tmp_path / "x", why="flatten")
    assert "why" not in recs[0]["payload"] and isinstance(r, Pending)


def test_42_6_a_refused_sell_writes_no_why(tmp_path):
    c = sell_book(BracketClient(positions=[NS(symbol="SPY", qty="110")]))
    br, led = bbuild(tmp_path, client=c)
    r = br.sell_by_prefix("SPY", 11, 100.0, "dt-flat-1", DT, now=NOW, why=FLAT_WHY)
    assert isinstance(r, Rejection) and c.submitted == []
    assert all("why" not in x["payload"] for x in led)


# -- the reading window cuts a buy from its sell (the flatten of 2026-12-21 and 2026-12-22, issue #285) -------------

class WindowClient(BracketClient):
    """Alpaca's `after`: only orders submitted after it are listed."""

    def get_orders(self, filter=None):
        return [o for o in super().get_orders(filter) if o.submitted_at > filter.after]


def _sent(o, when):
    o.submitted_at = when
    return o


def _amd(c):
    """AMD bought 2 h before the window's start and sold 15 minutes after it, five days ago; RBLX held now."""
    start = NOW - timedelta(days=aa.LOOKBACK_DAYS)
    c.all_orders = [
        _sent(ao("dt-a-1", "a-1", status="filled", symbol="AMD", qty="4", filled="4", avg="200"), start - timedelta(hours=2)),
        _sent(ao("dt-a-f", "a-2", status="filled", symbol="AMD", side="sell", qty="4", filled="4", avg="201"),
              start + timedelta(minutes=15)),
        _sent(ao("dt-b-1", "b-1", status="filled", symbol="RBLX", qty="7", filled="7", avg="100"), NOW - timedelta(hours=3))]
    return c


def test_positions_are_read_from_further_back_when_the_window_cuts_the_buy(tmp_path):
    c = _amd(WindowClient())
    br, _ = bbuild(tmp_path, client=c)
    assert br.positions_by_prefix(DT, now=NOW) == {"RBLX": {"qty": 7.0, "avg_entry_price": 100.0}}
    assert [f.after for f in c.filters] == [NOW - timedelta(days=n) for n in (aa.LOOKBACK_DAYS, aa.WIDER_DAYS[0])]


def test_a_given_since_is_read_once_and_a_real_net_short_still_fails_closed(tmp_path):
    c = _amd(WindowClient())
    br, _ = bbuild(tmp_path, client=c)
    with pytest.raises(AdapterError, match="net short"):
        br.positions_by_prefix(DT, since=NOW - timedelta(days=aa.LOOKBACK_DAYS), now=NOW)
    assert len(c.filters) == 1
    c.all_orders = c.all_orders[1:]                                      # the buy is nowhere
    c.filters.clear()
    with pytest.raises(AdapterError, match="net short"):
        br.positions_by_prefix(DT, now=NOW)
    assert len(c.filters) == 1 + len(aa.WIDER_DAYS)


def test_a_full_page_in_the_wider_window_still_fails_closed(tmp_path):
    c = _amd(WindowClient())
    old = NOW - timedelta(days=aa.LOOKBACK_DAYS + 1)
    c.all_orders += [_sent(ao(f"x-{i}", f"x-{i}"), old) for i in range(aa.ORDERS_PAGE_MAX)]
    br, _ = bbuild(tmp_path, client=c)
    with pytest.raises(AdapterError, match="full page"):
        br.positions_by_prefix(DT, now=NOW)


def test_crypto_positions_are_read_from_further_back_too(tmp_path):
    start = NOW - timedelta(days=aa.LOOKBACK_DAYS)
    c = WindowClient()
    c.all_orders = [_sent(ao("cdt-1", "1", status="filled", symbol="BTC/USD", filled="0.1", avg="40000"), start - timedelta(hours=1)),
                    _sent(ao("cdt-2", "2", status="filled", symbol="BTC/USD", side="sell", filled="0.1", avg="40000"),
                          start + timedelta(hours=1))]
    br, _ = bbuild(tmp_path, client=c)
    assert br.crypto_positions_by_prefix("cdt-", now=NOW) == {}
    assert len(c.filters) == 2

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

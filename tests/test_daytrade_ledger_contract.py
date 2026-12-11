"""Spec 35, chunks 35.2 + 35.4 + 35.5: the adapter's ledger records and the pot's reader agree.

The two were built apart. This is the guard against their drifting again: the REAL adapter (fake Alpaca client)
writes a bracket, its fills and a flatten into a REAL ledger under the day-trading broker name, and
engine.daytrade.pot.from_ledger reads that file and gives the exact cash, profit and loss, trade count and
positions. No network, no keys.
"""
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

from engine import alpaca_adapter as aa
from engine import governor
from engine.daytrade import config as dtconfig
from engine.daytrade import pot
from engine.ledger import Ledger

ROOT = Path(__file__).resolve().parent.parent
import dataclasses as _dc
CFG = _dc.replace(dtconfig.load(), max_trades_per_day=3)  # tests assume a cap of 3 (live config has none, ADR-0051)
LIMITS = governor.load_limits(ROOT / "config" / "limits.yaml")
ENV = {"APCA_API_KEY_ID": "dummy-id-for-tests", "APCA_API_SECRET_KEY": "dummy-secret-for-tests"}
PREFIX = CFG.client_order_id_prefix
COID = "dt-2026-12-10-1-aaaa"
FLAT = "dt-2026-12-10-flat-bbbb"


def od(coid, oid, status="new", side="buy", qty="20", filled="0", avg=None, symbol="AAA", legs=None, typ="market",
       group=None):
    return NS(id=oid, client_order_id=coid, status=NS(value=status), side=NS(value=side), qty=qty,
              filled_qty=filled, filled_avg_price=avg, symbol=symbol, legs=legs, group_id=group, group_role=None,
              type=typ, stop_price=None, limit_price=None, order_class="bracket")


def legs(stop_filled=None, target_filled=None):
    """The two exit legs as the broker reports them under the filled parent."""
    stop = od("leg-s", "s1", status="filled" if stop_filled else "new", side="sell", filled="20" if stop_filled else "0",
              avg=stop_filled, typ="stop")
    tgt = od("leg-t", "t1", status="filled" if target_filled else "new", side="sell",
             filled="20" if target_filled else "0", avg=target_filled, typ="limit")
    if stop_filled:
        tgt.status = NS(value="canceled")
    if target_filled:
        stop.status = NS(value="canceled")
    return [stop, tgt]


class Client:
    def __init__(self):
        self.submitted, self.orders, self.all_orders, self.pos, self.account_reads = [], {}, [], [], 0
        self.result = NS(id="o-1", status=NS(value="accepted"), filled_qty="0", filled_avg_price=None)

    def get_account(self):
        self.account_reads += 1
        return NS(equity="2000", cash="1600", last_equity="2000")

    def get_all_positions(self):
        self.account_reads += 1
        return list(self.pos)

    def submit_order(self, order_data):
        self.submitted.append(order_data)
        return self.result

    def get_order_by_client_id(self, coid):
        return self.orders[coid]

    def get_orders(self, filter=None):
        return list(self.all_orders) if filter is not None else []     # no filter: the open orders, none here


def make(tmp_path):
    path = tmp_path / "dt.jsonl"
    c = Client()
    br = aa.AlpacaPaperBroker(Ledger(path), LIMITS, 2000, client=c, env=ENV, stop_path=tmp_path / "NOSTOP",
                              broker_name=CFG.broker, request_builder=lambda o, cid: ("REQ", o.symbol, o.side, o.qty, cid))
    br._bracket_builder = lambda b, cid: ("BRACKET", aa.bracket_request_fields(b, cid))
    br._filter_builder = lambda **k: NS(**k)
    br._nested_builder = lambda: None
    return br, c, path


def read(path):
    return pot.from_ledger(str(path), CFG, datetime.now(timezone.utc))


def send_bracket(br, path, qty=20, entry=20.00, stop=19.50, target=21.00):
    st = read(path)
    assert st.ok
    b = aa.BracketOrder("AAA", qty, entry, stop, target, COID)
    reads = br._client.account_reads
    r = br.submit_bracket(b, PREFIX, gov_state=st.governor_state())
    assert br._client.account_reads == reads                       # the pot was judged, not the account
    assert not hasattr(r, "reasons"), getattr(r, "reasons", None)
    return r


def fill_entry(br, c, path, qty=20, price=20.00, **leg_kw):
    c.orders[COID] = od(COID, "o-1", status="filled", qty=str(qty), filled=str(qty), avg=price, legs=legs(**leg_kw))
    br.refresh_pending(30)


def test_a_bracket_sent_and_filled_by_the_adapter_is_an_open_position_to_the_pot(tmp_path):
    br, c, path = make(tmp_path)
    send_bracket(br, path)
    s = read(path)
    assert s.ok and s.trades_today == 1 and s.trades_remaining == 2 and s.positions == () and s.cash == 2000
    fill_entry(br, c, path)
    s = read(path)
    assert s.ok and s.cash == pytest.approx(1600.0) and s.realized_total == 0 and s.trades_today == 1
    assert [(p.symbol, p.qty, p.avg_entry, p.stop, p.target) for p in s.positions] == [("AAA", 20, 20.0, 19.5, 21.0)]
    assert s.equity == pytest.approx(1600 + 20 * 19.5)          # no mark: valued at the stop, the conservative way
    assert {r["payload"].get("broker") for r in Ledger(path)} == {CFG.broker}


def test_the_stop_leg_fill_is_a_stop_exit(tmp_path):
    br, c, path = make(tmp_path)
    send_bracket(br, path)
    fill_entry(br, c, path)
    fill_entry(br, c, path, stop_filled=19.50)                    # the same parent again, now with its stop leg filled
    s = read(path)
    assert s.ok and s.positions == () and s.trades_today == 1
    assert s.cash == pytest.approx(1990.0) and s.realized_total == pytest.approx(-10.0) and s.equity == pytest.approx(1990.0)
    assert [(t["leg"], round(t["pnl"], 2)) for t in s.closed_trades] == [("stop", -10.0)]


def test_the_target_leg_fill_is_a_target_exit(tmp_path):
    br, c, path = make(tmp_path)
    send_bracket(br, path)
    fill_entry(br, c, path)
    fill_entry(br, c, path, target_filled=21.00)
    s = read(path)
    assert s.ok and s.positions == () and s.trades_today == 1
    assert s.cash == pytest.approx(2020.0) and s.realized_total == pytest.approx(20.0)
    assert [(t["leg"], round(t["pnl"], 2)) for t in s.closed_trades] == [("target", 20.0)]


def test_a_flatten_sell_by_prefix_is_a_flatten_exit(tmp_path):
    br, c, path = make(tmp_path)
    send_bracket(br, path)
    fill_entry(br, c, path)
    c.all_orders = [od(COID, "o-1", status="filled", filled="20", avg=20.00, legs=legs())]
    c.pos = [NS(symbol="AAA", qty="20", current_price="20.4", asset_class="us_equity")]
    c.result = NS(id="o-2", status=NS(value="filled"), filled_qty="20", filled_avg_price="20.40")
    r = br.sell_by_prefix("AAA", 20, 20.40, FLAT, PREFIX)
    assert not hasattr(r, "reasons"), getattr(r, "reasons", None)
    s = read(path)
    assert s.ok and s.positions == () and s.trades_today == 1          # the sell is not a second trade
    assert s.cash == pytest.approx(2008.0) and s.realized_total == pytest.approx(8.0)
    assert [(t["leg"], round(t["pnl"], 2), t["client_order_id"]) for t in s.closed_trades] == [("flatten", 8.0, FLAT)]


def test_a_flatten_of_part_of_a_position_leaves_the_rest(tmp_path):
    br, c, path = make(tmp_path)
    send_bracket(br, path)
    fill_entry(br, c, path)
    c.all_orders = [od(COID, "o-1", status="filled", filled="20", avg=20.00, legs=legs())]
    c.pos = [NS(symbol="AAA", qty="20", current_price="20.4", asset_class="us_equity")]
    c.result = NS(id="o-2", status=NS(value="filled"), filled_qty="5", filled_avg_price="20.40")
    br.sell_by_prefix("AAA", 5, 20.40, FLAT, PREFIX)
    s = read(path)
    assert [(p.symbol, p.qty) for p in s.positions] == [("AAA", 15)] and s.cash == pytest.approx(1600 + 102.0)


def test_a_record_of_the_daily_broker_name_in_the_same_file_is_not_the_pots(tmp_path):
    br, c, path = make(tmp_path)
    br._ledger.append("order", {"order": {"symbol": "ZZZ", "side": "buy", "qty": 1, "est_price": 10.0},
                                  "broker": aa.BROKER, "client_order_id": "daily-1", "sent_as": "qty"})
    send_bracket(br, path)
    assert read(path).trades_today == 1

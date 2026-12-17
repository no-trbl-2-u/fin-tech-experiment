"""Spec 43, chunk 43.4 (A4): the options spread pot's state from its own ledger (made-up records, no network)."""
import dataclasses
import os
from datetime import datetime, timedelta, timezone
from decimal import Decimal as D

import pytest

from engine import governor, safety
from engine.ledger import Ledger
from engine.spreadtrade import config as sc
from engine.spreadtrade import pot

CFG = sc.load()
B = CFG.broker
NOW = datetime(2026, 12, 17, 18, 0, tzinfo=timezone.utc)      # 13:00 New York, 2026-12-17
CALL = "SPY|2027-01-15|call|717|722"                            # debit, width 5
PUT = "SPY|2027-01-15|put|700|705"                              # credit, width 5
WIDE = "SPY|2027-01-15|call|710|720"                            # debit, width 10


def rec(ts, kind, **p):
    p.setdefault("broker", B)
    if kind not in ("order", "fill", "refusal", "decision"):
        p, kind = {"msg": kind, **p}, "note"
    return {"seq": 1, "ts_utc": ts, "kind": kind, "payload": p}


def order(ts, cid, unit, intent, qty, side, max_loss, ls, ss, **kw):
    und, exp, right = unit.split("|")[:3]
    return rec(ts, "order", client_order_id=cid, intent=intent, unit=unit, underlying=und, expiry=exp, right=right,
               long_symbol="L", short_symbol="S", long_strike=ls, short_strike=ss, qty=qty, net_side=side,
               limit_net=1, max_loss_usd=max_loss, order_class="mleg",
               **({"target_net": 4, "stop_net": 1, "exit_by": "2027-01-14"} if intent == "open" else {}), **kw)


def fill(ts, cid, unit, intent, qty, side, px, fees=0, **kw):
    return rec(ts, "fill", client_order_id=cid, intent=intent, unit=unit, qty=qty, net_side=side, net_price=px,
               long_price=1, short_price=1, fees_usd=fees, filled_at=ts, **kw)


def marks(ts, **units):
    return rec(ts, "marks", at=ts, units={k: {"value": v, "long_mid": 1, "short_mid": 1, "basis": "quote"}
                                          for k, v in units.items()}, shadow={})


def unit(s, key):
    return s.units_by_key()[key]


# ---- a debit call unit -----------------------------------------------------------------------------------------

def debit_open(ts="2026-12-17T14:00:00+00:00", qty=2, px="2.00", fees="1.30"):
    return [order(ts, "osp-1", CALL, "open", qty, "debit", 400, 717, 722),
            fill(ts, "osp-1", CALL, "open", qty, "debit", px, fees)]


def test_fresh_pot():
    s = pot.compute([], CFG, NOW)
    assert s.ok and s.cash == D(2000) and s.free_cash == D(2000) and s.equity == D(2000) and s.units == ()
    assert s.equity_basis == "flat" and s.open_spread_risk_usd == 0 and s.orders_today == 0
    assert not s.derisk and not s.halt_latched and not s.stop_today and isinstance(s.cash, D)


def test_debit_call_open_marks_partial_close_full_close():
    rs = debit_open()
    s = pot.compute(rs, CFG, NOW)
    # 2 contracts x 100 x 2.00 = 400 paid, 1.30 fee: cash 1598.70; entry price values the unit at 400
    assert s.cash == D("1598.70") and s.free_cash == D("1598.70") and s.equity == D("1998.70")
    assert s.equity_basis == "entry" and s.open_spread_risk_usd == D(400) and s.orders_today == 1
    u = unit(s, CALL)
    assert (u.qty, u.entry_net, u.net_side, u.width, u.last_mark, u.mark_basis) == (2, D("2.00"), "debit", 5, None,
                                                                                    "entry")
    assert (u.target_net, u.stop_net, u.exit_by, u.max_loss_usd) == (D(4), D(1), "2027-01-14", D(400))

    rs.append(marks("2026-12-17T15:00:00+00:00", **{CALL: "2.50"}))
    s = pot.compute(rs, CFG, NOW)
    assert s.equity == D("2098.70") and s.equity_basis == "marked" and unit(s, CALL).last_mark == D("2.50")
    assert s.cash == D("1598.70") and s.open_spread_risk_usd == D(400)

    rs += [order("2026-12-17T16:00:00+00:00", "osp-2", CALL, "close", 1, "debit", 0, 717, 722),
           fill("2026-12-17T16:00:00+00:00", "osp-2", CALL, "close", 1, "debit", "2.60", "0.65")]
    s = pot.compute(rs, CFG, NOW)
    # +260 received, 0.65 fee; one contract left worth 250 at the 2.50 mark; risk 1 x 100 x 2.00
    assert s.cash == D("1858.05") and s.equity == D("2108.05") and s.open_spread_risk_usd == D(200)
    assert s.free_cash == D("1858.05") and unit(s, CALL).qty == 1 and s.orders_today == 2

    rs += [order("2026-12-17T16:30:00+00:00", "osp-3", CALL, "close", 1, "debit", 0, 717, 722),
           fill("2026-12-17T16:30:00+00:00", "osp-3", CALL, "close", 1, "debit", "2.40", "0.65")]
    s = pot.compute(rs, CFG, NOW)
    assert s.units == () and s.cash == D("2097.40") and s.equity == D("2097.40") and s.equity_basis == "flat"
    assert s.open_spread_risk_usd == 0 and s.free_cash == s.cash


def test_credit_put_holds_the_width_back():
    rs = [order("2026-12-17T14:00:00+00:00", "osp-1", PUT, "open", 2, "credit", 700, 700, 705),
          fill("2026-12-17T14:00:00+00:00", "osp-1", PUT, "open", 2, "credit", "1.50")]
    s = pot.compute(rs, CFG, NOW)
    # 2 x 100 x 1.50 = 300 received: cash 2300; the unit is a 300 liability: equity 2000; the width 2 x 100 x 5 = 1000
    # is held back: free cash 1300; most possible loss 2 x 100 x (5 - 1.50) = 700
    assert s.cash == D(2300) and s.equity == D(2000) and s.free_cash == D(1300) and s.open_spread_risk_usd == D(700)
    assert unit(s, PUT).max_loss_usd == D(700)

    rs.append(marks("2026-12-17T15:00:00+00:00", **{PUT: "1.00"}))
    s = pot.compute(rs, CFG, NOW)
    assert s.equity == D(2100) and s.cash == D(2300)

    rs += [order("2026-12-17T16:00:00+00:00", "osp-2", PUT, "close", 1, "credit", 0, 700, 705),
           fill("2026-12-17T16:00:00+00:00", "osp-2", PUT, "close", 1, "credit", "1.00")]
    s = pot.compute(rs, CFG, NOW)
    # closing a credit unit pays 100: cash 2200, one liability of 100: equity 2100; held back 500; risk 350
    assert s.cash == D(2200) and s.equity == D(2100) and s.free_cash == D(1700)
    assert s.open_spread_risk_usd == D(350)

    rs += [order("2026-12-17T16:30:00+00:00", "osp-3", PUT, "close", 1, "credit", 0, 700, 705),
           fill("2026-12-17T16:30:00+00:00", "osp-3", PUT, "close", 1, "credit", "0.80", "0.65")]
    s = pot.compute(rs, CFG, NOW)
    assert s.units == () and s.cash == D("2119.35") and s.equity == D("2119.35") and s.free_cash == s.cash


def test_mark_is_clamped_to_zero_and_the_width():
    rs = debit_open() + [marks("2026-12-17T15:00:00+00:00", **{CALL: "9.00"})]
    s = pot.compute(rs, CFG, NOW)
    assert unit(s, CALL).last_mark == D(5) and s.equity == D("1598.70") + 1000
    rs.append(marks("2026-12-17T15:30:00+00:00", **{CALL: "-1"}))
    assert pot.compute(rs, CFG, NOW).equity == D("1598.70")


def test_supplied_marks_override_for_the_current_equity_only():
    rs = debit_open() + [marks("2026-12-17T15:00:00+00:00", **{CALL: "2.50"})]
    s = pot.compute(rs, CFG, NOW, marks={CALL: 3})
    assert s.equity == D("1598.70") + 600 and unit(s, CALL).last_mark == D(3)
    assert pot.compute(rs, CFG, NOW).equity == D("2098.70")


def test_stale_and_mixed_basis():
    rs = debit_open() + [rec("2026-12-17T15:00:00+00:00", "marks", at="2026-12-17T15:00:00+00:00",
                             units={CALL: {"value": "2.20", "basis": "stale"}}, shadow={})]
    s = pot.compute(rs, CFG, NOW)
    assert s.equity_basis == "stale" and s.warnings and s.equity == D("1598.70") + 440
    rs += [order("2026-12-17T15:10:00+00:00", "osp-2", PUT, "open", 1, "credit", 350, 700, 705),
           fill("2026-12-17T15:10:00+00:00", "osp-2", PUT, "open", 1, "credit", "1.50")]
    assert pot.compute(rs, CFG, NOW).equity_basis == "mixed"


def test_open_adds_contracts_at_a_weighted_entry_price():
    rs = debit_open(qty=2, px="2.00", fees="0")
    rs += [order("2026-12-17T15:00:00+00:00", "osp-2", CALL, "open", 1, "debit", 250, 717, 722),
           fill("2026-12-17T15:00:00+00:00", "osp-2", CALL, "open", 1, "debit", "2.50")]
    u = unit(pot.compute(rs, CFG, NOW), CALL)
    assert u.qty == 3
    assert u.entry_net == (D("2.00") * 2 + D("2.50")) / 3


# ---- pending orders, partial fills -----------------------------------------------------------------------------

def test_pending_opening_order_holds_room_then_order_final_releases_it():
    o = order("2026-12-17T14:00:00+00:00", "osp-1", CALL, "open", 2, "debit", 400, 717, 722)
    s = pot.compute([o], CFG, NOW)
    assert s.cash == D(2000) and s.free_cash == D(1600) and s.open_spread_risk_usd == D(400)
    assert [(p.client_order_id, p.max_loss_usd) for p in s.pending] == [("osp-1", D(400))]
    assert s.orders_today == 1
    s = pot.compute([o, rec("2026-12-17T15:00:00+00:00", "order_final", client_order_id="osp-1", status="canceled")],
                    CFG, NOW)
    assert s.free_cash == D(2000) and s.open_spread_risk_usd == 0 and s.pending == ()
    assert s.orders_today == 1                                  # a sent order still counts


def test_partial_fill_scales_the_held_room():
    o = order("2026-12-17T14:00:00+00:00", "osp-1", CALL, "open", 2, "debit", 400, 717, 722)
    f = fill("2026-12-17T14:05:00+00:00", "osp-1", CALL, "open", 1, "debit", "2.00")
    s = pot.compute([o, f], CFG, NOW)
    # one contract held (cash 1800, risk 200), one still pending (200 held back)
    assert unit(s, CALL).qty == 1 and s.cash == D(1800) and s.pending[0].max_loss_usd == D(200)
    assert s.free_cash == D(1600) and s.open_spread_risk_usd == D(400)
    f2 = fill("2026-12-17T14:06:00+00:00", "osp-1", CALL, "open", 1, "debit", "2.00")
    s = pot.compute([o, f, f2], CFG, NOW)
    assert s.pending == () and unit(s, CALL).qty == 2 and s.free_cash == D(1600)


def test_refused_order_is_not_pending_or_counted():
    o = order("2026-12-17T14:00:00+00:00", "osp-1", CALL, "open", 2, "debit", 400, 717, 722)
    s = pot.compute([o, rec("2026-12-17T14:00:01+00:00", "refusal", client_order_id="osp-1")], CFG, NOW)
    assert s.pending == () and s.orders_today == 0 and s.free_cash == D(2000)


def test_orders_today_counts_the_new_york_date():
    late = order("2026-12-17T03:00:00+00:00", "osp-1", CALL, "open", 1, "debit", 200, 717, 722)   # 22:00 on the 16th
    mid = order("2026-12-17T15:00:00+00:00", "osp-2", PUT, "open", 1, "credit", 350, 700, 705)
    assert pot.compute([late, mid], CFG, NOW).orders_today == 1


# ---- day, latches ------------------------------------------------------------------------------------------------

def test_day_start_is_the_last_record_before_the_new_york_date():
    rs = [order("2026-12-16T15:00:00+00:00", "osp-1", CALL, "open", 3, "debit", 900, 717, 722),
          fill("2026-12-16T15:00:00+00:00", "osp-1", CALL, "open", 3, "debit", "3.00"),
          marks("2026-12-16T20:00:00+00:00", **{CALL: "3.20"})]          # 15:00 on the 16th: equity 2060
    s = pot.compute(rs, CFG, NOW)
    assert s.day_start_equity == D(2060) and s.loss_today == 0
    assert pot.compute([rs[0], rs[1]], CFG, NOW).day_start_equity == D(2000)   # no marks record: the fill's equity
    # a marks note before the fill's date moves the start: today's marks do not
    rs.append(marks("2026-12-17T15:00:00+00:00", **{CALL: "2.90"}))
    s = pot.compute(rs, CFG, NOW)
    assert s.day_start_equity == D(2060) and s.equity == D(1100) + 870 and s.loss_today == D(90)
    # a record at 23:30 New York on the 16th (04:30 UTC on the 17th) still belongs to the 16th
    late = marks("2026-12-17T04:30:00+00:00", **{CALL: "3.50"})
    assert pot.compute(rs[:3] + [late], CFG, NOW).day_start_equity == D(1100) + 1050


def test_day_stop_at_ten_percent():
    base = [order("2026-12-16T15:00:00+00:00", "osp-1", CALL, "open", 3, "debit", 900, 717, 722),
            fill("2026-12-16T15:00:00+00:00", "osp-1", CALL, "open", 3, "debit", "3.00"),
            marks("2026-12-16T20:00:00+00:00", **{CALL: "3.00"})]
    s = pot.compute(base + [marks("2026-12-17T15:00:00+00:00", **{CALL: "2.60"})], CFG, NOW)
    assert s.equity == D(1880) and s.loss_today == D(120) and not s.stop_today      # limit 188
    s = pot.compute(base + [marks("2026-12-17T15:00:00+00:00", **{CALL: "2.30"})], CFG, NOW)
    assert s.equity == D(1790) and s.loss_today == D(210) and s.stop_today          # limit 179


def wide_marks(*values):
    rs = [order("2026-12-10T15:00:00+00:00", "osp-1", WIDE, "open", 2, "debit", 1000, 710, 720),
          fill("2026-12-10T15:00:00+00:00", "osp-1", WIDE, "open", 2, "debit", "5.00")]      # cash 1000, equity 2000
    for i, v in enumerate(values):
        rs.append(marks(f"2026-12-11T{14 + i:02d}:00:00+00:00", **{WIDE: v}))
    return rs


def test_derisk_on_at_15_off_within_10():
    assert not pot.compute(wide_marks("3.60"), CFG, NOW).derisk          # equity 1720: 14%
    s = pot.compute(wide_marks("3.50"), CFG, NOW)                         # 1700: exactly 15% below the 2000 peak
    assert s.derisk and not s.halt_latched
    assert pot.compute(wide_marks("3.50", "3.80"), CFG, NOW).derisk       # 1760: 12%, still on
    s = pot.compute(wide_marks("3.50", "4.00"), CFG, NOW)                 # 1800: 10%, off
    assert not s.derisk and s.peak == D(2000)
    # on again with a fall after a rise: the peak moves
    s = pot.compute(wide_marks("6.00", "4.80"), CFG, NOW)                 # peak 2200, then 1960: 10.9%
    assert s.peak == D(2200) and not s.derisk
    assert not pot.compute(wide_marks("6.00", "4.60"), CFG, NOW).derisk   # 1920: 12.7%, below 15
    assert pot.compute(wide_marks("6.00", "4.30"), CFG, NOW).derisk       # 1860: 15.5%


def test_halt_at_22_is_sticky_and_cleared_by_the_note():
    s = pot.compute(wide_marks("2.90"), CFG, NOW)
    assert not s.halt_latched and s.derisk                                # 1580: 21%
    s = pot.compute(wide_marks("2.80"), CFG, NOW)                         # 1560: exactly 22%
    assert s.halt_latched and s.halt_reason == pot.HALT_DRAWDOWN and s.derisk
    assert s.latch_notes()[0][1]["latch"] == safety.HALT and s.latch_notes()[0][0] == "note"
    rs = wide_marks("2.80", "6.00")                                       # a full recovery
    s = pot.compute(rs, CFG, NOW)
    assert s.halt_latched                                                 # sticky
    rs.append(rec("2026-12-11T20:00:00+00:00", "safety_latch_set", latch="halt"))
    s = pot.compute(rs, CFG, NOW)
    assert s.halt_note_standing and s.latch_notes() == []
    rs.append(rec("2026-12-11T21:00:00+00:00", "safety_latch_cleared", latch="halt", reason="owner"))
    s = pot.compute(rs, CFG, NOW)
    assert not s.halt_latched and not s.derisk and s.halt_reason is None
    assert s.peak == s.equity == D(1000) + 1200                           # the peak restarts at today's equity
    # a fall within the old peak no longer halts
    rs.append(marks("2026-12-11T22:00:00+00:00", **{WIDE: "4.00"}))       # 1800: 18% below 2200
    s = pot.compute(rs, CFG, NOW)
    assert not s.halt_latched and s.derisk


def test_assignment_seen_halts_until_cleared():
    rs = debit_open() + [rec("2026-12-17T15:00:00+00:00", "assignment_seen", activity={"type": "OPASN"})]
    s = pot.compute(rs, CFG, NOW)
    assert s.halt_latched and s.halt_reason == pot.HALT_ASSIGNMENT and s.latch_notes()
    assert not pot.compute(rs[:2], CFG, NOW).halt_latched                 # only from that record on
    rs.append(rec("2026-12-17T16:00:00+00:00", "safety_latch_cleared", latch="halt", reason="owner"))
    assert not pot.compute(rs, CFG, NOW).halt_latched


def test_limit_numbers_come_from_the_limits_dict_when_given():
    s = pot.compute(wide_marks("3.50"), CFG, NOW, limits={"derisk_drawdown_pct": 20})
    assert not s.derisk


# ---- replay, other brokers -----------------------------------------------------------------------------------------

def test_the_same_ledger_twice_gives_equal_states():
    rs = wide_marks("3.50", "4.00") + debit_open()
    a, b = pot.compute(rs, CFG, NOW), pot.compute(list(rs), CFG, NOW)
    assert a == b and a.governor_state() == b.governor_state()


def test_records_of_another_broker_are_ignored():
    rs = debit_open()
    other = [dict(r, payload={**r["payload"], "broker": "alpaca_paper_zz"}) for r in rs]
    assert pot.compute(other, CFG, NOW) == pot.compute([], CFG, NOW)
    assert pot.compute(rs + other, CFG, NOW) == pot.compute(rs, CFG, NOW)
    # a fill of another broker with no order of ours is no failure, either
    assert pot.compute(other[1:], CFG, NOW).ok


# ---- fail closed ------------------------------------------------------------------------------------------------

def test_fail_closed_cases():
    open_ = debit_open()
    cases = {
        "close for more than held": open_ + [order("2026-12-17T15:00:00+00:00", "osp-2", CALL, "close", 3, "debit", 0,
                                                    717, 722),
                                             fill("2026-12-17T15:00:00+00:00", "osp-2", CALL, "close", 3, "debit", 2)],
        "close with no unit": [order("2026-12-17T15:00:00+00:00", "osp-2", CALL, "close", 1, "debit", 0, 717, 722),
                               fill("2026-12-17T15:00:00+00:00", "osp-2", CALL, "close", 1, "debit", 2)],
        "fill with no order": [fill("2026-12-17T15:00:00+00:00", "osp-9", CALL, "open", 1, "debit", 2)],
        "negative price": [open_[0], fill("2026-12-17T15:00:00+00:00", "osp-1", CALL, "open", 1, "debit", "-0.5")],
        "net_side differs from the unit": open_ + [
            order("2026-12-17T15:00:00+00:00", "osp-2", CALL, "open", 1, "credit", 100, 717, 722),
            fill("2026-12-17T15:00:00+00:00", "osp-2", CALL, "open", 1, "credit", 2)],
        "net_side differs from the order": [open_[0], fill("2026-12-17T15:00:00+00:00", "osp-1", CALL, "open", 1,
                                                          "credit", 2)],
        "unit differs from the order": [open_[0], fill("2026-12-17T15:00:00+00:00", "osp-1", PUT, "open", 1,
                                                      "debit", 2)],
        "fills past the order": open_ + [fill("2026-12-17T15:00:00+00:00", "osp-1", CALL, "open", 1, "debit", 2)],
        "bad time": [dict(open_[0], ts_utc="yesterday")],
    }
    for name, rs in cases.items():
        with pytest.raises(pot.PotError):
            pot.compute(rs, CFG, NOW)
            pytest.fail(name)


def append(led, kind, ts, **p):
    p.setdefault("broker", B)
    if kind not in ("order", "fill", "refusal", "decision"):
        p, kind = {"msg": kind, **p}, "note"
    led.append(kind, p)


def test_from_ledger_reads_a_good_ledger_and_a_missing_one(tmp_path):
    path = tmp_path / "ledger.jsonl"
    assert pot.from_ledger(path, CFG, NOW).ok                      # not there yet: a fresh pot
    led = Ledger(path)
    for r in debit_open():
        led.append(r["kind"], r["payload"])
    now = datetime.now(timezone.utc) + timedelta(days=1)
    s = pot.from_ledger(path, CFG, now)
    assert s.ok and unit(s, CALL).qty == 2 and s.cash == D("1598.70")
    assert s == pot.from_ledger(path, CFG, now)


def test_from_ledger_fails_closed(tmp_path):
    path = tmp_path / "ledger.jsonl"
    led = Ledger(path)
    for r in debit_open():
        led.append(r["kind"], r["payload"])
    text = open(path).read()
    with open(path, "w") as f:
        f.write(text.replace("2.00", "9.00", 1))                   # a broken hash chain
    now = datetime.now(timezone.utc) + timedelta(days=1)
    s = pot.from_ledger(path, CFG, now)
    assert not s.ok and s.halt_latched and s.reason and s.equity == 0 and s.units == ()
    assert "verification" in s.reason or "seq" in s.reason
    gs = s.governor_state()
    assert gs["halt_latched"] is True and gs["free_cash"] == 0

    path2 = tmp_path / "ledger2.jsonl"
    led = Ledger(path2)
    led.append("fill", {"broker": B, "client_order_id": "osp-1", "intent": "close", "unit": CALL, "qty": 1,
                        "net_side": "debit", "net_price": 2})        # a fill with no unit
    s = pot.from_ledger(path2, CFG, now)
    assert not s.ok and s.halt_latched and "PotError" in s.reason


# ---- the governor -----------------------------------------------------------------------------------------------

def spread_limits():
    lim = governor.load_limits(os.path.join(os.path.dirname(__file__), "..", "config", "limits.yaml"))
    return {**lim, "spread_max_loss_pct": CFG.spread_max_loss_pct, "spread_open_risk_pct": CFG.spread_open_risk_pct}


def spread_order(net_price, qty=1, intent="open"):
    return dict(kind="spread", intent=intent, underlying="SPY", expiry="2027-01-15", right="call",
                long_symbol="SPY270115C00717000", short_symbol="SPY270115C00722000", long_strike=717,
                short_strike=722, qty=qty, net_side="debit", net_price=net_price, order_type="limit")


def test_governor_state_is_accepted_by_check_spread():
    lim = spread_limits()
    s = pot.compute([], CFG, NOW)
    st = s.governor_state()
    assert set(st) >= {"equity", "cash", "positions", "cumulative_loss_usd", "today_loss_usd", "orders_today",
                       "derisk", "halt_latched", "peak_equity", "free_cash", "open_spread_risk_usd", "spreads"}
    assert st["positions"] == {} and st["spreads"] == {} and st["equity"] == 2000.0
    ok = governor.check_spread(spread_order(0.80), st, lim)           # loss 80 inside the 5% room of 100
    assert ok.allowed, ok.reasons
    no = governor.check_spread(spread_order(1.20), st, lim)           # loss 120 outside it
    assert not no.allowed and any("spread_max_loss_pct" in r for r in no.reasons)


def test_governor_state_with_held_units_and_a_close():
    lim = spread_limits()
    s = pot.compute(debit_open(qty=1, px="0.90", fees="0"), CFG, NOW)      # held: 1 contract, risk 90
    st = s.governor_state()
    assert st["spreads"] == {CALL: 1} and st["open_spread_risk_usd"] == 90.0 and st["cash"] == 1910.0
    assert governor.check_spread(spread_order(0.90, intent="close"), st, lim).allowed
    assert not governor.check_spread(spread_order(0.90, qty=2, intent="close"), st, lim).allowed
    # a credit unit's held-back width shows in free cash, so a second open outside it is refused
    rs = [order("2026-12-17T14:00:00+00:00", "osp-5", PUT, "open", 1, "credit", 350, 700, 705),
          fill("2026-12-17T14:00:00+00:00", "osp-5", PUT, "open", 1, "credit", "1.50")]
    st = pot.compute(rs, CFG, NOW).governor_state()
    assert st["free_cash"] == 2150.0 - 500.0 and st["open_spread_risk_usd"] == 350.0


def test_halted_pot_state_is_refused_for_an_open_and_a_close_passes():
    lim = spread_limits()
    rs = wide_marks("2.80")
    st = pot.compute(rs, CFG, NOW).governor_state()
    assert st["halt_latched"] is True
    assert not governor.check_spread(spread_order(0.50), st, lim).allowed

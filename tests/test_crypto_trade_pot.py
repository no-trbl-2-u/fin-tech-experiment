"""Spec 37, chunk 37.3 (A3): the crypto pot's state from its own ledger (made-up records, no network)."""
import dataclasses
from datetime import datetime, timezone
from decimal import Decimal as D
from pathlib import Path

from engine import safety
from engine.cryptotrade import config as cc
from engine.cryptotrade import pot
from engine.daytrade import config as dt
from engine.daytrade import pot as stock_pot

CFG = cc.load()
B = CFG.broker
KEEP = 1 - D("25") / 10000


def utc(s):
    return datetime.fromisoformat(s).replace(tzinfo=timezone.utc)


def rec(ts, kind, **p):
    p.setdefault("broker", B)
    if kind in ("stop_placed", "stop_cancelled", "target_sell", "flatten_run", "dry_run"):   # written as notes
        p, kind = {"msg": kind, **p}, "note"
    return {"seq": 1, "ts_utc": ts, "kind": kind, "payload": p}


def buy(ts, q, px, sym="BTC/USD", **kw):
    return rec(ts, "fill", client_order_id="cdt-1", symbol=sym, side="buy", qty=q, price=px, **kw)


def sell(ts, q, px, sym="BTC/USD", **kw):
    return rec(ts, "fill", client_order_id="cdt-2", symbol=sym, side="sell", qty=q, price=px, **kw)


NOW = utc("2026-12-11T15:00:00")


def test_fresh_pot():
    s = pot.compute([], CFG, NOW)
    assert s.ok and s.cash == D(2000) and s.equity == D(2000) and s.positions == () and s.equity_basis == "flat"
    assert s.risk_usd == D(10) and s.max_position_usd == D(1000) and not s.entries_blocked


def test_buy_fee_in_the_coin_and_fractional_qty():
    s = pot.compute([buy("2026-12-11T13:05:00+00:00", "0.0123", "50000")], CFG, NOW)
    p = s.positions[0]
    assert s.cash == D(2000) - D("0.0123") * 50000
    assert p.qty == D("0.0123") * KEEP and isinstance(p.qty, D)
    assert p.avg_entry == D("0.0123") * 50000 / p.qty
    # no mark, no stop: valued at the average entry (warning); equity is cash + cost
    assert s.equity == D(2000) and s.warnings


def test_sell_of_more_than_held_fails_closed():
    import pytest
    with pytest.raises(pot.CryptoPotError):
        pot.compute([buy("2026-12-11T13:05:00+00:00", "0.01", "50000"),
                     sell("2026-12-11T14:00:00+00:00", "0.01", "51000")], CFG, NOW)


def test_round_trip_sell_all_held():
    held = D("0.01") * KEEP
    s = pot.compute([buy("2026-12-11T13:05:00+00:00", "0.01", "50000"),
                     sell("2026-12-11T14:00:00+00:00", str(held), "51000")], CFG, NOW)
    proceeds = held * 51000 * KEEP
    assert s.positions == () and s.cash == D(2000) - 500 + proceeds
    assert s.realized_today == proceeds - D(500) == s.realized_total
    assert s.equity == s.cash


def test_explicit_fee_preferred():
    s = pot.compute([buy("2026-12-11T13:05:00+00:00", "0.01", "50000", fee_usd="1.25")], CFG, NOW)
    assert s.positions[0].qty == D("0.01") - D("1.25") / 50000
    held = s.positions[0].qty
    s = pot.compute([buy("2026-12-11T13:05:00+00:00", "0.01", "50000", fee_usd="1.25"),
                     sell("2026-12-11T14:00:00+00:00", str(held), "50000", fee_usd="2")], CFG, NOW)
    assert s.cash == D(2000) - 500 + held * 50000 - 2


def test_utc_day_boundary():
    recs = [buy("2026-12-10T23:00:00+00:00", "0.02", "50000"),
            sell("2026-12-10T23:59:00+00:00", str(D("0.02") * KEEP / 2), "40000"),
            sell("2026-12-11T00:01:00+00:00", str(D("0.02") * KEEP / 2), "40000")]
    s = pot.compute(recs, CFG, utc("2026-12-11T01:00:00"))
    both = [c["date"] for c in s.closed_trades]
    assert both == ["2026-12-10", "2026-12-11"]
    assert s.realized_today == s.closed_trades[1]["pnl"] < 0
    assert s.realized_total == sum(c["pnl"] for c in s.closed_trades)
    # a New York date would call 23:59Z and 00:01Z the same day; the UTC day splits them
    s2 = pot.compute(recs, CFG, utc("2026-12-10T23:59:30"))
    assert s2.realized_today == s2.closed_trades[0]["pnl"] and len(s2.closed_trades) == 1


def test_daily_loss_stop_resets_at_midnight_utc():
    recs = [buy("2026-12-10T22:00:00+00:00", "0.04", "50000"), sell("2026-12-10T23:30:00+00:00", "0.0399", "47000")]
    before = pot.compute(recs, CFG, utc("2026-12-10T23:45:00"))
    assert before.daily_loss_stop and "daily_loss_stop" in before.block_reasons and before.entries_blocked
    after = pot.compute(recs, CFG, utc("2026-12-11T00:05:00"))
    assert not after.daily_loss_stop and after.loss_today_usd == 0 and after.realized_today == 0


def test_filled_at_sets_the_day():
    r = buy("2026-12-11T00:02:00+00:00", "0.01", "50000", filled_at="2026-12-10T23:59:58+00:00")
    h = D("0.01") * KEEP
    s = pot.compute([buy("2026-12-10T20:00:00+00:00", "0.01", "50000"), r,
                     sell("2026-12-11T00:03:00+00:00", str(h), "50000", filled_at="2026-12-10T23:59:59+00:00")],
                    CFG, utc("2026-12-11T00:10:00"))
    assert s.closed_trades[0]["date"] == "2026-12-10" and s.realized_today == 0


def test_halt_and_derisk_latches():
    # buy 0.04 at 50000 = 2000 spent; a sell of everything at 30000 is a ~40% fall: halt
    h = D("0.04") * KEEP
    recs = [buy("2026-12-11T13:00:00+00:00", "0.04", "50000"), sell("2026-12-11T13:30:00+00:00", str(h), "30000")]
    s = pot.compute(recs, CFG, NOW)
    assert s.halt_latched and s.derisk and "halt" in s.block_reasons and s.latch_notes()
    assert s.latches["halt"]
    # a clear note ends the halt and restarts the peak
    clear = rec("2026-12-11T14:00:00+00:00", "note", msg=safety.LATCH_CLEARED_NOTE, latch=safety.HALT)
    s2 = pot.compute(recs + [clear], CFG, NOW)
    assert not s2.halt_latched and s2.peak_equity == s2.equity
    # a set note alone latches
    s3 = pot.compute([rec("2026-12-11T13:00:00+00:00", "note", msg=safety.LATCH_SET_NOTE, latch=safety.HALT)], CFG, NOW)
    assert s3.halt_latched and s3.halt_note_standing and not s3.latch_notes()


def test_derisk_scales_caps():
    # equity falls ~16% (past the de-risk threshold, under the halt)
    h = D("0.02") * KEEP
    recs = [buy("2026-12-11T13:00:00+00:00", "0.02", "50000"), sell("2026-12-11T13:30:00+00:00", str(h), "34000")]
    s = pot.compute(recs, CFG, NOW)
    assert s.derisk and not s.halt_latched
    f = D(str(CFG.derisk_exposure_factor))
    assert s.risk_usd == D(str(CFG.risk_usd(float(s.equity)))) * f
    assert s.max_position_usd == D(str(CFG.max_position_usd(float(s.equity)))) * f


def test_stock_pot_records_ignored_and_stock_ignores_ours():
    stock = [rec("2026-12-11T14:00:00+00:00", "fill", broker="alpaca_paper_dt", client_order_id="dt-1",
                 symbol="AAPL", side="buy", qty=10, price=200),
             rec("2026-12-11T14:00:00+00:00", "order", broker="alpaca_paper_dt", client_order_id="dt-1",
                 symbol="AAPL", side="buy", qty=10)]
    s = pot.compute(stock, CFG, NOW)
    assert s.cash == D(2000) and s.positions == () and s.trades_today == 0
    ours = [buy("2026-12-11T14:00:00+00:00", "0.01", "50000")]
    sp = stock_pot.compute(ours, dataclasses.replace(dt.load(), max_trades_per_day=3), NOW)
    assert sp.positions == () and sp.cash == dt.load().pot_usd


def test_caps_follow_equity():
    h = D("0.01") * KEEP
    win = [buy("2026-12-11T13:00:00+00:00", "0.01", "50000"), sell("2026-12-11T13:30:00+00:00", str(h), "60000")]
    s = pot.compute(win, CFG, NOW)
    assert s.equity > 2000
    assert s.risk_usd == D(str(CFG.risk_usd(float(s.equity)))) and s.risk_usd > 10
    assert s.max_position_usd == D(str(CFG.max_position_usd(float(s.equity)))) > 1000


def test_marks_and_conservative_stop():
    recs = [buy("2026-12-11T13:00:00+00:00", "0.01", "50000"),
            rec("2026-12-11T13:01:00+00:00", "stop_placed", symbol="BTC/USD", stop_price="49000", order_id="s1")]
    held = D("0.01") * KEEP
    s = pot.compute(recs, CFG, NOW)
    assert s.positions[0].stop == D(49000) and s.equity_basis == "conservative" and not s.warnings
    assert s.equity == s.cash + held * 49000
    m = pot.compute(recs, CFG, NOW, marks={"BTC/USD": 52000})
    assert m.equity == m.cash + held * 52000 and m.equity_basis == "marked"
    c = pot.compute(recs + [rec("2026-12-11T13:02:00+00:00", "stop_cancelled", symbol="BTC/USD", order_id="s1")],
                    CFG, NOW)
    assert c.positions[0].stop is None and c.warnings


def test_trades_today_and_refusal_and_future_records():
    recs = [rec("2026-12-11T13:00:00+00:00", "order", client_order_id="cdt-1", symbol="BTC/USD", side="buy", qty="0.01"),
            rec("2026-12-11T13:10:00+00:00", "order", client_order_id="cdt-2", symbol="ETH/USD", side="buy", qty="0.1"),
            rec("2026-12-11T13:11:00+00:00", "refusal", client_order_id="cdt-2"),
            rec("2026-12-10T13:00:00+00:00", "order", client_order_id="cdt-0", symbol="BTC/USD", side="buy", qty="1"),
            rec("2026-12-11T16:00:00+00:00", "order", client_order_id="cdt-9", symbol="BTC/USD", side="buy", qty="1")]
    s = pot.compute(recs, CFG, NOW)
    assert s.trades_today == 1 and s.orders_today == 1 and not s.entries_blocked


def test_from_ledger_fails_closed(tmp_path):
    p = Path(tmp_path) / "missing.jsonl"
    assert pot.from_ledger(str(p), CFG, NOW).ok
    bad = Path(tmp_path) / "bad.jsonl"
    bad.write_text("not json\n")
    s = pot.from_ledger(str(bad), CFG, NOW)
    assert not s.ok and s.halt_latched and s.entries_blocked and s.block_reasons == [pot.BLOCK_UNREADABLE]


def test_pot_events_are_ledger_notes_the_real_ledger_accepts():
    from engine import ledger as ledger_mod
    assert set(pot.CDT_NOTES).isdisjoint(ledger_mod.KINDS)
    r = rec("2026-12-11T13:01:00+00:00", "stop_placed", symbol="BTC/USD", stop_price="49000")
    assert r["kind"] == "note" and r["kind"] in ledger_mod.KINDS and pot.record_kind(r) == "stop_placed"
    assert pot.record_kind({"kind": "note", "payload": {"msg": "safety_latch_set"}}) == "note"


def test_an_adapter_order_record_nests_the_order_and_still_counts():
    nested = {"seq": 1, "ts_utc": "2026-12-11T13:00:00+00:00", "kind": "order",
              "payload": {"broker": B, "client_order_id": "cdt-a", "order": {"symbol": "BTC/USD", "side": "buy",
                                                                            "qty": 0.01}}}
    c = pot.compute([nested], cc.load(), datetime(2026, 12, 11, 14, tzinfo=timezone.utc))
    assert c.ok and c.trades_today == 1
    assert pot.order_fields(nested["payload"])["side"] == "buy"

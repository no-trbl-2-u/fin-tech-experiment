"""Chunk 37.23 (A?limit-probe): a probe is never an entry. The pot, the day report, the weekly session count and the
alerts do not count it as an order, a trade or a position, and each that lists it says "probe". A probe that fills is a
real fill and a real position. Made-up records, no network."""
import sys
from datetime import date, datetime, timezone
from decimal import Decimal as D
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from engine.cryptotrade import config as cc  # noqa: E402
from engine.cryptotrade import pot, report  # noqa: E402
from weekly import coin_track  # noqa: E402
import alerts  # noqa: E402

CFG = cc.load()
B = CFG.broker
DAY = date(2026, 12, 14)
NOW = datetime(2026, 12, 14, 23, 0, tzinfo=timezone.utc)
PROBE = "cdt-probe-2026-12-14-ab12cd34"


def rec(ts, kind, **p):
    p.setdefault("broker", B)
    if kind in ("stop_placed", "stop_cancelled", "target_sell", "flatten_run", "dry_run"):
        p, kind = {"msg": kind, **p}, "note"
    return {"seq": 1, "ts_utc": ts, "kind": kind, "payload": p}


def probe_order(ts, coid=PROBE):
    return rec(ts, "order", client_order_id=coid, probe=True, sent_as="qty", type="limit", limit_price="23500.5",
               order={"symbol": "BTC/USD", "side": "buy", "qty": 0.0005, "est_price": 23500.5,
                      "asset_class": "crypto", "order_type": "limit"})


def entry(ts, coid="cdt-2026-12-14-1-aa"):
    return rec(ts, "order", client_order_id=coid, order={"symbol": "BTC/USD", "side": "buy", "qty": 0.01,
                                                         "est_price": 47000, "asset_class": "crypto"})


def test_a_probe_order_is_not_an_order_a_trade_or_cash_for_the_pot():
    s = pot.compute([probe_order("2026-12-14T13:30:00+00:00")], CFG, NOW)
    assert s.orders_today == 0 and s.trades_today == 0 and s.cash == D(2000) and s.positions == ()
    s = pot.compute([entry("2026-12-14T13:30:00+00:00")], CFG, NOW)
    assert s.orders_today == 1 and s.trades_today == 1                   # the same record without the label counts


def test_a_probe_does_not_use_up_the_trades_cap():
    recs = [probe_order(f"2026-12-14T1{n}:00:00+00:00", f"cdt-probe-{n}") for n in range(5)]
    s = pot.compute(recs, CFG, NOW)
    assert s.trades_today == 0 and "max_trades_per_day" not in s.block_reasons and not s.entries_blocked


def test_a_probe_that_filled_is_a_real_position_and_not_hidden():
    recs = [probe_order("2026-12-14T13:30:00+00:00"),
            rec("2026-12-14T13:30:05+00:00", "fill", client_order_id=PROBE, symbol="BTC/USD", side="buy",
                qty="0.0005", price="23500.5", probe=True)]
    s = pot.compute(recs, CFG, NOW)
    assert [p.symbol for p in s.positions] == ["BTC/USD"] and s.cash < D(2000)
    assert s.trades_today == 0                      # still not an entry or a trade: it is a position to be dealt with


# ---- the day report ---------------------------------------------------------------------------------------------------

def test_the_day_report_counts_no_trade_for_a_probe_and_calls_a_refused_probe_a_probe():
    recs = [probe_order("2026-12-14T13:30:00+00:00"),
            rec("2026-12-14T13:30:01+00:00", "refusal", client_order_id=PROBE, probe=True,
                reasons=["stop flag is set (or unreadable): no new orders"], source="stop")]
    rep = report.build_report(recs, CFG, DAY, {}, {}, {}, None)
    assert rep["trades"] == [] and rep["fills"] == 0
    assert rep["probes"] == 1
    assert list(rep["refusals"]) == ["probe: stop flag is set (or unreadable): no new orders"]
    assert "probe" in report.render_markdown(rep)


def test_the_reconcile_neither_expects_nor_flags_a_probe_order_at_the_account():
    recs = [probe_order("2026-12-14T13:30:00+00:00")]
    gone = report.build_report(recs, CFG, DAY, {}, {}, {}, [])                        # the send raised: not at Alpaca
    assert gone["reconciled"] is True
    seen = [{"client_order_id": PROBE, "status": "canceled", "qty": "0.0005", "filled_qty": "0",
             "side": "buy", "symbol": "BTC/USD"}]
    assert report.build_report(recs, CFG, DAY, {}, {}, {}, seen)["reconciled"] is True


def test_a_probe_that_filled_stays_in_the_reconcile_and_the_trades():
    recs = [probe_order("2026-12-14T13:30:00+00:00"),
            rec("2026-12-14T13:30:05+00:00", "fill", client_order_id=PROBE, symbol="BTC/USD", side="buy",
                qty="0.0005", price="23500.5", probe=True)]
    rep = report.build_report(recs, CFG, DAY, {"BTC/USD": 47000}, {}, {}, [])
    assert rep["fills"] == 1 and len(rep["trades"]) == 1
    assert [d["code"] for d in rep["reconcile"]["differences"]] == ["missing_in_account"]
    assert rep["trades"][0].get("probe") is True


# ---- the weekly review's counts ---------------------------------------------------------------------------------------

def test_a_day_with_only_a_probe_is_not_a_session_run_and_no_entry():
    recs = [probe_order("2026-12-14T13:30:00+00:00")]
    fr = datetime(2026, 12, 12, tzinfo=timezone.utc)
    to = datetime(2026, 12, 19, tzinfo=timezone.utc)
    f = coin_track.figures(recs, CFG, fr, to, ["2026-12-14"])
    assert f["trades"]["entries"] == 0 and f["sessions"]["run"] == 0


# ---- the alerts -------------------------------------------------------------------------------------------------------

def _a(seq, kind, payload):
    return {"seq": seq, "kind": kind, "payload": payload}


def test_alerts_call_a_probe_a_probe_in_each_list_it_is_in():
    recs = [_a(1, "order", {"client_order_id": PROBE, "probe": True, "order": {"symbol": "BTC/USD", "side": "buy"}}),
            _a(2, "note", {"msg": "submit outcome unknown", "error": "APIError", "client_order_id": PROBE,
                           "http_status": 403, "broker_code": 40310000}),
            _a(3, "note", {"msg": "order_final", "status": "not_received", "client_order_id": PROBE}),
            _a(4, "order", {"client_order_id": "cdt-probe-2", "probe": True,
                            "order": {"symbol": "BTC/USD", "side": "buy"}}),
            _a(5, "note", {"msg": "order_final", "status": "canceled", "client_order_id": "cdt-probe-2",
                           "filled_qty": 0.0})]
    s = alerts.summarize_ledger(recs)
    assert s["unknown_sends"][0]["probe"] is True and s["not_received"][0]["probe"] is True
    assert s["order_ended"][0]["probe"] is True
    title, body, key = alerts.build(s)
    assert body.count("probe") >= 3
    assert "order probe " in body or "probe order" in body


def test_alerts_do_not_label_an_ordinary_order_a_probe():
    recs = [_a(1, "order", {"client_order_id": "cdt-1", "order": {"symbol": "BTC/USD", "side": "buy"}}),
            _a(2, "note", {"msg": "order_final", "status": "canceled", "client_order_id": "cdt-1"})]
    s = alerts.summarize_ledger(recs)
    assert s["order_ended"][0]["probe"] is False
    assert "probe" not in alerts.build(s)[1]

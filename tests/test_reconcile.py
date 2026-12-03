from datetime import date

from engine.broker import Order, SimBroker
from engine.data import Bar
from engine.ledger import Ledger
from engine.reconcile import reconcile, reconcile_broker, record_starting_cash
from helpers import relaxed_limits

COSTS = {"half_spread_bps": 5, "slippage_bps": 5, "commission_usd": 1.0, "short_term_tax_rate": 0.3}


def bar(d, o):
    from datetime import datetime, timezone
    return Bar("SPY", d, o, o, o, o, 1000, datetime(d.year, d.month, d.day, 21, tzinfo=timezone.utc))


def sim_trades(tmp_path):
    led = Ledger(tmp_path / "l.jsonl")
    sb = SimBroker(10_000, relaxed_limits(), COSTS, led)
    sb.begin_session(bar(date(2024, 1, 3), 100.0))
    sb.submit(Order("SPY", "buy", 10, signal_date=date(2024, 1, 2)))
    sb.begin_session(bar(date(2024, 1, 4), 110.0))
    sb.submit(Order("SPY", "sell", 4, signal_date=date(2024, 1, 3)))
    return sb, led


def test_sim_broker_reconciles_with_its_own_fills(tmp_path):
    sb, led = sim_trades(tmp_path)
    rep = reconcile_broker(led, sb, tolerance=0.001)
    assert rep.ok and rep.differences == []
    assert rep.ledger_positions == {"SPY": 6.0}


def test_sim_mismatch_is_reported(tmp_path):
    sb, led = sim_trades(tmp_path)
    rep = reconcile(led, {"SPY": 7.0}, sb.cash() + 5, 0.01, starting_cash=sb.starting_cash)
    assert not rep.ok
    by = {d["item"]: d for d in rep.differences}
    assert by["position:SPY"]["diff"] == 1.0 and abs(by["cash"]["diff"] - 5) < 1e-9


def test_missing_starting_cash_is_not_ok(tmp_path):
    led = Ledger(tmp_path / "l.jsonl")
    rep = reconcile(led, {}, 100.0, 0.01)
    assert not rep.ok and rep.differences[0]["item"] == "starting_cash"


def test_starting_cash_record_and_unexpected_broker_position(tmp_path):
    led = Ledger(tmp_path / "l.jsonl")
    record_starting_cash(led, 500.0)
    assert reconcile(led, {}, 500.0, 0.01).ok
    rep = reconcile(led, {"QQQ": 2.0}, 500.0, 0.01)
    assert not rep.ok and rep.differences[0]["item"] == "position:QQQ"


def test_report_is_written_as_reconcile_record(tmp_path):
    sb, led = sim_trades(tmp_path)
    reconcile_broker(led, sb, 0.01)
    reconcile_broker(led, sb, 0.01, record=False)
    recs = [r for r in led if r["kind"] == "reconcile"]
    assert len(recs) == 1 and recs[0]["payload"]["ok"] is True and led.verify() == (True, None)

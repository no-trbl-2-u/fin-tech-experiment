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


# -- a $2,000 slice in a $100,000 paper account (24.21, S5-E, A40; proof s5-sonnet/t4_reconcile.py) ----

def slice_ledger(tmp_path, with_account=True):
    led = Ledger(tmp_path / "l.jsonl")
    record_starting_cash(led, 2000, broker="alpaca_paper", account_usd=100_000 if with_account else None)
    led.append("fill", {"symbol": "SPY", "side": "buy", "qty": 2.0, "price": 700.0, "broker": "alpaca_paper"})
    return led


def test_a_clean_slice_ledger_reconciles_with_a_100k_account_holding_the_same_positions(tmp_path):
    led = slice_ledger(tmp_path)
    rep = reconcile(led, {"SPY": 2.0}, 100_000 - 1_400, 0.5, broker="alpaca_paper")
    assert rep.ok and rep.differences == []
    assert rep.ledger_cash == 600.0                                   # the slice's own cash, as before


def test_the_account_baseline_can_be_given_as_an_argument(tmp_path):
    led = slice_ledger(tmp_path, with_account=False)
    rep = reconcile(led, {"SPY": 2.0}, 98_600.0, 0.5, broker="alpaca_paper", account_starting_cash=100_000)
    assert rep.ok
    assert not reconcile(led, {"SPY": 2.0}, 98_600.0, 0.5, broker="alpaca_paper", record=False).ok   # no baseline: the old whole-account compare


def test_real_cash_drift_in_a_slice_is_still_reported(tmp_path):
    led = slice_ledger(tmp_path)
    rep = reconcile(led, {"SPY": 2.0}, 100_000 - 1_400 + 7.0, 0.5, broker="alpaca_paper", record=False)
    assert not rep.ok
    (d,) = rep.differences
    assert d["item"] == "cash" and abs(d["diff"] - 7.0) < 1e-9
    assert abs(d["ledger"] - 600.0) < 1e-9 and abs(d["broker"] - 607.0) < 1e-9     # both sides in slice terms


def test_real_position_drift_in_a_slice_is_still_reported(tmp_path):
    led = slice_ledger(tmp_path)
    rep = reconcile(led, {"SPY": 3.0, "QQQ": 1.0}, 100_000 - 1_400, 0.5, broker="alpaca_paper", record=False)
    assert {d["item"] for d in rep.differences} == {"position:SPY", "position:QQQ"}


def test_a_starting_note_without_a_broker_field_still_counts_under_a_broker_filter(tmp_path):
    led = Ledger(tmp_path / "m.jsonl")
    record_starting_cash(led, 2000)
    rep = reconcile(led, {}, 2000, 0.5, broker="alpaca_paper", record=False)
    assert rep.ok, rep.differences


def test_a_starting_note_for_another_broker_does_not_count(tmp_path):
    led = Ledger(tmp_path / "m.jsonl")
    record_starting_cash(led, 2000, broker="other")
    rep = reconcile(led, {}, 2000, 0.5, broker="alpaca_paper", record=False)
    assert not rep.ok and rep.differences[0]["item"] == "starting_cash"


def test_a_bad_account_baseline_is_refused_not_ignored(tmp_path):
    led = slice_ledger(tmp_path)
    for bad in (0, -5, "100000", float("nan"), True):
        rep = reconcile(led, {"SPY": 2.0}, 98_600.0, 0.5, broker="alpaca_paper", account_starting_cash=bad,
                        record=False)
        assert not rep.ok and rep.differences[0]["item"] == "account_starting_cash", bad


def test_the_sim_broker_still_reconciles_without_a_baseline(tmp_path):
    sb, led = sim_trades(tmp_path)
    assert reconcile_broker(led, sb, tolerance=0.001).ok

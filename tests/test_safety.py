"""Latches and drawdown limits that survive a restart (plan/13-safety-rails.md, ADR-0038).

Made-up ledgers in pytest's temporary folder and the simulated broker only. No network, no broker.
"""
import os
from datetime import date

import pytest

from engine.broker import Order, Rejection, SimBroker
from engine.governor import check
from engine.ledger import Ledger
from engine.safety import PERMANENT_STOP, Safety, latch_path
from helpers import costs, relaxed_limits
from synth import weekdays


def lim(**kw):
    return relaxed_limits(**kw)


def gov_order(**kw):
    d = dict(symbol="SPY", asset_class="us_equity", side="buy", qty=1, est_price=10.0, order_type="market")
    d.update(kw)
    return d


def gov_state(**kw):
    d = dict(equity=10_000.0, cash=10_000.0, positions={}, cumulative_loss_usd=0, today_loss_usd=0, orders_today=0)
    d.update(kw)
    return d


# -- the governor reads the flag it is handed ---------------------------------------------------------

def test_governor_refuses_opening_orders_when_the_permanent_stop_is_latched():
    st = gov_state(permanent_stop_latched=True, positions={"SPY": 5})
    d = check(gov_order(), st, lim())
    assert not d.allowed and any("latched" in r for r in d.reasons)
    assert check(gov_order(side="sell", qty=5), st, lim()).allowed          # a reducing sell still passes
    assert check(gov_order(), gov_state(permanent_stop_latched=False), lim()).allowed


def test_latch_flag_must_be_a_bool():
    assert not check(gov_order(), gov_state(permanent_stop_latched="no"), lim()).allowed


# -- the latch file -----------------------------------------------------------------------------------

def test_latch_is_set_once_the_loss_reaches_the_stop_and_noted_in_the_ledger(tmp_path):
    led = Ledger(tmp_path / "l.jsonl")
    sf = Safety(led, lim(permanent_stop_usd=2000))
    assert sf.observe(equity=1500.0, cumulative_loss_usd=1999.99) == {"permanent_stop_latched": False}
    assert not os.path.exists(latch_path(led.path, PERMANENT_STOP))
    assert sf.observe(equity=1000.0, cumulative_loss_usd=2000.0) == {"permanent_stop_latched": True}
    assert os.path.exists(latch_path(led.path, PERMANENT_STOP))
    notes = [r["payload"] for r in led if r["payload"].get("msg") == "safety_latch_set"]
    assert len(notes) == 1 and notes[0]["latch"] == PERMANENT_STOP
    sf.observe(equity=900.0, cumulative_loss_usd=2500.0)                    # already latched: no second note
    assert sum(1 for r in led if r["payload"].get("msg") == "safety_latch_set") == 1
    assert led.verify() == (True, None)


def test_latch_stays_after_the_account_recovers_and_in_a_new_process(tmp_path):
    path = tmp_path / "l.jsonl"
    Safety(Ledger(path), lim(permanent_stop_usd=2000)).observe(equity=0.0, cumulative_loss_usd=2000.0)
    fresh = Safety(Ledger(path), lim(permanent_stop_usd=2000))             # "the next run"
    assert fresh.observe(equity=2000.0, cumulative_loss_usd=0.0)["permanent_stop_latched"] is True


def test_clearing_the_latch_is_deleting_its_file(tmp_path):
    led = Ledger(tmp_path / "l.jsonl")
    sf = Safety(led, lim(permanent_stop_usd=2000))
    sf.observe(equity=0.0, cumulative_loss_usd=2000.0)
    os.remove(latch_path(led.path, PERMANENT_STOP))                          # the owner, on the PC
    assert sf.observe(equity=2000.0, cumulative_loss_usd=0.0)["permanent_stop_latched"] is False


def test_anything_at_the_latch_path_counts_as_latched(tmp_path):
    led = Ledger(tmp_path / "l.jsonl")
    os.mkdir(latch_path(led.path, PERMANENT_STOP))
    assert Safety(led, lim()).observe(equity=2000.0, cumulative_loss_usd=0.0)["permanent_stop_latched"] is True


def test_safety_needs_a_ledger_with_a_path():
    from engine.safety import SafetyError
    with pytest.raises(SafetyError):
        Safety(object(), lim())


# -- across runs, through the simulated broker --------------------------------------------------------

def test_buys_stay_refused_in_a_later_run_after_the_permanent_stop(tmp_path):
    limits = lim(permanent_stop_usd=500)
    # Run 1: buy 100 shares at 100, the price then falls to 40 and the loss passes 500.
    from engine.data import SessionClock, build_bar
    ds = weekdays(date(2024, 1, 2), 6)
    clock = SessionClock(ds[0], ds[-1])
    led = Ledger(tmp_path / "sim.jsonl")
    br = SimBroker(10_000.0, limits, costs(), led, safety=Safety(led, limits))
    bar = build_bar("SPY", ds[0], 100, 100, 100, 100, 1000, clock)
    br.begin_session(bar)
    assert not isinstance(br.submit(Order("SPY", "buy", 100, est_price=100, signal_date=date(2023, 12, 29))), Rejection)
    bar = build_bar("SPY", ds[1], 40, 40, 40, 40, 1000, clock)
    br.begin_session(bar)
    res = br.submit(Order("SPY", "buy", 1, est_price=40, signal_date=ds[0]))
    assert isinstance(res, Rejection) and any("latched" in r or "permanent stop" in r for r in res.reasons)
    # Run 2: a new broker, a new process in effect, a fresh account at full value. The loss is gone, the latch is not.
    led2 = Ledger(tmp_path / "sim.jsonl")
    br2 = SimBroker(10_000.0, limits, costs(), led2, safety=Safety(led2, limits))
    bar = build_bar("SPY", ds[2], 100, 100, 100, 100, 1000, clock)
    br2.begin_session(bar)
    res = br2.submit(Order("SPY", "buy", 1, est_price=100, signal_date=ds[1]))
    assert isinstance(res, Rejection) and any("latched" in r for r in res.reasons)
    # The owner clears it: the next buy goes through.
    os.remove(latch_path(led2.path, PERMANENT_STOP))
    res = br2.submit(Order("SPY", "buy", 1, est_price=100, signal_date=ds[1]))
    assert not isinstance(res, Rejection)

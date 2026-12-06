"""Latches and drawdown limits that survive a restart (spec 13, plan/ARCHIVE.md, ADR-0038).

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


def stops_only(**kw):
    """Limits whose drawdown numbers are out of the way, so a test of the permanent stop sees only that."""
    return lim(derisk_drawdown_pct=90, derisk_resume_pct=50, halt_drawdown_pct=95, **kw)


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
    sf = Safety(led, stops_only(permanent_stop_usd=2000))
    assert sf.observe(equity=1500.0, cumulative_loss_usd=1999.99)["permanent_stop_latched"] is False
    assert not os.path.exists(latch_path(led.path, PERMANENT_STOP))
    assert sf.observe(equity=1000.0, cumulative_loss_usd=2000.0)["permanent_stop_latched"] is True
    assert os.path.exists(latch_path(led.path, PERMANENT_STOP))
    notes = [r["payload"] for r in led if r["payload"].get("msg") == "safety_latch_set"]
    assert len(notes) == 1 and notes[0]["latch"] == PERMANENT_STOP
    sf.observe(equity=900.0, cumulative_loss_usd=2500.0)                    # already latched: no second note
    assert sum(1 for r in led if r["payload"].get("msg") == "safety_latch_set") == 1
    assert led.verify() == (True, None)


def test_latch_stays_after_the_account_recovers_and_in_a_new_process(tmp_path):
    path = tmp_path / "l.jsonl"
    Safety(Ledger(path), stops_only(permanent_stop_usd=2000)).observe(equity=0.0, cumulative_loss_usd=2000.0)
    fresh = Safety(Ledger(path), stops_only(permanent_stop_usd=2000))             # "the next run"
    assert fresh.observe(equity=2000.0, cumulative_loss_usd=0.0)["permanent_stop_latched"] is True


def test_clearing_the_latch_is_deleting_its_file(tmp_path):
    led = Ledger(tmp_path / "l.jsonl")
    sf = Safety(led, stops_only(permanent_stop_usd=2000))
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
    limits = stops_only(permanent_stop_usd=500)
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


# -- de-risk: 15% below the peak, cut to 50%, until back within 10% (A6, ADR-0038) ----------------

def test_governor_derisk_caps_a_buy_at_half_of_what_the_cap_allows():
    st = gov_state(equity=8_500.0, peak_equity=10_000.0, derisk=True)         # 15% below the peak
    half = 8_500.0 * 0.5
    assert check(gov_order(qty=half / 10.0), st, lim()).allowed              # SPY: the cap is 100%, so 50% passes
    d = check(gov_order(qty=half / 10.0 + 1), st, lim())
    assert not d.allowed and any("de-risk" in r for r in d.reasons)
    assert check(gov_order(side="sell", qty=3), dict(st, positions={"SPY": 3}), lim()).allowed   # sells pass
    ok = gov_state(equity=8_500.0, peak_equity=10_000.0, derisk=False)        # flag off, 15% below: the peak says so
    assert not check(gov_order(qty=half / 10.0 + 1), ok, lim()).allowed
    ok = gov_state(equity=8_501.0, peak_equity=10_000.0, derisk=False)        # 14.99% below, flag off: not de-risked
    assert check(gov_order(qty=half / 10.0 + 1), ok, lim()).allowed


def test_governor_drawdown_limits_come_from_the_file_when_it_has_the_keys():
    st = gov_state(equity=9_000.0, peak_equity=10_000.0)                      # 10% below the peak
    assert check(gov_order(qty=800), st, lim()).allowed
    assert not check(gov_order(qty=800), st, lim(derisk_drawdown_pct=10, derisk_resume_pct=5)).allowed
    for bad in (dict(derisk_exposure_factor=1.5), dict(derisk_resume_pct=20), dict(halt_drawdown_pct=101),
                dict(derisk_drawdown_pct="15")):
        assert not check(gov_order(), gov_state(), lim(**bad)).allowed
    assert not check(gov_order(), gov_state(peak_equity=-1), lim()).allowed
    assert not check(gov_order(), gov_state(derisk="yes"), lim()).allowed


def test_the_peak_is_kept_in_the_ledger_and_derisk_has_hysteresis(tmp_path):
    path = tmp_path / "l.jsonl"
    sf = Safety(Ledger(path), lim())
    seen = []
    for eq in (10_000.0, 12_000.0, 10_600.0, 10_200.0, 10_000.0, 10_800.0, 10_900.0):   # peak 12,000
        seen.append((eq, sf.observe(eq, 0.0)["derisk"]))
    # 10,200 is 15.0% below 12,000: de-risk is on. 10,800 is 10.0% below: back to normal.
    assert seen == [(10_000.0, False), (12_000.0, False), (10_600.0, False), (10_200.0, True),
                    (10_000.0, True), (10_800.0, False), (10_900.0, False)]
    out = Safety(Ledger(path), lim()).observe(11_000.0, 0.0)                  # a new process reads the same ledger
    assert out["peak_equity"] == 12_000.0 and out["derisk"] is False
    led = Ledger(path)
    assert led.verify() == (True, None)
    msgs = [r["payload"]["msg"] for r in led if r["kind"] == "note"]
    assert msgs.count("safety_derisk_on") == 1 and msgs.count("safety_derisk_off") == 1


def test_derisk_stays_on_in_a_new_process_until_within_ten_percent(tmp_path):
    path = tmp_path / "l.jsonl"
    Safety(Ledger(path), lim()).observe(10_000.0, 0.0)
    assert Safety(Ledger(path), lim()).observe(8_400.0, 0.0)["derisk"] is True    # 16% below
    assert Safety(Ledger(path), lim()).observe(8_900.0, 0.0)["derisk"] is True    # 11% below: still cut
    assert Safety(Ledger(path), lim()).observe(9_000.0, 0.0)["derisk"] is False   # 10% below: within


def test_scale_targets_halves_the_rule_while_derisked(tmp_path):
    sf = Safety(Ledger(tmp_path / "l.jsonl"), lim())
    assert sf.scale_targets({"SPY": 1.0, "QQQ": 0.2}, True) == {"SPY": 0.5, "QQQ": 0.1}
    assert sf.scale_targets({"SPY": 1.0}, False) == {"SPY": 1.0}


def test_a_simulated_broker_refuses_buys_over_half_while_derisked_and_allows_them_after(tmp_path):
    from engine.data import SessionClock, build_bar
    limits = lim()
    ds = weekdays(date(2024, 1, 2), 6)
    clock = SessionClock(ds[0], ds[-1])
    led = Ledger(tmp_path / "sim.jsonl")
    br = SimBroker(10_000.0, limits, costs(), led, safety=Safety(led, limits))

    def day(i, px, side, qty):
        bar = build_bar("SPY", ds[i], px, px, px, px, 1000, clock)
        br.begin_session(bar)
        return br.submit(Order("SPY", side, qty, est_price=px, signal_date=ds[i - 1] if i else date(2023, 12, 29)))

    assert not isinstance(day(0, 100, "buy", 80), Rejection)       # 8,000 in SPY, 2,000 cash: equity 10,000 is the peak
    res = day(1, 81.25, "buy", 1)                                   # equity 8,500: 15% below the peak
    assert isinstance(res, Rejection) and any("de-risk" in r for r in res.reasons)
    assert not isinstance(day(2, 81.25, "sell", 40), Rejection)    # sells go through while de-risked
    assert isinstance(day(3, 81.25, "buy", 40), Rejection)         # 80 shares is over 50% of 8,500 again
    assert not isinstance(day(4, 91.0, "buy", 1), Rejection)       # equity 9,280: within 10%, normal again


# -- halt: 22% below the peak, all buys blocked until the owner clears it (A7, ADR-0038) ----------

def test_governor_halt_blocks_opening_orders_and_lets_sells_through():
    held = {"SPY": 3}
    at_22 = gov_state(equity=7_800.0, peak_equity=10_000.0, positions=held)           # exactly 22% below the peak
    d = check(gov_order(), at_22, lim())
    assert not d.allowed and any("drawdown halt" in r for r in d.reasons)
    assert check(gov_order(side="sell", qty=3), at_22, lim()).allowed
    latched = gov_state(equity=10_000.0, halt_latched=True, positions=held)           # recovered, but latched
    assert not check(gov_order(), latched, lim()).allowed
    assert check(gov_order(side="sell", qty=3), latched, lim()).allowed


def test_halt_sets_at_22_percent_and_survives_recovery_and_a_new_process(tmp_path):
    path = tmp_path / "l.jsonl"
    sf = Safety(Ledger(path), lim())
    assert sf.observe(10_000.0, 0.0)["halt_latched"] is False
    assert sf.observe(7_801.0, 0.0)["halt_latched"] is False                          # 21.99% below
    assert not os.path.exists(latch_path(str(path), "halt"))
    assert sf.observe(7_800.0, 0.0)["halt_latched"] is True                           # 22.00% below
    assert os.path.exists(latch_path(str(path), "halt"))
    out = Safety(Ledger(path), lim()).observe(10_000.0, 0.0)                           # next run, fully recovered
    assert out["halt_latched"] is True and out["derisk"] is False
    led = Ledger(path)
    assert led.verify() == (True, None)
    assert sum(1 for r in led if r["payload"].get("msg") == "safety_latch_set" and r["payload"]["latch"] == "halt") == 1


def test_clearing_the_halt_is_deleting_its_file_and_the_peak_stays(tmp_path):
    path = tmp_path / "l.jsonl"
    sf = Safety(Ledger(path), lim())
    sf.observe(10_000.0, 0.0)
    sf.observe(7_000.0, 0.0)
    os.remove(latch_path(str(path), "halt"))                                           # the owner
    assert sf.observe(9_000.0, 0.0)["halt_latched"] is False                           # back within 10%: stays clear
    assert sf.observe(7_000.0, 0.0)["halt_latched"] is True                            # the old peak still counts


def test_a_simulated_broker_blocks_buys_after_the_halt_in_this_run_and_the_next(tmp_path):
    from engine.data import SessionClock, build_bar
    limits = lim()
    ds = weekdays(date(2024, 1, 2), 6)
    clock = SessionClock(ds[0], ds[-1])
    led = Ledger(tmp_path / "sim.jsonl")
    br = SimBroker(10_000.0, limits, costs(), led, safety=Safety(led, limits))

    def day(b, i, px, side, qty):
        bar = build_bar("SPY", ds[i], px, px, px, px, 1000, clock)
        b.begin_session(bar)
        return b.submit(Order("SPY", side, qty, est_price=px, signal_date=ds[i - 1] if i else date(2023, 12, 29)))

    assert not isinstance(day(br, 0, 100, "buy", 90), Rejection)       # 9,000 in SPY: equity 10,000 is the peak
    res = day(br, 2, 70.0, "buy", 1)                                    # equity 7,300: 27% below the peak
    assert isinstance(res, Rejection) and any("drawdown halt" in r for r in res.reasons)
    assert not isinstance(day(br, 3, 70.0, "sell", 10), Rejection)     # sells stay allowed
    led2 = Ledger(tmp_path / "sim.jsonl")                               # the next run: a fresh broker on the ledger
    br2 = SimBroker(10_000.0, limits, costs(), led2, safety=Safety(led2, limits))
    res = day(br2, 4, 100.0, "buy", 1)                                  # equity back at 10,000, still latched
    assert isinstance(res, Rejection) and any("halt" in r for r in res.reasons)

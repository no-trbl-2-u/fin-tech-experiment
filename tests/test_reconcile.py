from datetime import date

import pytest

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


# --- 27.10 (A19, D107, finding U3-C): a number that is not a number is never a match ---

import math

import pytest


def _plain(tmp_path):
    led = Ledger(tmp_path / "l.jsonl")
    record_starting_cash(led, 2000)
    led.append("fill", {"symbol": "SPY", "side": "buy", "qty": 1.0, "price": 500.0, "fee": 0.0})
    return led        # ledger cash 1500, SPY 1


def _items(rep):
    return {d["item"]: d for d in rep.differences}


@pytest.mark.parametrize("record", [True, False])
@pytest.mark.parametrize("bad", [float("nan"), float("inf"), float("-inf")])
def test_a19_a_broker_cash_that_is_not_finite_is_a_difference(tmp_path, bad, record):
    led = _plain(tmp_path)
    rep = reconcile(led, {"SPY": 1.0}, bad, 0.01, record=record)
    assert rep.ok is False
    (d,) = rep.differences
    assert "not a finite number" in d["item"] and "cash" in d["item"]
    assert d["broker"] is None and d["diff"] is None
    assert [r["kind"] for r in led].count("reconcile") == (1 if record else 0)


@pytest.mark.parametrize("record", [True, False])
def test_a19_a_broker_quantity_of_nan_is_a_difference(tmp_path, record):
    led = _plain(tmp_path)
    rep = reconcile(led, {"SPY": float("nan")}, 1500.0, 0.01, record=record)
    assert rep.ok is False
    (d,) = rep.differences
    assert "not a finite number" in d["item"] and "SPY" in d["item"]
    assert d["broker"] is None and d["diff"] is None
    assert [r["kind"] for r in led].count("reconcile") == (1 if record else 0)


def test_a19_a_nan_quantity_of_a_symbol_the_ledger_does_not_hold_is_a_difference_too(tmp_path):
    rep = reconcile(_plain(tmp_path), {"SPY": 1.0, "QQQ": float("nan")}, 1500.0, 0.01, record=False)
    assert not rep.ok and "QQQ" in rep.differences[0]["item"]


def test_a19_an_infinite_quantity_is_a_difference(tmp_path):
    rep = reconcile(_plain(tmp_path), {"SPY": float("inf")}, 1500.0, 0.01, record=False)
    assert not rep.ok and "not a finite number" in rep.differences[0]["item"]


def test_a19_the_other_differences_are_still_listed_beside_a_nan(tmp_path):
    rep = reconcile(_plain(tmp_path), {"SPY": 3.0}, float("nan"), 0.01, record=False)
    assert [d["item"] for d in rep.differences if "not a finite number" in d["item"]] != []
    assert _items(rep)["position:SPY"]["diff"] == 2.0


def test_a19_a_nan_broker_cash_beside_no_starting_cash_is_still_not_ok(tmp_path):
    rep = reconcile(Ledger(tmp_path / "l.jsonl"), {}, float("nan"), 0.01, record=False)
    assert not rep.ok and any("not a finite number" in d["item"] for d in rep.differences)


def test_a19_a_recorded_report_holds_no_nan(tmp_path):
    led = _plain(tmp_path)
    reconcile(led, {"SPY": float("nan")}, float("nan"), 0.01)
    (rec,) = [r for r in led if r["kind"] == "reconcile"]
    assert rec["payload"]["ok"] is False
    assert all(d["broker"] is None and d["diff"] is None for d in rec["payload"]["differences"])


@pytest.mark.parametrize("bad", [float("nan"), -0.01, -1, float("inf")])
@pytest.mark.parametrize("record", [True, False])
def test_a19_a_tolerance_that_is_not_a_finite_number_at_or_above_zero_raises(tmp_path, bad, record):
    led = _plain(tmp_path)
    n = len(list(led))
    with pytest.raises(ValueError, match="tolerance"):
        reconcile(led, {"SPY": 1.0}, 1100.0, bad, record=record)
    with pytest.raises(ValueError, match="qty_tolerance"):
        reconcile(led, {"SPY": 1.0}, 1500.0, 0.01, qty_tolerance=bad, record=record)
    assert len(list(led)) == n          # nothing was written


def test_a19_a_zero_tolerance_is_allowed_and_exact(tmp_path):
    led = _plain(tmp_path)
    assert reconcile(led, {"SPY": 1.0}, 1500.0, 0, qty_tolerance=0, record=False).ok
    assert not reconcile(led, {"SPY": 1.0}, 1499.99, 0, record=False).ok


def test_a19_finite_numbers_behave_as_before(tmp_path):
    led = _plain(tmp_path)
    assert reconcile(led, {"SPY": 1.0}, 1500.0, 0.01, record=False).ok
    rep = reconcile(led, {"SPY": 1.0}, 1100.0, 0.01, record=False)
    assert not rep.ok and math.isclose(_items(rep)["cash"]["diff"], -400.0)


# -- 31.2 (A4, A5): the report counts the fills it was rebuilt from; a slice with a hand-worked cash -------

def test_a4_the_report_counts_the_fills_after_the_broker_filter_and_the_record_carries_it(tmp_path):
    led = slice_ledger(tmp_path)
    led.append("fill", {"symbol": "SPY", "side": "buy", "qty": 1.0, "price": 700.0, "broker": "other"})
    led.append("fill", {"symbol": "SPY", "side": "buy", "qty": 1.0, "price": 700.0})        # no broker field
    rep = reconcile(led, {"SPY": 2.0}, 100_000 - 1_400, 0.5, broker="alpaca_paper")
    assert rep.fills == 1 and rep.ok
    assert [r["payload"]["fills"] for r in led if r["kind"] == "reconcile"] == [1]
    # without a broker filter every fill counts
    assert reconcile(led, {"SPY": 4.0}, 0.0, 0.5, record=False).fills == 3


def test_a4_a_report_with_no_fill_says_zero(tmp_path):
    led = Ledger(tmp_path / "l.jsonl")
    record_starting_cash(led, 2000, broker="alpaca_paper")
    assert reconcile(led, {}, 2000.0, 1.0, broker="alpaca_paper", record=False).fills == 0


def test_a5_hand_figures_the_cash_tolerance_reads_the_difference_in_the_slices_terms(tmp_path):
    # Working: the slice starts at 2000 (the account at 100000); two SPY bought at 100 with no fee cost 200,
    # so the slice's expected cash is 2000 - 200 = 1800, and the account's expected cash is
    # 100000 - 200 = 99800 (24.21: broker cash less account start plus slice start). Tolerance 1.00.
    led = Ledger(tmp_path / "l.jsonl")
    record_starting_cash(led, 2000, broker="alpaca_paper", account_usd=100_000)
    led.append("fill", {"symbol": "SPY", "side": "buy", "qty": 2.0, "price": 100.0, "fee": 0.0,
                        "broker": "alpaca_paper"})
    ok = reconcile(led, {"SPY": 2.0}, 99_800.50, 1.0, broker="alpaca_paper", record=False)
    assert ok.ok and ok.ledger_cash == 1800.0
    bad = reconcile(led, {"SPY": 2.0}, 99_801.50, 1.0, broker="alpaca_paper", record=False)
    assert not bad.ok and [d["item"] for d in bad.differences] == ["cash"]
    assert bad.differences[0]["diff"] == pytest.approx(1.5)
    below = reconcile(led, {"SPY": 2.0}, 99_798.50, 1.0, broker="alpaca_paper", record=False)
    assert below.differences[0]["diff"] == pytest.approx(-1.5)


def test_a5_the_24_21_case_two_spy_fills_against_100k_and_one_share_less(tmp_path):
    led = Ledger(tmp_path / "l.jsonl")
    record_starting_cash(led, 2000, broker="alpaca_paper", account_usd=100_000)
    for _ in range(2):
        led.append("fill", {"symbol": "SPY", "side": "buy", "qty": 1.0, "price": 100.0, "broker": "alpaca_paper"})
    assert reconcile(led, {"SPY": 2.0}, 99_800.0, 1.0, broker="alpaca_paper", record=False).ok
    rep = reconcile(led, {"SPY": 1.0}, 99_800.0, 1.0, broker="alpaca_paper", record=False)
    assert [d["item"] for d in rep.differences] == ["position:SPY"]


# -- 32.7 (A8): the severity 3 survivors of 32.6's run in engine/reconcile.py ---------------------------------

def test_mu3_reconcile_12_another_brokers_fills_count_toward_neither_cash_nor_positions(tmp_path):
    # The slice: 2,000 start, 2 SPY bought at 700 under alpaca_paper -> ledger cash 2,000 - 1,400 = 600.
    # A fill tagged "other" (3 QQQ at 100) must not count. #12 (filter removed) gives cash 300 and QQQ 3.
    # (31.2's test_a4_the_report_counts_... also kills #12 through the fill count.)
    led = slice_ledger(tmp_path, with_account=False)
    led.append("fill", {"symbol": "QQQ", "side": "buy", "qty": 3.0, "price": 100.0, "broker": "other"})
    rep = reconcile(led, {"SPY": 2.0}, 600.0, 0.5, broker="alpaca_paper", record=False)
    assert rep.ok and rep.differences == []
    assert rep.ledger_cash == 600.0 and rep.ledger_positions == {"SPY": 2.0}


def test_mu3_reconcile_47_one_share_in_the_ledger_and_none_at_the_broker_is_a_difference(tmp_path):
    # 2,000 start, 1 SPY bought at 100 with no fee: ledger cash 1,900, SPY 1. The broker has the cash and no
    # SPY: the difference is 0 - 1 = -1. #47 (bp.get(s, 1)) reads the missing broker position as 1 and the
    # report is ok.
    led = Ledger(tmp_path / "l.jsonl")
    record_starting_cash(led, 2000)
    led.append("fill", {"symbol": "SPY", "side": "buy", "qty": 1.0, "price": 100.0})
    rep = reconcile(led, {}, 1900.0, 0.5, record=False)
    assert not rep.ok
    assert rep.differences == [{"item": "position:SPY", "ledger": 1.0, "broker": 0.0, "diff": -1.0}]


# --- 31.9 (A?start-cash-repair): a ledger with fills and no starting-cash note is repaired once -----------------

from decimal import Decimal  # noqa: E402

from engine.reconcile import repair_starting_cash  # noqa: E402

PB = "alpaca_paper"


def _fills_ledger(tmp_path, note=False, fills=((("o1", "SPY", "buy", 2.0, 100.0)), ("o2", "SPY", "sell", 1.0, 110.0))):
    led = Ledger(tmp_path / "l.jsonl")
    if note:
        record_starting_cash(led, 2000.0, broker=PB, account_usd=100_000.0)
    for coid, sym, side, q, px in fills:
        led.append("order", {"order": {"symbol": sym, "side": side, "qty": q}, "broker": PB, "client_order_id": coid})
        led.append("fill", {"symbol": sym, "side": side, "qty": q, "price": px, "broker": PB,
                            "client_order_id": coid, "order_id": "id-" + coid})
    return led


def _broker_orders(*rows):
    return {c: {"symbol": s, "side": sd, "qty": q, "price": p} for c, s, sd, q, p in rows}


GOOD = _broker_orders(("o1", "SPY", "buy", 2.0, 100.0), ("o2", "SPY", "sell", 1.0, 110.0))
# the ledger spent 2 * 100 and took back 1 * 110, so the slice's cash fell by 90; the account holds 99_910 now
ACCOUNT_NOW = 99_910.0


def _notes(led):
    return [r["payload"] for r in led if r["kind"] == "note" and r["payload"].get("msg") == "starting_cash"]


def test_a31_9_the_repair_writes_the_note_when_every_fill_matches(tmp_path):
    led = _fills_ledger(tmp_path)
    res = repair_starting_cash(led, GOOD, ACCOUNT_NOW, 2000.0, broker=PB)
    assert res.ok and res.reasons == [] and res.fills_checked == 2
    (n,) = _notes(led)
    assert n["repair"] is True and n["fills_checked"] == 2 and n["broker"] == PB
    assert n["usd"] == 2000.0 and n["account_usd"] == 100_000.0     # 99_910 + 200 - 110, before the first fill


def test_a31_9_after_a_repair_reconcile_on_the_same_data_reads_ok(tmp_path):
    led = _fills_ledger(tmp_path)
    assert not reconcile(led, {"SPY": 1.0}, ACCOUNT_NOW, 1.0, broker=PB, record=False).ok     # before: no note
    repair_starting_cash(led, GOOD, ACCOUNT_NOW, 2000.0, broker=PB)
    rep = reconcile(led, {"SPY": 1.0}, ACCOUNT_NOW, 1.0, broker=PB, record=False)
    assert rep.ok and rep.fills == 2


def test_a31_9_after_a_repair_a_real_mismatch_still_shows(tmp_path):
    led = _fills_ledger(tmp_path)
    repair_starting_cash(led, GOOD, ACCOUNT_NOW, 2000.0, broker=PB)
    rep = reconcile(led, {"SPY": 2.0}, ACCOUNT_NOW, 1.0, broker=PB, record=False)
    assert not rep.ok and rep.differences[0]["item"] == "position:SPY"


@pytest.mark.parametrize("what,orders", [
    ("wrong price", _broker_orders(("o1", "SPY", "buy", 2.0, 100.5), ("o2", "SPY", "sell", 1.0, 110.0))),
    ("wrong quantity", _broker_orders(("o1", "SPY", "buy", 3.0, 100.0), ("o2", "SPY", "sell", 1.0, 110.0))),
    ("wrong side", _broker_orders(("o1", "SPY", "sell", 2.0, 100.0), ("o2", "SPY", "sell", 1.0, 110.0))),
    ("wrong symbol", _broker_orders(("o1", "QQQ", "buy", 2.0, 100.0), ("o2", "SPY", "sell", 1.0, 110.0))),
    ("a ledger fill the broker has no order for", _broker_orders(("o1", "SPY", "buy", 2.0, 100.0))),
    ("the broker order did not fill", _broker_orders(("o1", "SPY", "buy", 0.0, None), ("o2", "SPY", "sell", 1.0, 110.0))),
])
def test_a31_9_an_unmatched_fill_refuses_and_writes_nothing(tmp_path, what, orders):
    led = _fills_ledger(tmp_path)
    before = len(list(led))
    res = repair_starting_cash(led, orders, ACCOUNT_NOW, 2000.0, broker=PB)
    assert not res.ok and res.reasons, what
    assert len(list(led)) == before and _notes(led) == []


def _with_unfilled_o3(tmp_path):
    led = _fills_ledger(tmp_path)
    led.append("order", {"order": {"symbol": "SPY", "side": "buy", "qty": 1.0}, "broker": PB, "client_order_id": "o3"})
    return led


def test_a31_9_a_slice_order_that_never_filled_is_fine(tmp_path):
    led = _with_unfilled_o3(tmp_path)
    quiet = dict(GOOD, o3={"symbol": "SPY", "side": "buy", "qty": 0.0, "price": None})
    assert repair_starting_cash(led, quiet, ACCOUNT_NOW, 2000.0, broker=PB).ok


def test_a31_9_an_extra_broker_fill_on_a_slice_order_refuses(tmp_path):
    led = _with_unfilled_o3(tmp_path)
    before = len(list(led))
    extra = dict(GOOD, o3={"symbol": "SPY", "side": "buy", "qty": 1.0, "price": 99.0})
    res = repair_starting_cash(led, extra, ACCOUNT_NOW, 2000.0, broker=PB)
    assert not res.ok and len(list(led)) == before and _notes(led) == []


def test_a31_9_a_slice_order_the_broker_could_not_be_asked_about_refuses(tmp_path):
    led = _with_unfilled_o3(tmp_path)
    res = repair_starting_cash(led, GOOD, ACCOUNT_NOW, 2000.0, broker=PB)       # no answer for o3
    assert not res.ok and _notes(led) == []


def test_a31_9_an_extra_ledger_fill_refuses(tmp_path):
    led = _fills_ledger(tmp_path)
    led.append("fill", {"symbol": "SPY", "side": "buy", "qty": 1.0, "price": 100.0, "broker": PB,
                        "client_order_id": "ghost"})
    before = len(list(led))
    res = repair_starting_cash(led, GOOD, ACCOUNT_NOW, 2000.0, broker=PB)
    assert not res.ok and len(list(led)) == before


def test_a31_9_a_fill_with_no_client_order_id_refuses(tmp_path):
    led = Ledger(tmp_path / "l.jsonl")
    led.append("fill", {"symbol": "SPY", "side": "buy", "qty": 1.0, "price": 100.0, "broker": PB})
    assert not repair_starting_cash(led, {}, 99_900.0, 2000.0, broker=PB).ok and _notes(led) == []


def test_a31_9_partial_fills_of_one_order_match_the_brokers_cumulative_fill(tmp_path):
    led = Ledger(tmp_path / "l.jsonl")
    for q, px in ((1.0, 100.0), (1.0, 102.0)):
        led.append("fill", {"symbol": "SPY", "side": "buy", "qty": q, "price": px, "broker": PB, "client_order_id": "p"})
    ok = repair_starting_cash(led, _broker_orders(("p", "SPY", "buy", 2.0, 101.0)), 99_798.0, 2000.0, broker=PB)
    assert ok.ok and ok.fills_checked == 2
    led2 = Ledger(tmp_path / "l2.jsonl")
    for q, px in ((1.0, 100.0), (1.0, 102.0)):
        led2.append("fill", {"symbol": "SPY", "side": "buy", "qty": q, "price": px, "broker": PB, "client_order_id": "p"})
    bad = repair_starting_cash(led2, _broker_orders(("p", "SPY", "buy", 2.0, 100.0)), 99_798.0, 2000.0, broker=PB)
    assert not bad.ok and _notes(led2) == []


def test_a31_9_a_ledger_with_a_note_is_refused(tmp_path):
    led = _fills_ledger(tmp_path, note=True)
    before = len(list(led))
    res = repair_starting_cash(led, GOOD, ACCOUNT_NOW, 2000.0, broker=PB)
    assert not res.ok and "note" in " ".join(res.reasons) and len(list(led)) == before


def test_a31_9_a_note_for_another_broker_does_not_stop_the_repair(tmp_path):
    led = _fills_ledger(tmp_path)
    record_starting_cash(led, 500.0, broker="other")
    assert repair_starting_cash(led, GOOD, ACCOUNT_NOW, 2000.0, broker=PB).ok


def test_a31_9_a_ledger_with_no_fills_is_refused(tmp_path):
    led = Ledger(tmp_path / "l.jsonl")
    res = repair_starting_cash(led, {}, 100_000.0, 2000.0, broker=PB)
    assert not res.ok and "no fill" in " ".join(res.reasons) and list(led) == []


def test_a31_9_a_repair_twice_writes_one_note(tmp_path):
    led = _fills_ledger(tmp_path)
    assert repair_starting_cash(led, GOOD, ACCOUNT_NOW, 2000.0, broker=PB).ok
    assert not repair_starting_cash(led, GOOD, ACCOUNT_NOW, 2000.0, broker=PB).ok
    assert len(_notes(led)) == 1


@pytest.mark.parametrize("cash", [float("nan"), float("inf"), None, "x", True])
def test_a31_9_a_cash_that_is_not_a_number_refuses(tmp_path, cash):
    led = _fills_ledger(tmp_path)
    assert not repair_starting_cash(led, GOOD, cash, 2000.0, broker=PB).ok and _notes(led) == []


def test_a31_9_the_worked_back_cash_adds_fees_and_uses_decimals(tmp_path):
    led = Ledger(tmp_path / "l.jsonl")
    led.append("fill", {"symbol": "SPY", "side": "buy", "qty": 3.0, "price": 0.1, "fee": 0.2, "broker": PB,
                        "client_order_id": "a"})
    res = repair_starting_cash(led, _broker_orders(("a", "SPY", "buy", 3.0, 0.1)), 1000.0, 2000.0, broker=PB)
    assert res.ok and res.account_usd == Decimal("1000.5")      # 1000 + 3 * 0.1 + 0.2, no float noise
    assert _notes(led)[0]["account_usd"] == 1000.5


# --- a repair's own note is corrected when it was worked back from a wrong cash (issue #289, 2026-12-23) ---------

def test_a_wrong_repair_note_is_corrected_and_the_gap_goes(tmp_path):
    led = _fills_ledger(tmp_path)
    assert repair_starting_cash(led, GOOD, ACCOUNT_NOW - 19.37, 2000.0, broker=PB).ok       # sale fees not taken out
    rep = reconcile(led, {"SPY": 1.0}, ACCOUNT_NOW, 1.0, broker=PB, record=False)
    assert [d["item"] for d in rep.differences] == ["cash"] and rep.differences[0]["diff"] == pytest.approx(19.37)
    first = next(r for r in led if r["kind"] == "note" and r["payload"].get("msg") == "starting_cash")
    assert repair_starting_cash(led, GOOD, ACCOUNT_NOW, 2000.0, broker=PB).ok
    old, new = _notes(led)
    assert "corrects" not in old and new["corrects"] == first["seq"] and new["repair"] is True
    assert new["account_usd"] == 100_000.0 and new["was_account_usd"] == pytest.approx(99_980.63)
    assert reconcile(led, {"SPY": 1.0}, ACCOUNT_NOW, 1.0, broker=PB, record=False).ok
    assert not reconcile(led, {"SPY": 1.0}, ACCOUNT_NOW - 5, 1.0, broker=PB, record=False).ok       # still watched
    assert not repair_starting_cash(led, GOOD, ACCOUNT_NOW, 2000.0, broker=PB).ok and len(_notes(led)) == 2


def test_a_correction_still_needs_every_fill_matched_and_a_dry_run_writes_nothing(tmp_path):
    led = _fills_ledger(tmp_path)
    repair_starting_cash(led, GOOD, ACCOUNT_NOW - 19.37, 2000.0, broker=PB)
    bad = _broker_orders(("o1", "SPY", "buy", 2.0, 100.0), ("o2", "SPY", "sell", 1.0, 111.0))
    assert not repair_starting_cash(led, bad, ACCOUNT_NOW, 2000.0, broker=PB).ok
    assert repair_starting_cash(led, GOOD, ACCOUNT_NOW, 2000.0, broker=PB, record=False).ok
    assert len(_notes(led)) == 1


def test_a_second_note_that_names_no_note_in_use_is_ignored(tmp_path):
    led = _fills_ledger(tmp_path, note=True)
    led.append("note", {"msg": "starting_cash", "usd": 2000.0, "account_usd": 50_000.0, "broker": PB})
    led.append("note", {"msg": "starting_cash", "usd": 2000.0, "account_usd": 50_000.0, "broker": PB, "repair": True,
                        "corrects": 999})
    assert reconcile(led, {"SPY": 1.0}, ACCOUNT_NOW, 1.0, broker=PB, record=False).ok

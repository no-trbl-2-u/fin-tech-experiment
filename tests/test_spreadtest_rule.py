"""The written rule of the options spread past-data test (plan 44, chunk 44.9, A9): trend, expiry, strikes, width, exits.

Made-up bars only. Nothing here reads a data file."""
import math
from dataclasses import replace
from datetime import date

import pytest

from engine import options as opt
from engine.spreadtest import rule
from synth import make_bars, weekdays

DAYS = weekdays(date(2024, 1, 2), 90)
T = 80                                          # an index into DAYS; DAYS[T] is the day under test


def closes_flat(n=90, last=None):
    c = [100 + 1.5 * math.sin(i * 0.9) for i in range(n)]
    if last is not None:
        c[T] = last
    return c


def bars_for(closes, symbol="SPY"):
    return make_bars(DAYS[:len(closes)], closes, symbol=symbol)


P = {v: rule.Params(version=v) for v in "CD"}


# ---------------------------------------------------------------- the calendar pieces
def test_last_session_of_week():
    assert rule.last_session_of_week(date(2024, 3, 1), date(2024, 3, 4)) is True      # Friday, Monday next
    assert rule.last_session_of_week(date(2024, 3, 28), date(2024, 4, 1)) is True     # Thursday before Good Friday
    assert rule.last_session_of_week(date(2024, 3, 4), date(2024, 3, 5)) is False
    assert rule.last_session_of_week(date(2024, 3, 1), None) is True


def test_pick_expiry_is_the_friday_nearest_30_days_from_21_to_42():
    p = P["D"]
    assert rule.pick_expiry(date(2024, 3, 1), p) == date(2024, 3, 29)     # Fri +28 beats Fri +35
    assert rule.pick_expiry(date(2024, 3, 4), p) == date(2024, 4, 5)      # Mon: Fri +32 beats +25 (|2| against |5|)
    assert rule.pick_expiry(date(2024, 3, 6), p) == date(2024, 4, 5)      # Wed: Fri +30 exactly
    for d in DAYS[60:]:
        e = rule.pick_expiry(d, p)
        assert e.weekday() == 4 and 21 <= (e - d).days <= 42


def test_pick_expiry_tie_takes_the_earlier_friday():
    # a target of 31 from a Friday: +28 and +35 are 3 and 4 away; a target of 31.5 cannot be had, so make a tie by hand
    p = replace(P["D"], target_days=32, min_days=21, max_days=42)
    assert rule.pick_expiry(date(2024, 3, 1), p) == date(2024, 4, 5)      # +35 (|3|) against +28 (|4|)
    p = replace(P["D"], target_days=31)
    assert rule.pick_expiry(date(2024, 3, 1), p) == date(2024, 3, 29)     # +28 (|3|) against +35 (|4|)


def test_params_refuse_nonsense():
    with pytest.raises(rule.RuleError):
        rule.Params(version="X")
    with pytest.raises(rule.RuleError):
        rule.Params(version="C", delta=1.5)
    with pytest.raises(rule.RuleError):
        rule.Params(version="C", min_days=40, max_days=30)


def test_occ_symbol():
    assert rule.occ_symbol("SPY", date(2024, 4, 5), "call", 485) == "SPY240405C00485000"
    assert rule.occ_symbol("QQQ", date(2024, 4, 5), "put", 475.0) == "QQQ240405P00475000"


# ---------------------------------------------------------------- the trend
def test_trend_up_and_down():
    p = P["D"]
    up = [100 + i * 0.2 for i in range(80)]
    down = [100 - i * 0.2 for i in range(80)]
    assert rule.trend_of(up, p) == "up" and rule.trend_of(down, p) == "down"
    flat = [100.0] * 80
    assert rule.trend_of(flat, p) == "down"                    # not above: down


# ---------------------------------------------------------------- opens
def test_debit_up_buys_the_call_nearest_the_money_and_sells_one_width_higher():
    c = [100 + i * 0.15 + 0.5 * math.sin(i) for i in range(90)]
    d = rule.decide("SPY", bars_for(c), DAYS[T], P["D"], room_usd=100)
    assert d.kind == "debit" and d.right == "call" and d.trend == "up"
    assert d.long_strike == math.floor(c[T] + 0.5) and d.short_strike == d.long_strike + d.width
    assert d.expiry == rule.pick_expiry(DAYS[T], P["D"]) and d.signal_date == DAYS[T]
    assert d.max_loss_per_contract <= 100 and 0 < d.net_mid < d.width
    assert d.long_symbol == rule.occ_symbol("SPY", d.expiry, "call", d.long_strike)


def test_debit_down_buys_the_put_nearest_the_money_and_sells_one_width_lower():
    c = [120 - i * 0.15 + 0.5 * math.sin(i) for i in range(90)]
    d = rule.decide("QQQ", bars_for(c, "QQQ"), DAYS[T], P["D"], room_usd=100)
    assert d.right == "put" and d.trend == "down" and d.kind == "debit"
    assert d.long_strike == math.floor(c[T] + 0.5) and d.short_strike == d.long_strike - d.width


def test_credit_up_sells_the_put_nearest_delta_30_and_buys_one_width_lower():
    c = [100 + i * 0.15 + 0.5 * math.sin(i) for i in range(90)]
    d = rule.decide("SPY", bars_for(c), DAYS[T], P["C"], room_usd=100)
    assert d.kind == "credit" and d.right == "put"
    assert d.long_strike == d.short_strike - d.width
    spot, p = c[T], P["C"]
    vol = opt.premium_vol(opt.realised_vol(c[:T + 1], 60), p.vol_premium, p.vol_premium_kind)
    years = opt.years_to_expiry(DAYS[T], d.expiry)
    gap = lambda k: abs(abs(rule.delta_of("put", spot, k, years, 0.0, vol)) - 0.30)       # noqa: E731
    assert all(gap(d.short_strike) <= gap(k) + 1e-12 for k in range(60, int(spot) + 1))
    assert d.short_strike <= spot and d.max_loss_per_contract <= 100


def test_credit_down_sells_the_call_nearest_delta_30_and_buys_one_width_higher():
    c = [130 - i * 0.15 + 0.5 * math.sin(i) for i in range(90)]
    d = rule.decide("IWM", bars_for(c, "IWM"), DAYS[T], P["C"], room_usd=100)
    assert d.right == "call" and d.kind == "credit" and d.trend == "down"
    assert d.long_strike == d.short_strike + d.width and d.short_strike >= c[T]


def test_width_is_the_widest_whole_dollar_that_fits_the_room():
    c = [100 + i * 0.15 + 4 * math.sin(i * 1.7) for i in range(90)]        # volatile enough that a call costs more than the room
    bars = bars_for(c)
    widths = {r: rule.decide("SPY", bars, DAYS[T], P["D"], room_usd=r) for r in (60, 100, 200, 400)}
    ws = [None if d is None else d.width for d in widths.values()]
    got = [w for w in ws if w is not None]
    assert got == sorted(got) and got[-1] > got[0]                      # more room, a wider spread (or the same)
    for r, d in widths.items():
        if d is None:
            continue
        assert d.max_loss_per_contract <= r
        wider = rule.decide("SPY", bars, DAYS[T], replace(P["D"]), room_usd=r)
        # one dollar wider would not fit: check with the model directly
        w = d.width + 1
        long_k, short_k = d.long_strike, d.long_strike + w
        vol = opt.premium_vol(opt.realised_vol(c[:T + 1], 60), 0.01425, "add")
        net = (rule.model_mid("call", c[T], long_k, DAYS[T], d.expiry, vol) -
               rule.model_mid("call", c[T], short_k, DAYS[T], d.expiry, vol))
        assert not (0 < net < w and net * 100 <= r)
        assert wider == d


def test_no_decision_when_not_even_one_dollar_fits():
    c = [100 + i * 0.15 + 0.5 * math.sin(i) for i in range(90)]
    assert rule.decide("SPY", bars_for(c), DAYS[T], P["D"], room_usd=1.0) is None
    assert rule.decide("SPY", bars_for(c), DAYS[T], P["D"], room_usd=0) is None
    assert rule.decide("SPY", bars_for(c), DAYS[T], P["D"], room_usd=float("nan")) is None


def test_no_decision_on_too_few_closes_or_a_day_that_is_not_the_week_end():
    c = [100 + i * 0.15 for i in range(90)]
    assert rule.decide("SPY", bars_for(c), DAYS[59], P["D"], room_usd=100) is None      # 60 closes: the model needs 61
    assert rule.decide("SPY", bars_for(c), DAYS[60], P["D"], room_usd=100) is not None
    assert rule.decide("SPY", bars_for(c), DAYS[T], P["D"], room_usd=100, week_end=False) is None


def test_a_day_with_no_bar_is_refused():
    c = [100 + i * 0.15 for i in range(90)]
    with pytest.raises(rule.RuleError):
        rule.decide("SPY", bars_for(c[:70]), DAYS[T], P["D"], room_usd=100)


def test_same_bars_same_decision_twice():
    c = [100 + i * 0.15 + 0.5 * math.sin(i) for i in range(90)]
    for v in "CD":
        a = rule.decide("SPY", bars_for(c), DAYS[T], P[v], room_usd=100)
        b = rule.decide("SPY", bars_for(c), DAYS[T], P[v], room_usd=100)
        assert a == b and a is not None


# ---------------------------------------------------------------- no look-ahead
@pytest.mark.parametrize("v", "CD")
def test_a_decision_on_day_t_reads_nothing_after_t(v):
    c = [100 + i * 0.15 + 0.5 * math.sin(i) for i in range(90)]
    base = rule.decide("SPY", bars_for(c), DAYS[T], P[v], room_usd=100)
    # bars cut at T, and bars after T rewritten wildly, give the same decision
    assert rule.decide("SPY", bars_for(c[:T + 1]), DAYS[T], P[v], room_usd=100) == base
    wild = c[:T + 1] + [1.0 + 500 * (i % 2) for i in range(9)]
    assert rule.decide("SPY", bars_for(wild), DAYS[T], P[v], room_usd=100) == base


def test_the_rule_reads_bars_only_through_their_dates():
    """A bar object after T that raises on any price read: the decision never touches it."""
    class Poison:
        def __init__(self, d):
            self.date = d

        def __getattr__(self, name):
            raise AssertionError(f"a bar after T was read ({name})")

    c = [100 + i * 0.15 + 0.5 * math.sin(i) for i in range(90)]
    mixed = list(bars_for(c[:T + 1])) + [Poison(d) for d in DAYS[T + 1:T + 6]]
    for v in "CD":
        assert rule.decide("SPY", mixed, DAYS[T], P[v], room_usd=100) == rule.decide("SPY", bars_for(c[:T + 1]), DAYS[T], P[v], 100)
    unit = _unit("debit", "call", 99, 100, 0.4, rule.pick_expiry(DAYS[T], P["D"]))
    assert rule.exit_decisions({"u": unit}, {"SPY": mixed}, DAYS[T], DAYS, P["D"]) == \
        rule.exit_decisions({"u": unit}, {"SPY": bars_for(c[:T + 1])}, DAYS[T], DAYS, P["D"])


# ---------------------------------------------------------------- exits on hand-built cases
def _unit(net_side, right, long_k, short_k, entry, expiry, underlying="SPY"):
    return {"underlying": underlying, "expiry": expiry.isoformat(), "right": right, "long_strike": long_k,
            "short_strike": short_k, "net_side": net_side, "width": abs(long_k - short_k), "entry_net": entry,
            "contracts": 1}


EXP = date(2024, 5, 3)       # Friday; DAYS[T] is 2024-04-26 (Friday): 5 sessions to 2024-05-03


def _bars_at(spot):
    return bars_for(closes_flat(90, last=spot))


def test_exit_dates_used_below_are_what_they_claim():
    assert DAYS[T] == date(2024, 4, 26)
    assert rule.sessions_left(DAYS[T], EXP, DAYS) == 5
    assert rule.sessions_left(DAYS[T - 1], EXP, DAYS) == 6


def test_debit_exits_at_the_target_when_deep_in_the_money():
    u = _unit("debit", "call", 50, 51, 0.30, EXP)                  # worth about 1.00, paid 0.30: gain 0.70 of a 0.70 most
    out = rule.exit_decisions({"k": u}, {"SPY": _bars_at(100)}, DAYS[T], DAYS, P["D"])
    assert [(e.unit, e.reason) for e in out] == [("k", "target")] and out[0].pnl_per_share > 0.34


def test_debit_exits_at_the_stop_when_worthless():
    u = _unit("debit", "call", 150, 151, 0.50, EXP)                # worth about 0, paid 0.50: lost the whole 0.50 (stop at 0.25)
    out = rule.exit_decisions({"k": u}, {"SPY": _bars_at(100)}, DAYS[T - 5], DAYS, P["D"])
    assert [(e.reason) for e in out] == ["stop"] and out[0].pnl_per_share < -0.25


def test_credit_exits_at_the_target_when_far_out_of_the_money():
    u = _unit("credit", "put", 49, 50, 0.40, EXP)                  # sold 50 put, bought 49 put; both worthless at spot 100
    out = rule.exit_decisions({"k": u}, {"SPY": _bars_at(100)}, DAYS[T - 5], DAYS, P["C"])
    assert [e.reason for e in out] == ["target"] and out[0].pnl_per_share == pytest.approx(0.40, abs=1e-6)


def test_credit_exits_at_the_stop_when_in_the_money():
    u = _unit("credit", "put", 149, 150, 0.40, EXP)                # both deep in the money: costs about 1.00 to close
    out = rule.exit_decisions({"k": u}, {"SPY": _bars_at(100)}, DAYS[T - 5], DAYS, P["C"])
    assert [e.reason for e in out] == ["stop"] and out[0].pnl_per_share < -0.30


def test_nothing_fires_in_between_until_five_sessions_remain():
    spot = 100
    bars = _bars_at(spot)
    vol = opt.premium_vol(opt.realised_vol([b.close for b in bars[:T]], 60), 0.01425, "add")
    lm = rule.model_mid("call", spot, 100, DAYS[T - 1], EXP, vol)
    sm = rule.model_mid("call", spot, 101, DAYS[T - 1], EXP, vol)
    u = _unit("debit", "call", 100, 101, lm - sm, EXP)             # entered at today's model value: pnl 0
    assert rule.exit_decisions({"k": u}, {"SPY": bars}, DAYS[T - 1], DAYS, P["D"]) == []       # 6 sessions left
    out = rule.exit_decisions({"k": u}, {"SPY": bars}, DAYS[T], DAYS, P["D"])                    # 5 left
    assert [e.reason for e in out] == ["time"]


def test_stop_beats_target_beats_time_and_units_come_in_key_order():
    units = {"b": _unit("debit", "call", 50, 51, 0.30, EXP), "a": _unit("debit", "call", 150, 151, 0.50, EXP)}
    out = rule.exit_decisions(units, {"SPY": _bars_at(100)}, DAYS[T], DAYS, P["D"])
    assert [(e.unit, e.reason) for e in out] == [("a", "stop"), ("b", "target")]      # at 5 sessions left, still not "time"


def test_no_open_units_no_exits():
    assert rule.exit_decisions({}, {"SPY": _bars_at(100)}, DAYS[T], DAYS, P["D"]) == []

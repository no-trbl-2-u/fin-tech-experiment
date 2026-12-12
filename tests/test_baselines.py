"""The fixed list of published baselines (plan/15, chunks 15.1 and 15.3). Made-up bars only: no network, no real data."""
import dataclasses
import inspect
import json
import os
from datetime import date

import pytest

from engine import baselines as bl
from engine import paper_rules
from engine.strategies import BuyAndHold, Context, DualMomentum, TrendSMA, TrendSMADaily, VolTarget

from synth import make_bars, weekdays

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPEC = os.path.join(ROOT, "docs", "specs", "strategies.md")
START = date(2026, 12, 3)                       # the forward simulation's first scored day (a Thursday)

IDS = ("spy-trend", "spy-vol-target", "dual-momentum", "btc-trend")
# The published figures, written out here as well as in the spec: changing one means changing
# the code, the spec and this test, never a file the daily loop edits.
PINNED = {"spy-trend": {"months": 10},
          "spy-vol-target": {"target": 0.15, "lookback": 21, "step": 0.25, "max_weight": 1.0},
          "dual-momentum": {"months": 12},
          "btc-trend": {"days": 200}}


def by_id():
    return {b.id: b for b in bl.BASELINES}


def spec_rows():
    """The 'fixed list' table of docs/specs/strategies.md: {id: {column: text}} (backticks stripped)."""
    rows, head = {}, None
    for line in open(SPEC, encoding="utf-8").read().splitlines():
        cells = [c.strip().strip("`") for c in line.strip().strip("|").split("|")]
        if cells and cells[0] == "id" and "parameters" in cells:
            head = cells
        elif head and cells and cells[0] in IDS:
            rows[cells[0]] = dict(zip(head, cells))
    return rows


def test_the_list_is_four_fixed_entries_in_a_fixed_order():
    assert isinstance(bl.BASELINES, tuple)
    assert tuple(b.id for b in bl.BASELINES) == IDS
    assert [b.built for b in bl.BASELINES] == [True, True, True, True]


def test_each_built_baseline_has_its_published_parameters():
    assert tuple(PINNED) == IDS
    for i, want in PINNED.items():
        assert dict(by_id()[i].parameters) == want


def test_symbols_and_asset_classes():
    b = by_id()
    assert b["spy-trend"].symbols == ("SPY",) and b["spy-vol-target"].symbols == ("SPY",)
    assert b["dual-momentum"].symbols == ("SPY", "QQQ", "IWM", "IEF")
    assert b["btc-trend"].symbols == ("BTC/USD",) and b["btc-trend"].asset_class == "crypto"
    assert all(x.asset_class == "us_equity" for i, x in b.items() if i != "btc-trend")
    from engine import governor
    assert not any(s.upper() in governor.ALWAYS_BLOCKED for x in bl.BASELINES for s in x.symbols)


def test_the_spec_table_and_the_code_say_the_same_thing():
    rows = spec_rows()
    assert tuple(rows) == IDS, "docs/specs/strategies.md must list the four baselines in the code's order"
    for b in bl.BASELINES:
        r = rows[b.id]
        assert json.loads(r["parameters"]) == dict(b.parameters), b.id
        assert r["label"] == b.label
        assert [s.strip() for s in r["symbols"].split(",")] == list(b.symbols)
        assert r["asset class"] == b.asset_class
        assert r["built"] == ("yes" if b.built else "no")


def test_build_returns_the_strategy_with_the_pinned_parameters():
    t = bl.build("spy-trend")
    assert type(t) is TrendSMA and t.symbol == "SPY" and t.months == 10
    v = bl.build("spy-vol-target")
    assert type(v) is VolTarget and type(v.inner) is BuyAndHold and v.symbol == "SPY"
    assert (v.target, v.lookback, v.step) == (0.15, 21, 0.25)
    d = bl.build("dual-momentum")
    assert type(d) is DualMomentum and (d.risky, d.out, d.months) == (("SPY", "QQQ", "IWM"), "IEF", 12)
    assert not hasattr(d, "symbol")                                 # never wrapped in VolTarget or Rotate
    t = bl.build("btc-trend")
    assert type(t) is TrendSMADaily and (t.symbol, t.days) == ("BTC/USD", 200)


def test_an_id_whose_strategy_has_not_shipped_is_not_built(monkeypatch):
    """All four have shipped; an entry marked not built is still refused, by build and by history_gap."""
    later = dataclasses.replace(by_id()["btc-trend"], id="later", built=False)
    monkeypatch.setattr(bl, "BASELINES", bl.BASELINES + (later,))
    with pytest.raises(bl.NotBuilt):
        bl.build("later")
    with pytest.raises(bl.NotBuilt):
        bl.history_gap("later", (), START)
    assert type(bl.build("btc-trend")) is TrendSMADaily


@pytest.mark.parametrize("i", ["spy", "SPY-TREND", "", None, "spy-trend "])
def test_an_unknown_id_is_refused(i):
    with pytest.raises(KeyError) as e:
        bl.build(i)
    assert not isinstance(e.value, bl.NotBuilt)


def test_an_entry_cannot_be_changed_in_place():
    b = by_id()["spy-trend"]
    with pytest.raises(dataclasses.FrozenInstanceError):
        b.label = "other"
    with pytest.raises(TypeError):
        b.parameters["months"] = 6
    with pytest.raises(TypeError):
        bl.BASELINES[0] = b
    assert bl.build("spy-trend").months == 10


def test_the_list_is_read_from_no_file():
    src = inspect.getsource(bl)
    for word in ("yaml", "open(", "json", "environ", "Path("):
        assert word not in src, f"engine/baselines.py must not read anything: found {word!r}"


def test_a_baseline_is_not_a_paper_rule():
    """The daily loop cannot pick one as its own rule by id, nor mark a rule as one."""
    assert "baseline" not in paper_rules.KEYS
    assert not {b.id for b in bl.BASELINES} & set(paper_rules.STRATEGIES)


def test_the_volatility_target_never_holds_more_than_full_weight():
    ds = weekdays(date(2026, 6, 1), 60)
    bars = make_bars(ds, [100 + 0.01 * i for i in range(60)])       # almost no volatility: raw scale far above 1
    w = bl.build("spy-vol-target").target_weights(bars, Context(bars[-1].known_at, False, True))
    assert w == {"SPY": 1.0}


# ---- history_gap: does a symbol's file reach back far enough for the first forward day? ----------

def spy(dates):
    return make_bars(dates, [100.0 + i for i in range(len(dates))])


def month_ends(first_year, first_month, n):
    """One bar on the 28th of n months in a row."""
    return [date(first_year + (first_month - 1 + k) // 12, (first_month - 1 + k) % 12 + 1, 28) for k in range(n)]


def test_trend_needs_ten_months_before_the_month_of_the_first_forward_day():
    ten = month_ends(2026, 2, 10)                                   # Feb to Nov 2026
    assert bl.history_gap("spy-trend", spy(ten), START) is None
    gap = bl.history_gap("spy-trend", spy(ten[1:]), START)
    assert gap and "9" in gap and "10" in gap
    # bars of the running month (December) do not count as a completed month
    assert bl.history_gap("spy-trend", spy(ten[1:] + [date(2026, 12, 1), date(2026, 12, 2)]), START)
    assert bl.history_gap("spy-trend", (), START)


def test_volatility_target_needs_22_closes_in_weeks_before_the_first_forward_week():
    before = [d for d in weekdays(date(2026, 9, 1), 120) if d < date(2026, 11, 30)]   # ends Fri 2026-11-27
    assert bl.history_gap("spy-vol-target", spy(before[-22:]), START) is None
    gap = bl.history_gap("spy-vol-target", spy(before[-21:]), START)
    assert gap and "21" in gap and "22" in gap
    # sessions of the first forward week itself (Mon 30 Nov to Wed 2 Dec) are a running week
    running = [date(2026, 11, 30), date(2026, 12, 1), date(2026, 12, 2)]
    assert bl.history_gap("spy-vol-target", spy(before[-21:] + running), START)


def test_history_gap_ignores_other_symbols_and_refuses_unknown_ids():
    qqq = make_bars(month_ends(2026, 2, 10), [100.0] * 10, symbol="QQQ")
    assert bl.history_gap("spy-trend", qqq, START)
    with pytest.raises(KeyError):
        bl.history_gap("spy", (), START)


def four(months, drop=()):
    """One bar on the 28th of each of `months` for SPY, QQQ, IWM and IEF, less the (symbol, date) pairs in `drop`."""
    out = []
    for sym in ("SPY", "QQQ", "IWM", "IEF"):
        ds = [d for d in months if (sym, d) not in drop]
        out += make_bars(ds, [100.0 + i for i in range(len(ds))], symbol=sym)
    return tuple(out)


def test_dual_momentum_needs_both_ends_of_the_look_back_for_each_risky_symbol_and_the_out_symbol_now():
    thirteen = month_ends(2025, 11, 13)                             # Nov 2025 to Nov 2026
    first, last = thirteen[0], thirteen[-1]
    assert bl.history_gap("dual-momentum", four(thirteen), START) is None
    # the two ends are enough: a gap between them does not matter to the rule
    assert bl.history_gap("dual-momentum", four([first, last]), START) is None
    for sym in ("SPY", "QQQ", "IWM"):
        gap = bl.history_gap("dual-momentum", four(thirteen, drop={(sym, first)}), START)
        assert gap and gap.startswith(f"{sym}: bars too short") and "2025-11" in gap
        gap = bl.history_gap("dual-momentum", four(thirteen, drop={(sym, last)}), START)
        assert gap and gap.startswith(f"{sym}: bars too short") and "2026-11" in gap
    # the out symbol needs a bar in the latest completed month only
    assert bl.history_gap("dual-momentum", four(thirteen, drop={("IEF", first)}), START) is None
    gap = bl.history_gap("dual-momentum", four(thirteen, drop={("IEF", last)}), START)
    assert gap and gap.startswith("IEF: bars too short") and "2026-11" in gap
    # twelve months of bars are one short; bars of the running month (December) stand in for nothing
    assert bl.history_gap("dual-momentum", four(thirteen[1:]), START)
    assert bl.history_gap("dual-momentum", four(thirteen[1:] + [date(2026, 12, 1), date(2026, 12, 2)]), START)
    assert bl.history_gap("dual-momentum", (), START)


def test_dual_momentum_with_no_gap_has_a_signal_on_the_first_forward_day():
    """What history_gap calls enough is enough for the rule itself to hold something, not sit in cash."""
    thirteen = month_ends(2025, 11, 13)
    bars = tuple(sorted(four(thirteen + [date(2026, 12, 1), date(2026, 12, 2), START]), key=lambda b: (b.date, b.symbol)))
    w = bl.build("dual-momentum").target_weights(bars, Context(bars[-1].known_at, False))
    assert sum(w.values()) == 1.0
    short = tuple(b for b in bars if b.date != thirteen[0])
    assert bl.history_gap("dual-momentum", short, START)
    assert sum(bl.build("dual-momentum").target_weights(short, Context(short[-1].known_at, False)).values()) == 0.0


def btc(n, last=date(2026, 12, 2)):
    """n daily bars of BTC/USD ending on `last`, every calendar day."""
    from datetime import timedelta
    ds = [last - timedelta(days=n - 1 - i) for i in range(n)]
    return make_bars(ds, [100.0 + i for i in range(n)], symbol="BTC/USD")


def test_bitcoin_trend_needs_200_daily_closes_before_the_first_forward_day():
    assert bl.history_gap("btc-trend", btc(200), START) is None
    gap = bl.history_gap("btc-trend", btc(199), START)
    assert gap and gap.startswith("BTC/USD: bars too short") and "199" in gap and "200" in gap
    # a bar on the first forward day or after it is not one before it
    assert bl.history_gap("btc-trend", btc(205, last=date(2026, 12, 8)), START)
    assert bl.history_gap("btc-trend", (), START)
    assert bl.history_gap("btc-trend", make_bars([b.date for b in btc(200)], [1.0] * 200, symbol="ETH/USD"), START)

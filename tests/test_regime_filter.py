"""The regime-tag signal, paper type `regime` (plan/19, chunk 19.2; engine.strategies.RegimeFilter).

Made-up bars only: no network, no data file.
"""
import datetime as dt
from datetime import date, datetime, timezone

import pytest

from engine import loop_log as ll
from engine import paper_rules as pr
from engine import regime, trials
from engine.backtest import run
from engine.broker import SimBroker
from engine.strategies import Context, RegimeFilter, VolTarget
from tests.helpers import costs, relaxed_limits
from tests.synth import make_bars, weekdays

NOW = datetime(2030, 1, 1, tzinfo=timezone.utc)
CTX = Context(NOW, False)
META = {"set_on": dt.date(2026, 12, 4), "reason": "x"}


def closes_with_regimes():
    """Calm rise, a volatile rise, a volatile fall, a calm fall, then a calm rise: every tag shows up."""
    px, out = 100.0, []
    for i in range(190):
        if i < 50:
            px *= 1.002 + (0.001 if i % 2 else -0.001)
        elif i < 80:
            px *= 1.006 + (0.03 if i % 2 else -0.03)
        elif i < 90:
            px *= 0.995 + (0.03 if i % 2 else -0.03)
        elif i < 120:
            px *= 0.998 + (0.001 if i % 2 else -0.001)
        else:
            px *= 1.003 + (0.001 if i % 2 else -0.001)
        out.append(px)
    return out


def bars(closes=None, symbol="QQQ", start=date(2023, 1, 2)):
    closes = closes or closes_with_regimes()
    return make_bars(weekdays(start, len(closes)), closes, symbol=symbol)


# ---- the tag ------------------------------------------------------------------------------------

def test_the_tag_equals_engine_regime_tags_on_the_whole_series_at_every_day():
    b = bars()
    full = regime.tags([[x.date, x.close] for x in b])
    f = RegimeFilter("QQQ", ["up-calm"])
    assert [f.tag(b[:i + 1]) for i in range(len(b))] == [t for _, t in full]
    assert {t for _, t in full} == set(regime.REGIMES) | {regime.UNKNOWN}   # the series shows every tag


def test_warm_up_is_unknown_and_cash_even_when_unknown_would_be_any_set():
    b = bars()
    every = RegimeFilter("QQQ", list(regime.REGIMES))
    for i in range(RegimeFilter.NEED - 1):
        assert every.tag(b[:i + 1]) == regime.UNKNOWN
        assert every.target_weights(b[:i + 1], CTX) == {"QQQ": 0.0}
    assert every.target_weights(b[:RegimeFilter.NEED], CTX) == {"QQQ": 1.0}


def test_holds_only_while_the_tag_is_in_the_set():
    b = bars()
    full = regime.tags([[x.date, x.close] for x in b])
    for want in (("up-calm",), ("down-volatile",), ("up-calm", "down-calm")):
        f = RegimeFilter("QQQ", list(want))
        for i in range(len(b)):
            assert f.target_weights(b[:i + 1], CTX) == {"QQQ": 1.0 if full[i][1] in want else 0.0}


def test_reads_only_its_own_symbol():
    b = bars()
    other = bars([200.0 * (0.97 if i % 2 else 1.03) for i in range(190)], symbol="SPY")
    mixed = sorted(b + other, key=lambda x: (x.date, x.symbol))
    f = RegimeFilter("QQQ", ["up-calm"])
    assert f.tag(mixed) == f.tag(b)


@pytest.mark.parametrize("bad", [[], (), ["sideways"], "up-calm", None, ["up-calm", 3]])
def test_the_class_refuses_a_bad_set(bad):
    with pytest.raises(ValueError):
        RegimeFilter("QQQ", bad)


# ---- no look-ahead ------------------------------------------------------------------------------

class _Ledger:
    def __init__(self):
        self.rows = []

    def append(self, kind, payload):
        self.rows.append((kind, payload))


def _held(b, end):
    """Fills and the end-of-day equity of a regime {up-calm} rule run to `end`."""
    led = _Ledger()
    broker = SimBroker(10_000.0, relaxed_limits(), costs(), led)
    curve = run(RegimeFilter("QQQ", ["up-calm"]), b, broker, led, b[0].date, end)
    return [p for k, p in led.rows if k == "fill"], broker.positions(), curve


def test_a_price_on_day_t_cannot_change_the_position_held_on_day_t():
    base = closes_with_regimes()
    full = regime.tags([[x.date, x.close] for x in bars(base)])
    t = next(i for i in range(30, len(base)) if full[i - 1][1] == "up-calm")     # held going into day t
    spiked = list(base)
    spiked[t] = base[t] * 0.5                                                   # a crash at day t's close
    a, b = bars(base), bars(spiked)
    f = RegimeFilter("QQQ", ["up-calm"])
    assert f.target_weights(a[:t], CTX) == f.target_weights(b[:t], CTX) == {"QQQ": 1.0}   # decided at t-1
    assert f.target_weights(b[:t + 1], CTX) == {"QQQ": 0.0}                    # the crash shows only from t's close
    fa, pa, ca = _held(a, a[t].date)
    fb, pb, cb = _held(b, b[t].date)
    assert fa == fb and pa == pb                                                # same shares through day t
    assert [p.equity for p in ca[:-1]] == [p.equity for p in cb[:-1]]           # only day t's mark differs
    assert pa.get("QQQ", 0) > 0
    # the spike does move the position from day t+1: the test can see a change when there is one
    fa2, _, _ = _held(a, a[t + 1].date)
    fb2, _, _ = _held(b, b[t + 1].date)
    assert fa2 != fb2


# ---- the paper type ---------------------------------------------------------------------------------

def test_check_build_and_label_a_regime_rule():
    r = {"symbol": "QQQ", "strategy": "regime", "regimes": ["up-volatile", "up-calm"], **META}
    assert pr.check(r) is r
    s = pr.build(r)
    assert isinstance(s, RegimeFilter) and s.symbol == "QQQ" and s.regimes == ("up-calm", "up-volatile")
    v = pr.build({**r, "vol_target": 0.15})
    assert isinstance(v, VolTarget) and isinstance(v.inner, RegimeFilter)
    assert pr.label(r) == "QQQ regime up-calm+up-volatile"
    assert pr.label({**r, "vol_target": 0.15}) == "QQQ regime up-calm+up-volatile + vol target 15%"


@pytest.mark.parametrize("bad", [None, [], ["up-calm", "up-calm"], ["sideways"], "up-calm", [1], ["UP-CALM"],
                                 [["up-calm"]]])
def test_check_refuses_a_bad_regimes(bad):
    r = {"symbol": "QQQ", "strategy": "regime", **META}
    if bad is not None:
        r["regimes"] = bad
    with pytest.raises(pr.RulesError, match="regimes"):
        pr.check(r)
    with pytest.raises(pr.RulesError, match="regimes"):
        pr.label(r)
    with pytest.raises(pr.RulesError, match="regimes"):
        pr.build(r)
    # a bad value is refused on any type, as months and weeks are
    if bad is not None:
        with pytest.raises(pr.RulesError, match="regimes"):
            pr.check({**BASE_HOLD, "regimes": bad})


BASE_HOLD = {"symbol": "QQQ", "strategy": "buyhold", **META}


def test_keys_are_stable_whatever_the_order_and_differ_by_set():
    a = {"symbol": "SPY", "strategy": "regime", "regimes": ["up-calm", "down-calm"]}
    b = {"regimes": ("down-calm", "up-calm"), "strategy": "regime", "symbol": "SPY"}
    c = {"symbol": "SPY", "strategy": "regime", "regimes": ["up-calm"]}
    assert ll.rule_key(a) == ll.rule_key(b) == "SPY regime down-calm+up-calm"
    assert trials.distinct_key(a) == trials.distinct_key(b) != trials.distinct_key(c)
    assert ll.rule_key({**a, "vol_target": 0.15}) == "SPY regime down-calm+up-calm + vol target 0.15"
    # a regimes key on another type is not read: it does not change that rule's key
    assert ll.rule_key({**BASE_HOLD, "regimes": ["up-calm"]}) == ll.rule_key(BASE_HOLD) == "QQQ hold"


def test_a_rules_file_with_a_regime_rule_loads(tmp_path):
    p = tmp_path / "paper_rules.yaml"
    p.write_text("symbol: SPY\nstrategy: regime\nregimes: [up-calm, up-volatile]\nset_on: 2026-12-07\nreason: x\n",
                 encoding="utf-8")
    r = pr.load(p)
    assert pr.label(r) == "SPY regime up-calm+up-volatile" and isinstance(pr.build(r), RegimeFilter)

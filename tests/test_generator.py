"""The rule generator (plan/19, chunk 19.1; engine/generator.py). Made-up bars only: no network, no data file."""
from datetime import date, timedelta

import pytest

from engine import generator as g
from engine import holdout, paper_rules, trials
from tests.helpers import costs, relaxed_limits
from tests.synth import make_bars, weekdays

LEADER = {"symbol": "QQQ", "strategy": "buyhold", "vol_target": 0.15}


def bars(symbol="QQQ", start=date(2023, 1, 2), n=300, drift=0.001, wobble=0.01):
    ds = weekdays(start, n)
    px, closes = 100.0, []
    for i in range(n):
        px *= 1 + drift + (wobble if i % 2 else -wobble)
        closes.append(px)
    return make_bars(ds, closes, symbol=symbol)


# ---- neighbours ---------------------------------------------------------------------------------

def test_neighbours_of_the_leader_step_one_dial():
    got = g.neighbours(LEADER)
    assert got == [{"symbol": "QQQ", "strategy": "buyhold"},
                   {"symbol": "QQQ", "strategy": "buyhold", "vol_target": 0.1},
                   {"symbol": "QQQ", "strategy": "buyhold", "vol_target": 0.2},
                   {"symbol": "SPY", "strategy": "buyhold", "vol_target": 0.15}]


def test_neighbours_step_months_weeks_and_switch_vol_target_on():
    assert g.neighbours({"symbol": "SPY", "strategy": "trend", "months": 2}) == [
        {"symbol": "SPY", "strategy": "trend", "months": 1},
        {"symbol": "SPY", "strategy": "trend", "months": 3},
        {"symbol": "SPY", "strategy": "trend", "months": 5},
        {"symbol": "SPY", "strategy": "trend", "months": 2, "vol_target": 0.15},
        {"symbol": "QQQ", "strategy": "trend", "months": 2}]
    weekly = g.neighbours({"symbol": "QQQ", "strategy": "trend_weekly", "weeks": 26})
    assert [r.get("weeks") for r in weekly[:4]] == [13, 22, 30, 39]
    # a missing months steps from the type's default (tsmom 12)
    assert {r.get("months") for r in g.neighbours({"symbol": "SPY", "strategy": "tsmom"})} >= {9, 11, 13, 15}


def test_neighbours_stay_inside_the_allowed_values():
    for leader in ({"symbol": "QQQ", "strategy": "trend", "months": 24},
                   {"symbol": "SPY", "strategy": "trend_weekly", "weeks": 104, "vol_target": 2},
                   {"symbol": "SPY", "strategy": "tsmom", "months": 1, "vol_target": 0.05},
                   {"symbol": "IWM", "strategy": "buyhold"}):
        for r in g.neighbours(leader):
            paper_rules.check({**r, "set_on": date(2026, 12, 7), "reason": "-"})
            assert g.key(r) != g.key(leader)
    assert all(r["symbol"] == "IWM" for r in g.neighbours({"symbol": "IWM", "strategy": "buyhold"}))
    assert not any(r.get("vol_target") == 0 for r in
                   g.neighbours({"symbol": "SPY", "strategy": "buyhold", "vol_target": 0.05}))


def test_neighbours_take_a_full_rules_file_and_refuse_a_bad_rule():
    full = {**LEADER, "set_on": date(2026, 12, 4), "set_by": "claude", "reason": "x"}
    assert g.neighbours(full) == g.neighbours(LEADER)
    with pytest.raises(g.GeneratorError):
        g.neighbours({"symbol": "QQQ", "strategy": "nope"})


# ---- dedupe and the cap ---------------------------------------------------------------------------

def test_fresh_drops_rules_already_known_whatever_the_spelling():
    cands = [{"symbol": "QQQ", "strategy": "buyhold"},
             {"strategy": "buyhold", "symbol": "SPY", "vol_target": 0.150}]
    generated = [{"symbol": "QQQ", "strategy": "buyhold", "vol_target": 0.10}]
    got = g.fresh(g.neighbours(LEADER), cands, generated, [])
    assert got == [{"symbol": "QQQ", "strategy": "buyhold", "vol_target": 0.2}]


def test_remaining_counts_the_days_log_lines():
    log = [{"date": "2026-12-06"}] * 3 + [{"date": "2026-12-07"}] * 2
    assert g.remaining(log, "2026-12-07") == 1
    assert g.remaining(log, "2026-12-08") == 3
    assert g.remaining(log + [{"date": "2026-12-07"}] * 5, "2026-12-07") == 0


# ---- scoring and ranking ---------------------------------------------------------------------------

def test_score_runs_the_rule_through_the_backtester_on_the_tuning_window():
    b = bars()
    s = g.score(LEADER, b, relaxed_limits(), costs(), start=date(2023, 3, 1))
    assert s["key"] == trials.distinct_key(LEADER)
    assert s["window"]["start"] >= "2023-03-01"
    assert s["window"]["end"] == b[-1].date.isoformat()
    assert s["metrics"]["fills"] > 0 and s["metrics"]["sharpe"] is not None
    assert s["returns"] and all(d <= s["window"]["end"] for d, _ in s["returns"])


def test_a4_score_stops_at_a_given_end_before_the_last_bar():
    b = bars()
    s = g.score(LEADER, b, relaxed_limits(), costs(), start=date(2023, 3, 1), end=date(2023, 12, 1))
    assert s["window"]["end"] == "2023-12-01"
    assert all(d <= "2023-12-01" for d, _ in s["returns"])


def test_rank_by_sharpe_then_return_then_key():
    def sc(k, sh, tr):
        return {"key": k, "metrics": {"sharpe": sh, "total_return": tr}}
    out = g.rank([sc("a", None, 9), sc("b", 1.0, 0.1), sc("c", 2.0, 0.1), sc("d", 1.0, 0.2), sc("e", 1.0, 0.2)])
    assert [s["key"] for s in out] == ["c", "d", "e", "b", "a"]
    assert [s["key"] for s in g.pick(out, 2)] == ["c", "d"]
    assert g.pick(out, 0) == []


def test_trial_line_is_a_registry_line():
    s = g.score(LEADER, bars(), relaxed_limits(), costs(), start="2023-03-01")
    line = g.trial_line(s, "2026-12-07", costs=costs())
    assert trials.check(line) is line
    assert line["source"] == "loop" and line["run"] == g.RUN and line["recorded"] == "2026-12-07"
    assert line["gate"]["metric"] == "sharpe" and line["window"] == s["window"]


# ---- A3: the holdout ----------------------------------------------------------------------------

def test_a3_a_holdout_bar_raises():
    inside = bars(start=date(2024, 6, 3), n=200)          # runs past 2024-12-02 into the holdout
    assert any(holdout.in_holdout(b.date) for b in inside)
    with pytest.raises(holdout.HoldoutError, match="holdout"):
        g.score(LEADER, inside, relaxed_limits(), costs(), start=date(2024, 6, 10))
    with pytest.raises(holdout.HoldoutError):
        g.check_bars(inside)
    later = bars(start=date(2026, 12, 3), n=10)           # forward bars are not tuning bars either
    with pytest.raises(holdout.HoldoutError):
        g.check_bars(later)


def test_a3_the_scoring_window_ends_on_or_before_the_tuning_end():
    b = holdout.clamp(bars(start=date(2024, 3, 1), n=300))
    assert b[-1].date <= holdout.TUNING_END
    s = g.score(LEADER, b, relaxed_limits(), costs(), start=date(2024, 4, 1))
    assert date.fromisoformat(s["window"]["end"]) <= holdout.TUNING_END
    assert s["window"]["end"] == holdout.TUNING_END.isoformat() or \
        date.fromisoformat(s["window"]["end"]) + timedelta(days=4) > holdout.TUNING_END
    assert all(date.fromisoformat(d) <= holdout.TUNING_END for d, _ in s["returns"])


# ---- 19.2: regime-tag signals ---------------------------------------------------------------------

def test_regime_signals_on_the_leaders_symbol_checked_and_keyed():
    got = g.regime_signals(LEADER)
    assert [g.key(r) for r in got] == ["QQQ regime up-calm", "QQQ regime up-calm+up-volatile",
                                       "QQQ regime down-calm+up-calm", "QQQ regime down-calm+up-calm+up-volatile"]
    for r in got:
        assert r["symbol"] == "QQQ" and r["strategy"] == "regime" and "vol_target" not in r
        assert r["regimes"] == sorted(r["regimes"]) and g.checked(r) == r
    assert {r["symbol"] for r in g.regime_signals({"symbol": "IWM", "strategy": "trend", "months": 6})} == {"IWM"}


def test_proposals_are_one_pool_of_neighbours_then_regime_signals_without_the_leader():
    assert g.proposals(LEADER) == g.neighbours(LEADER) + g.regime_signals(LEADER)
    lead = {"symbol": "SPY", "strategy": "regime", "regimes": ["up-calm"]}
    keys = [g.key(r) for r in g.proposals(lead)]
    assert g.key(lead) not in keys and len(keys) == len(set(keys))


def test_neighbours_of_a_regime_leader_add_or_take_one_tag():
    lead = {"symbol": "SPY", "strategy": "regime", "regimes": ["up-volatile", "up-calm"]}
    sets = [tuple(r["regimes"]) for r in g.neighbours(lead) if r.get("vol_target") is None and r["symbol"] == "SPY"]
    assert sets == [("up-volatile",), ("up-calm",), ("down-calm", "up-calm", "up-volatile"),
                    ("down-volatile", "up-calm", "up-volatile")]
    one = g.neighbours({"symbol": "SPY", "strategy": "regime", "regimes": ["up-calm"]})
    assert all(r["regimes"] and len(r["regimes"]) < 4 for r in one)          # never none, never all four
    assert {"symbol": "QQQ", "strategy": "regime", "regimes": ["up-calm"]} in one


def test_fresh_drops_a_known_regime_rule_whatever_the_order_of_its_tags():
    known = [{"strategy": "regime", "regimes": ["up-volatile", "up-calm"], "symbol": "QQQ"}]
    got = g.fresh(g.regime_signals(LEADER), known)
    assert "QQQ regime up-calm+up-volatile" not in [g.key(r) for r in got] and len(got) == 3


def test_a_regime_signal_scores_on_the_tuning_window_and_is_a_registry_line():
    r = g.regime_signals(LEADER)[1]
    s = g.score(r, bars(), relaxed_limits(), costs(), start=date(2023, 3, 1))
    assert s["key"] == "QQQ regime up-calm+up-volatile" and s["metrics"]["fills"] > 0
    line = g.trial_line(s, "2026-12-07", costs=costs())
    assert trials.check(line) is line and line["rule"] == r


def test_a3_a_regime_signal_refuses_a_holdout_bar_and_ends_by_the_tuning_end():
    r = g.regime_signals(LEADER)[0]
    with pytest.raises(holdout.HoldoutError):
        g.score(r, bars(start=date(2024, 6, 3), n=200), relaxed_limits(), costs(), start=date(2024, 6, 10))
    s = g.score(r, holdout.clamp(bars(start=date(2024, 3, 1), n=300)), relaxed_limits(), costs(),
                start=date(2024, 4, 1))
    assert date.fromisoformat(s["window"]["end"]) <= holdout.TUNING_END
    assert all(date.fromisoformat(d) <= holdout.TUNING_END for d, _ in s["returns"])


def test_the_cap_counts_neighbours_and_regime_signals_together():
    def sc(k, sh):
        return {"key": k, "metrics": {"sharpe": sh, "total_return": 0.1}}
    pool = [sc("QQQ hold", 1.0), sc("QQQ regime up-calm", 3.0), sc("QQQ hold + vol target 0.2", 2.0),
            sc("QQQ regime down-calm+up-calm", 0.5)]
    room = g.remaining([{"date": "2026-12-07"}], "2026-12-07")
    assert room == 2 and [s["key"] for s in g.pick(pool, room)] == ["QQQ regime up-calm", "QQQ hold + vol target 0.2"]


LEADERS = [
    {"symbol": "QQQ", "strategy": "buyhold"},
    {"symbol": "QQQ", "strategy": "trend", "months": 10},
    {"symbol": "QQQ", "strategy": "trend"},
    {"symbol": "QQQ", "strategy": "tsmom", "months": 12, "vol_target": 0.15},
    {"symbol": "QQQ", "strategy": "trend_weekly", "weeks": 40},
    {"symbol": "QQQ", "strategy": "regime", "regimes": ["up-calm", "up-volatile"], "vol_target": 0.15},
]


@pytest.mark.parametrize("leader", LEADERS, ids=lambda r: r["strategy"])
def test_a8_every_rule_proposed_for_a_leader_passes_the_strict_check(leader):
    props = g.proposals(leader)
    assert props
    for r in props:
        paper_rules.check({**r, "set_on": date(2026, 1, 1), "reason": "-"})     # refuses a key its strategy does not read


# ---- 32.7 (A8): the severity 3 survivors of 32.6's run in engine/generator.py (all in sharpe()) -------------

def test_mu3_generator_41_67_69_71_84_85_86_88_99_105_112_sharpe_against_a_hand_figure():
    # values 100, 101, 103, 102, 105; simple returns 1/100, 2/101, -1/103, 3/102
    #   = 0.0100000000, 0.0198019802, -0.0097087379, 0.0294117647
    # mean 0.0123762518; sample variance (n - 1 = 3) 0.000279581161, sd 0.0167206806
    # Sharpe = mean / sd * sqrt(252) = 0.7401763 * 15.8745079 = 11.7499347149
    # Each row changes one term (mean * n, ratio + 1 or + 0, variance * (n - 1) or / n or / (n + 1), r + mean,
    # / sqrt(252), mean * sd, the product or the previous value) and moves the figure off 11.7499347.
    assert g.sharpe([100, 101, 103, 102, 105]) == pytest.approx(11.7499347149, abs=1e-8)
    # a flat curve has no spread: None
    assert g.sharpe([100, 100, 100, 100]) is None

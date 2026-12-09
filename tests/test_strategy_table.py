"""A strategy type is one entry in `engine.paper_rules.TABLE` (plan/11, chunk 11.4, acceptance A3).

Every name in the table, and a made-up type registered here, is checked, built, labelled, keyed,
scored by the forward simulation through SimBroker (so the governor sees its orders) and counted
by the decision script. Made-up bars dated after the holdout; no network.
"""
import datetime as dt
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import forward_sim as fs  # noqa: E402
import loop_decision  # noqa: E402

from engine import loop_log as ll  # noqa: E402
from engine import paper_rules as pr  # noqa: E402
from engine.strategies import VolTarget  # noqa: E402

from helpers import costs, relaxed_limits  # noqa: E402
from synth import weekdays, write_csv  # noqa: E402

MADE_UP = "made_up"
META = {"set_on": dt.date(2026, 12, 4), "reason": "x"}
NOW = dt.datetime(2027, 6, 1, tzinfo=dt.timezone.utc)
FOUR = {"buyhold", "trend", "trend_weekly", "tsmom"}
FIVE = FOUR | {"regime"}                                # plan/19, chunk 19.2
# two valid values of each type key: a type's rule is built with the first, keying compares the two
SAMPLE = {"months": (2, 5), "weeks": (2, 5), "regimes": (["up-calm"], ["down-calm", "up-volatile"])}


class AlwaysIn:
    """Made-up strategy: fully invested every day. `months` is carried only so the type reads a key."""

    def __init__(self, symbol, months):
        self.symbol, self.months = symbol, months

    def target_weights(self, bars, ctx):
        return {self.symbol: 1.0}


@pytest.fixture
def made_up_type(monkeypatch):
    monkeypatch.setitem(pr.TABLE, MADE_UP, pr.StrategyType(
        build=lambda r: AlwaysIn(r["symbol"], r.get("months", 3)),
        label=lambda r: f"made up {r.get('months', 3)}m", keys=("months",)))


def rule(name, **kw):
    return {"symbol": "QQQ", "strategy": name, **{k: SAMPLE[k][0] for k in pr.TABLE[name].keys}, **kw}


def bars_dir(tmp_path):
    ds = weekdays(fs.FORWARD_START, 80)                     # made-up bars, all after the holdout
    pre = [d for d in weekdays(dt.date(2026, 1, 2), 250) if d < fs.FORWARD_START][-120:]    # warm-up (26.4): looked back on, never scored
    for sym, k in (("SPY", 1.0), ("QQQ", 1.5)):
        write_csv(tmp_path / f"{sym}.csv", pre + ds, [100 + k * i * 0.1 for i in range(len(pre + ds))])
    return ds


def test_the_four_types_keep_their_names_keys_and_labels():
    assert pr.STRATEGIES == FIVE and FOUR <= set(pr.TABLE)
    assert pr.KEYS == {"symbol", "strategy", "months", "weeks", "regimes", "vol_target", "set_on", "set_by", "reason"}
    assert {n: pr.TABLE[n].keys for n in FIVE} == {"buyhold": (), "trend": ("months",), "tsmom": ("months",),
                                                   "trend_weekly": ("weeks",), "regime": ("regimes",)}
    got = [ll.rule_key(r) for r in (
        {"symbol": "QQQ", "strategy": "buyhold"}, {"symbol": "QQQ", "strategy": "trend"},
        {"symbol": "QQQ", "strategy": "tsmom"}, {"symbol": "QQQ", "strategy": "trend_weekly"},
        {"symbol": "SPY", "strategy": "trend", "months": 6}, {"symbol": "SPY", "strategy": "tsmom", "months": 9},
        {"symbol": "SPY", "strategy": "trend_weekly", "weeks": 26, "vol_target": 0.15})]
    assert got == ["QQQ hold", "QQQ trend 10m", "QQQ momentum 12m", "QQQ weekly 40", "SPY trend 6m",
                   "SPY momentum 9m", "SPY weekly 26 + vol target 0.15"]


def test_a_registered_type_joins_strategies_without_another_edit(made_up_type):
    assert MADE_UP in pr.STRATEGIES and MADE_UP in pr.TABLE
    assert pr.STRATEGIES == FIVE | {MADE_UP}


@pytest.mark.parametrize("bad", ["yolo", "", None, 3, ["trend"]])
def test_an_unknown_type_is_an_error_everywhere_never_another_types_rule(bad):
    r = {"symbol": "QQQ", "strategy": bad, **META}
    for f in (pr.check, pr.build, pr.label):
        with pytest.raises(pr.RulesError, match="strategy"):
            f(r)


def test_a_name_left_out_of_the_table_does_not_trade_as_another_type(monkeypatch):
    monkeypatch.delitem(pr.TABLE, "tsmom")                  # the old bare `else` built the weekly rule here
    for f in (pr.check, pr.build, pr.label):
        with pytest.raises(pr.RulesError):
            f({"symbol": "QQQ", "strategy": "tsmom", **META})


@pytest.mark.parametrize("name", sorted(pr.TABLE) + [MADE_UP])
def test_every_type_checks_builds_labels_keys_simulates_and_counts(name, tmp_path, made_up_type):
    entry, r = pr.TABLE[name], rule(name)
    assert set(entry.keys) <= pr.KEYS

    # check, build, label
    assert pr.check({**r, **META})["strategy"] == name
    s = pr.build({**r, **META})
    assert s.symbol == "QQQ" and callable(s.target_weights)
    v = pr.build({**r, **META, "vol_target": 0.15})
    assert isinstance(v, VolTarget) and type(v.inner) is type(s)
    text = pr.label(r)
    assert isinstance(text, str) and text.startswith("QQQ ") and len(text) > 4
    assert pr.label({**r, "vol_target": 0.15}) == text + " + vol target 15%"

    # rule_key: a string; a key the type reads changes it, a key it does not read makes no difference
    key = ll.rule_key(r)
    assert isinstance(key, str) and key == ll.rule_key({**r, **META})
    for k in entry.keys:
        assert ll.rule_key({**r, k: SAMPLE[k][0]}) != ll.rule_key({**r, k: SAMPLE[k][1]}), k
    for k in set(ll.RULE_KEYS) - {"symbol", "strategy", "vol_target"} - set(entry.keys):
        assert ll.rule_key({**r, k: SAMPLE[k][1]}) == key and pr.label({**r, k: SAMPLE[k][1]}) == text, k

    # the forward simulation scores it through SimBroker and the governor
    ds = bars_dir(tmp_path)
    hold = {"symbol": "QQQ", "strategy": "buyhold"}
    res = fs.simulate([(r, False), (hold, False)], tmp_path, relaxed_limits(), costs(), now=NOW)
    got, base = res["results"]
    assert res["days"] == len(ds) and got["rule"] == r and got["label"] == text
    assert len(got["curve"]) == len(ds) and got["curve"][0][0] == fs.FORWARD_START.isoformat()
    assert isinstance(got["total_return"], float) and got["refusals"] == 0 and base["fills"] == 1
    shut = fs.simulate([(r, False), (hold, False)], tmp_path, relaxed_limits(max_orders_per_day=0), costs(),
                       now=NOW)["results"]
    assert shut[0]["fills"] == 0 and shut[0]["total_return"] == 0.0
    assert shut[1]["fills"] == 0 and shut[1]["refusals"] >= 1
    if name == MADE_UP:                                     # always invested: it must match buy and hold
        for f in ("total_return", "max_drawdown", "fills", "refusals", "curve"):
            assert got[f] == base[f], f
            assert shut[0][f] == shut[1][f], f
        assert got["total_return"] > 0

    # counted: adopting it adds to the attempt count
    d = loop_decision.decide([], "2026-12-07", {"symbol": "SPY", "strategy": "buyhold"}, r, "tried a new type", res["days"], 1,
                             first_count=154)
    assert d["action"] == "changed" and d["attempt_count"] == 155
    assert ll.check(d)["rule_after"]["strategy"] == name


def test_25_17_weights_to_orders_names_the_symbol_it_has_no_price_for():
    # P4-B: a held symbol with no price is an error that names it (the paper run prices it first).
    from engine.strategies import weights_to_orders
    with pytest.raises(ValueError, match="no price for SPY"):
        weights_to_orders({"QQQ": 1.0}, {"SPY": 3.0}, 2000.0, {"QQQ": 400.0}, dt.date(2026, 12, 7))

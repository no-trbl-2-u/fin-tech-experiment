"""The trial registry (plan/18, chunk 18.1, acceptance A1; docs/specs/loop-log.md "Trial registry").

Made-up series and made-up bars only: no network, no market data, nothing in the holdout.
"""
import copy
import hashlib
import json
import os
import random
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import forward_sim  # noqa: E402
import loop_decision as ld  # noqa: E402
import run_grid as cli  # noqa: E402

from engine import loop_log, trials  # noqa: E402
from test_grid import argv as grid_argv, env  # noqa: E402,F401  (the made-up grid fixture)

QQQ_VT = {"symbol": "QQQ", "strategy": "buyhold", "vol_target": 0.15}
SPY = {"symbol": "SPY", "strategy": "buyhold"}
WEEKLY = {"symbol": "QQQ", "strategy": "trend_weekly", "weeks": 26}


def curve(n, seed, start=2000.0, days=None):
    rnd = random.Random(seed)
    days = days or [f"2026-12-{d:02d}" for d in range(3, 3 + n)]
    out, v = [], start
    for d in days:
        out.append([d, round(v, 2)])
        v *= 1 + rnd.gauss(0.0005, 0.01)
    return out


def forward(rules, n=5, start="2026-12-03"):
    res = [{"rule": r, "label": "x", "current": i == 0, "total_return": 0.01, "max_drawdown": 0.01,
            "benchmark_return": 0.0, "benchmark_max_drawdown": 0.01, "beats_return": True, "drawdown_ok": True,
            "fragile": False, "curve": curve(n, i),
            "stressed": {"cost_multiplier": 2, "total_return": 0.0, "benchmark_return": 0.0}} for i, r in enumerate(rules)]
    return {"forward_start": start, "last_date": res[0]["curve"][-1][0], "days": n, "benchmark": "SPY",
            "benchmark_series": {"symbol": "SPY", "feed": "iex", "adjustment": "all", "dividends": True},
            "results": res, "costs_used": {"half_spread_bps": 1}, "baselines": [],
            "shadow": {"label": "x", "status": "no bars", "reason": "made up"}}


def series(n, seed, base=None, noise=1.0):
    rnd = random.Random(seed)
    base = base or [0.0] * n
    return [[f"2020-{1 + i // 28:02d}-{1 + i % 28:02d}", round(b + rnd.gauss(0, 0.01) * noise, 10)]
            for i, b in enumerate(base)]


# ---- lines ----------------------------------------------------------------------------------------

def test_a_line_carries_rule_window_hash_costs_gate_and_source():
    rets = [["2026-12-04", 0.01], ["2026-12-07", -0.002]]
    d = trials.line("grid", {**QQQ_VT, "cost_multiplier": 2}, ("2016-01-04", "2024-12-02"), run="0014",
                    returns=rets, costs={"half_spread_bps": 2}, gate={"gate_pass": False}, recorded="2026-12-06")
    assert list(d) == list(trials.FIELDS)
    assert d["key"] == "QQQ hold + vol target 0.15"                  # the cost dial is not in the key
    assert d["returns_sha256"] == trials.series_hash(rets) and len(d["returns_sha256"]) == 64
    assert d["window"] == {"start": "2016-01-04", "end": "2024-12-02"}


@pytest.mark.parametrize("change, field", [
    ({"source": "guess"}, "source"), ({"window": {"start": "2024-01-02"}}, "window"),
    ({"returns_sha256": "0" * 64}, "returns_sha256"), ({"key": "QQQ hold"}, "key"),
    ({"returns": [["2026-12-04", 0.1], ["2026-12-04", 0.2]]}, "returns"), ({"extra": 1}, "extra"),
    ({"recorded": "6 Dec"}, "recorded"),
])
def test_a_bad_line_is_refused_by_field(change, field):
    d = trials.line("forward", SPY, ("2026-12-03", "2026-12-04"), recorded="2026-12-06")
    with pytest.raises(trials.TrialsError, match=f"^{field}"):
        trials.check({**d, **change})


def test_distinct_key_ignores_order_spelling_and_cost_dial_and_keeps_other_dials():
    a = trials.distinct_key({"strategy": "buyhold", "symbol": "QQQ", "vol_target": 0.150, "cost_multiplier": 3})
    assert a == trials.distinct_key(QQQ_VT)
    assert trials.distinct_key({**WEEKLY, "out": "IEF"}) != trials.distinct_key(WEEKLY)
    assert trials.distinct_key({"symbol": "BTC/USD", "strategy": "buyhold"})      # outside the paper table: still a key
    assert trials.distinct_key(None) == trials.AI_KEY


def _fw(rule, end="2026-12-05", start="2026-12-03", source="forward", run=None):
    return trials.line(source, rule, (start, end), run=run, recorded="2026-12-08")


def test_one_rule_written_two_ways_is_one_evaluation():
    """A41: 1 and 1.0, a default spelled out, key order and a note are one evaluation."""
    a = _fw({"symbol": "QQQ", "strategy": "buyhold", "vol_target": 1})
    b = _fw({"vol_target": 1.0, "strategy": "buyhold", "symbol": "QQQ", "reason": "day 2"})
    assert trials.identity(a) == trials.identity(b)
    t1 = _fw({"symbol": "QQQ", "strategy": "trend"})
    t2 = _fw({"symbol": "QQQ", "strategy": "trend", "months": 10})
    assert trials.identity(t1) == trials.identity(t2)
    assert len(trials.new_lines([], [a, b, t1, t2])) == 2
    g1 = _fw({**QQQ_VT, "cost_multiplier": 1}, source="grid", run="0099")
    g2 = _fw({**QQQ_VT, "cost_multiplier": 1.0}, source="grid", run="0099")
    assert trials.identity(g1) == trials.identity(g2)


def test_unlike_rules_stay_unlike_in_identity():
    base = {"symbol": "QQQ", "strategy": "trend"}
    ids = {trials.identity(_fw(r)) for r in (
        base, {**base, "months": 6}, {**base, "vol_target": 0.15}, {**base, "symbol": "SPY"},
        {**base, "out": "IEF"}, {**base, "cost_multiplier": 2})}
    assert len(ids) == 6
    assert trials.identity(_fw({**base, "months": 6})) != trials.identity(_fw({**base, "months": 6.5}))


def test_defaults_in_trials_match_the_paper_table():
    from engine import paper_rules
    for strat, key in (("trend", "months"), ("trend_weekly", "weeks"), ("tsmom", "months")):
        dflt = trials.DEFAULTS[strat][key]
        r = {"symbol": "QQQ", "strategy": strat, "set_on": None}
        assert paper_rules.label(r) == paper_rules.label({**r, key: dflt})


@pytest.mark.parametrize("rule", [
    {"symbol": "BTC/USD", "strategy": "trend"},
    {"symbol": "QQQ", "strategy": "rotate", "assets": ["QQQ", "IEF"], "lookback": 6, "top": 1},
])
def test_a_crypto_or_rotate_rule_has_one_key(rule):
    """A42: a reason, key order and number spelling do not change the distinct key."""
    k = trials.distinct_key(rule)
    assert trials.distinct_key({**rule, "reason": "day 2"}) == k
    assert trials.distinct_key({**rule, "reason": "other", "set_on": "2026-12-01", "set_by": "claude"}) == k
    assert trials.distinct_key(dict(reversed(list(rule.items())))) == k
    spelled = {kk: (float(v) if isinstance(v, int) and not isinstance(v, bool) else v) for kk, v in rule.items()}
    assert trials.distinct_key(spelled) == k
    assert trials.distinct_key({**rule, "cost_multiplier": 3}) == k


def test_crypto_default_written_out_is_the_same_key():
    assert trials.distinct_key({"symbol": "BTC/USD", "strategy": "trend"}) == \
        trials.distinct_key({"symbol": "BTC/USD", "strategy": "trend", "months": 10})
    assert trials.distinct_key({"symbol": "BTC/USD", "strategy": "trend", "months": 6}) != \
        trials.distinct_key({"symbol": "BTC/USD", "strategy": "trend"})


def _legacy_line(rule, source="forward", start="2026-12-03", run=None):
    """A line as written before 24.22: its key is the old spelling."""
    d = trials.line(source, {"symbol": "QQQ", "strategy": "buyhold"}, (start, "2026-12-05"), run=run,
                    recorded="2026-12-08")
    d["rule"] = rule
    d["key"] = trials._legacy_key(rule)
    return d


def test_a_registry_written_before_24_22_still_reads_with_the_same_counts(tmp_path):
    """A43: old keys (a reason in the key, an unspelled number) are accepted and counted as stored."""
    rules = [{"symbol": "BTC/USD", "strategy": "trend", "reason": "day 1"},
             {"symbol": "BTC/USD", "strategy": "trend", "reason": "day 2"},
             {"symbol": "QQQ", "strategy": "rotate", "lookback": 6.0},
             {"symbol": "QQQ", "strategy": "buyhold", "vol_target": 0.15}]
    old = [_legacy_line(r, start=f"2026-12-0{i + 1}") for i, r in enumerate(rules)]
    assert old[0]["key"] != trials.distinct_key(rules[0])                # really the old spelling
    p = tmp_path / "trials.jsonl"
    p.write_text("".join(json.dumps(d) + "\n" for d in old), encoding="utf-8")
    got = trials.read(p)
    assert got == old
    c = trials.counts(got)
    assert (c["n"], c["distinct"], c["effective"]) == (4, 4, 4)           # as stored, not recomputed
    new = trials.line("forward", rules[3], ("2026-12-09", "2026-12-10"), recorded="2026-12-09")
    assert trials.append(p, [new]) == [new]                               # a new-spelling line sits beside them
    assert len(trials.read(p)) == 5


def _line_2422(rule, key, run="0012", recorded="2026-12-07"):
    """A grid line exactly as the code between chunks 24.22 and 20.9 stored it (the real registry's lines 143-146):
    a crypto rule keyed by its canonical JSON, no series."""
    return {"recorded": recorded, "source": "grid", "run": run, "rule": rule, "key": key,
            "window": {"start": "2021-01-04", "end": "2024-12-02"}, "returns_sha256": None, "returns": None,
            "costs": None, "gate": {"total_return": 1.0}}


STORED_2422 = [
    ({"cost_multiplier": 1, "strategy": "buyhold", "symbol": "BTC/USD"}, '{"strategy":"buyhold","symbol":"BTC/USD"}'),
    ({"cost_multiplier": 1, "strategy": "trend_weekly", "symbol": "BTC/USD", "weeks": 26},
     '{"strategy":"trend_weekly","symbol":"BTC/USD","weeks":26}'),
    ({"cost_multiplier": 1, "strategy": "buyhold", "symbol": "ETH/USD"}, '{"strategy":"buyhold","symbol":"ETH/USD"}'),
    ({"cost_multiplier": 1, "strategy": "trend_weekly", "symbol": "ETH/USD", "weeks": 26},
     '{"strategy":"trend_weekly","symbol":"ETH/USD","weeks":26}'),
]


@pytest.mark.parametrize("rule,key", STORED_2422)
def test_a_line_keyed_in_the_24_22_spelling_is_accepted(rule, key):
    """The real registry holds four such lines; the append-only file is never rewritten, so check takes them."""
    d = _line_2422(rule, key)
    assert key != trials.distinct_key(rule)                               # really the old spelling
    assert trials.check(d) is d


def test_a_24_22_keyed_line_is_the_same_distinct_rule_as_one_written_today(tmp_path):
    for rule, key in STORED_2422:
        old = _line_2422(rule, key)
        new = trials.line("grid", rule, ("2021-01-04", "2024-12-02"), run="0099", recorded="2026-12-09")
        assert trials.counts([old])["distinct"] == 1
        c = trials.counts([old, new])
        assert (c["n"], c["distinct"], c["effective"]) == (2, 1, 1)       # one rule evaluated, not two
    p = tmp_path / "trials.jsonl"
    p.write_text("".join(json.dumps(_line_2422(r, k)) + "\n" for r, k in STORED_2422), encoding="utf-8")
    assert trials.counts(trials.read(p))["distinct"] == 4


def test_a_key_that_is_neither_spelling_is_refused():
    d = _fw({"symbol": "BTC/USD", "strategy": "trend"})
    with pytest.raises(trials.TrialsError, match="^key"):
        trials.check({**d, "key": "BTC trend (made up)"})


def _bt_doc(months=None, end="2024-11-29", experiment=None):
    d = {"symbol": "SPY", "strategy": "trend", "start": "2016-01-04", "end": end, "experiment": experiment,
         "metrics": {"strategy": {"total_return": 1.0}}}
    if months is not None:
        d["months"] = months
    return d


def test_a_trend_backtest_keys_on_its_lookback():
    """A44: trend 6 months and trend 10 months are two keys and two evaluations."""
    six = trials.from_backtest(_bt_doc(6), recorded="2026-12-08")[0]
    ten = trials.from_backtest(_bt_doc(10), recorded="2026-12-08")[0]
    assert six["rule"]["months"] == 6 and six["key"] != ten["key"]
    assert len(trials.new_lines([], [six, ten])) == 2
    old = trials.from_backtest(_bt_doc(), recorded="2026-12-08")[0]       # a stored file with no look-back
    assert old["key"] == ten["key"]                                       # the default, as before


def test_the_backtest_cli_result_feeds_the_registry_with_its_lookback(tmp_path):
    import run_backtest as bt
    from datetime import date
    import yaml
    from helpers import COSTS_PATH, relaxed_limits
    from synth import weekdays, write_csv
    write_csv(tmp_path / "bars.csv", weekdays(date(2019, 1, 1), 400), [100 + i * 0.1 for i in range(400)])
    (tmp_path / "limits.yaml").write_text(yaml.safe_dump(relaxed_limits()))
    keys = []
    for m in ("6", "10"):
        out = tmp_path / f"m{m}.json"
        assert bt.main(["--csv", str(tmp_path / "bars.csv"), "--strategy", "trend", "--months", m,
                        "--start", "2019-01-01", "--end", "2020-06-30", "--out", str(out),
                        "--limits", str(tmp_path / "limits.yaml"), "--costs", COSTS_PATH,
                        "--experiments-dir", str(tmp_path)]) == 0
        keys.append(trials.from_backtest(json.loads(out.read_text()), recorded="2026-12-08")[0]["key"])
    assert keys[0] != keys[1]


@pytest.mark.parametrize("source", ["grid", "backtest", "loop"])
def test_append_refuses_a_tuning_line_past_the_holdout_edge(tmp_path, source):
    """A45: a window that ends after 2024-12-02 is refused on append, whole batch, nothing written."""
    p = tmp_path / "trials.jsonl"
    ok = trials.line(source, SPY, ("2016-01-04", "2024-12-02"), run="1", recorded="2026-12-08")
    bad = trials.line(source, QQQ_VT, ("2016-01-04", "2024-12-03"), run="1", recorded="2026-12-08")
    with pytest.raises(trials.TrialsError, match="window.*2024-12-03.*2024-12-02"):
        trials.append(p, [ok, bad])
    assert not p.exists()
    assert trials.append(p, [ok]) == [ok]                                 # the edge day itself is allowed
    p.write_bytes(p.read_bytes() + (json.dumps(bad) + "\n").encode())    # stored before the check: it stays
    assert trials.append(p, [bad]) == []                                  # already counted, so not refused again


def test_a_forward_line_may_end_past_the_edge_and_a_stored_file_is_never_checked(tmp_path):
    p = tmp_path / "trials.jsonl"
    fwd = trials.line("forward", SPY, ("2026-12-03", "2026-12-08"), recorded="2026-12-08")
    assert trials.append(p, [fwd]) == [fwd]
    past = trials.line("grid", QQQ_VT, ("2016-01-04", "2025-06-02"), run="2", recorded="2026-12-08")
    p.write_bytes(p.read_bytes() + (json.dumps(past) + "\n").encode())    # written before this check existed
    assert trials.read(p)[1] == past                                      # reading applies no window check
    assert trials.counts(trials.read(p))["n"] == 2


def test_a_lock_file_stops_an_append_and_names_itself(tmp_path):
    """A46: while the lock exists, append refuses naming it and writes nothing; after release the same lines
    appended twice stay once; a stale lock is reported and never removed."""
    p = tmp_path / "log" / "trials.jsonl"
    lock = tmp_path / "log" / "trials.jsonl.lock"
    d = trials.line("forward", SPY, ("2026-12-03", "2026-12-04"), recorded="2026-12-08")
    p.parent.mkdir()
    lock.write_text("pid 1 at 2026-12-01T00:00:00Z\n")                  # left by a writer that died long ago
    with pytest.raises(trials.TrialsError, match=r"trials\.jsonl\.lock.*stale"):
        trials.append(p, [d])
    assert lock.exists() and not p.exists()                               # reported, never removed, nothing written
    assert "pid 1" in lock.read_text()
    lock.unlink()                                                         # the owner removes it
    assert trials.append(p, [d]) == [d]
    assert trials.append(p, [d]) == []
    assert len(trials.read(p)) == 1 and not lock.exists()                 # the lock is released after each append


def test_two_writers_at_once_never_double_a_line(tmp_path):
    import threading
    p = tmp_path / "trials.jsonl"
    d = trials.line("grid", QQQ_VT, ("2016-01-04", "2024-12-02"), run="0099", recorded="2026-12-08")
    in_read, go = threading.Event(), threading.Event()
    orig = trials.read

    def slow_read(path):
        r = orig(path)
        in_read.set()
        go.wait(5)
        return r

    trials.read = slow_read
    out = {}
    try:
        t = threading.Thread(target=lambda: out.update(first=trials.append(p, [d])))
        t.start()
        assert in_read.wait(5)                                            # the first writer holds the lock
        with pytest.raises(trials.TrialsError, match=r"\.lock"):
            trials.append(p, [d])                                         # the second is refused, not raced
        go.set()
        t.join(5)
    finally:
        trials.read = orig
    assert out["first"] == [d] and trials.read(p) == [d]
    assert trials.append(p, [d]) == [] and len(trials.read(p)) == 1


# ---- the file -------------------------------------------------------------------------------------

def test_append_is_append_only_and_skips_the_same_evaluation(tmp_path):
    p = tmp_path / "log" / "trials.jsonl"
    day1 = trials.from_forward(forward([QQQ_VT, SPY, WEEKLY]), recorded="2026-12-07")
    assert len(trials.append(p, day1)) == 3
    first = p.read_bytes()
    day2 = trials.from_forward(forward([QQQ_VT, SPY, WEEKLY], n=6), recorded="2026-12-08")
    assert trials.append(p, day2) == []                               # a forward test that grew a day: same trial
    assert p.read_bytes() == first
    assert trials.read(p) == day1


def test_a_pruned_candidate_stays_counted(tmp_path):
    """A1: a candidate dropped from the forward file is never taken out of N."""
    p = tmp_path / "trials.jsonl"
    trials.append(p, trials.from_forward(forward([QQQ_VT, SPY, WEEKLY])))
    before = trials.counts(trials.read(p))
    trials.append(p, trials.from_forward(forward([QQQ_VT, SPY], n=8)))     # WEEKLY pruned from candidates
    after = trials.counts(trials.read(p))
    assert after["n"] == before["n"] == 3 and after["distinct"] == 3
    assert any(d["key"] == trials.distinct_key(WEEKLY) for d in trials.read(p))


def test_a_new_candidate_adds_one(tmp_path):
    p = tmp_path / "trials.jsonl"
    trials.append(p, trials.from_forward(forward([QQQ_VT, SPY])))
    trials.append(p, trials.from_forward(forward([QQQ_VT, SPY, WEEKLY], n=7)))
    assert trials.counts(trials.read(p))["n"] == 3


def test_a_bad_file_names_its_line(tmp_path):
    p = tmp_path / "trials.jsonl"
    trials.append(p, trials.from_forward(forward([SPY])))
    with open(p, "ab") as f:
        f.write(b'{"source": "grid"}\n')
    with pytest.raises(trials.TrialsError, match="^line 2"):
        trials.read(p)
    with pytest.raises(trials.TrialsError):
        trials.append(p, trials.from_forward(forward([WEEKLY])))


# ---- counting -------------------------------------------------------------------------------------

def test_n_counts_every_line_distinct_drops_the_cost_dial():
    lines = [trials.line("grid", {**SPY, "cost_multiplier": m}, ("2016-01-04", "2024-12-02"), run="0003")
             for m in (1, 2, 3)]
    lines.append(trials.line("grid", WEEKLY, ("2016-01-04", "2024-12-02"), run="0003"))
    c = trials.counts(lines)
    assert c["n"] == 4 and c["distinct"] == 2 and c["effective"] == 2       # no series: each rule its own cluster


def test_effective_n_clusters_correlated_series():
    base = [x[1] for x in series(200, 1)]
    a = trials.line("grid", SPY, ("2020-01-01", "2020-12-28"), returns=series(200, 2, base, 0.2))
    b = trials.line("grid", {**SPY, "vol_target": 0.15}, ("2020-01-01", "2020-12-28"), returns=series(200, 3, base, 0.2))
    c = trials.line("grid", WEEKLY, ("2020-01-01", "2020-12-28"), returns=series(200, 4))
    counted = trials.counts([a, b, c])
    assert counted["distinct"] == 3 and counted["effective"] == 2 and counted["cut"] == 0.7
    assert trials.counts([a, b, c], cut=0.999)["effective"] == 3


def test_correlation_needs_common_dates():
    a = series(50, 1)
    far = [[d.replace("2020", "2021"), v] for d, v in a]
    assert trials.correlation(a, far) is None
    assert trials.correlation(a, a) == pytest.approx(1.0)


# ---- feeds ----------------------------------------------------------------------------------------

def test_from_results_dir_reads_grids_and_backtests(tmp_path):
    grid = {"meta": {"experiment": "0009"}, "results": [
        {"combo": {**SPY, "cost_multiplier": 1}, "fragile": None,
         "metrics": {"start": "2016-01-04", "end": "2024-12-02", "total_return": 1.0, "gate_pass": False}}]}
    (tmp_path / "grid-0009.json").write_text(json.dumps(grid))
    bt = {"experiment": "0002", "symbol": "SPY", "strategy": "trend", "months": 10, "start": "2016-01-04",
          "end": "2024-12-02", "metrics": {"strategy": {"total_return": 1.5}}}
    (tmp_path / "0002-trend.json").write_text(json.dumps(bt))
    (tmp_path / "0002-trend.ledger.jsonl").write_text("")
    (tmp_path / "analysis-x.json").write_text("{}")
    lines = trials.from_results_dir(tmp_path)
    assert [(d["source"], d["run"], d["key"]) for d in lines] == [
        ("backtest", "0002", "SPY trend 10m"), ("grid", "0009", "SPY hold")]
    assert lines[1]["gate"] == {"total_return": 1.0, "gate_pass": False, "fragile": None}


def test_the_repos_result_files_count_as_the_audit_did():
    """The stored grids and backtests: the audit's 38 distinct rules over 153 evaluations, plus the
    three volatility targets of experiments 0026 and 0027 (18%, 20%, 22%), which makes 41, plus experiment 0028's
    three turnover variants (monthly, step 0.5, both; its reference rows repeat a rule already counted): 44, plus
    experiment 0030's two finer weight steps (0.10 and 0.05; its reference row is counted already): 46."""
    c = trials.counts(trials.from_results_dir(ROOT / "results"))
    assert c["distinct"] == 46 and c["n"] >= 165


# ---- the made-up grid is computed once per kind of run (39.4) -------------------------------------
# The four run_grid tests below each ran the same made-up 12-combination grid, 4 to 5 s a run. The grid is
# a pure function of its spec and the files it names, so a run with the same content gives the same result;
# the cache is keyed on that content (file paths replaced by their bytes' hash), hands out a deep copy, and
# lives only in this module. The command line, the registry and the result file still run for real.
_GRID_RUNS = {}


def _content_key(x):
    if isinstance(x, dict):
        return {k: _content_key(v) for k, v in sorted(x.items())}
    if isinstance(x, (list, tuple)):
        return [_content_key(v) for v in x]
    if isinstance(x, str) and os.path.isfile(x):
        return "file:" + hashlib.sha256(Path(x).read_bytes()).hexdigest()
    return x


@pytest.fixture
def grid_once(monkeypatch):
    real = cli.run_grid

    def cached(spec, experiment=None, progress=None, keep_curves=False):
        key = json.dumps([_content_key(spec), experiment, keep_curves], sort_keys=True, default=str)
        if key not in _GRID_RUNS:
            _GRID_RUNS[key] = real(spec, experiment=experiment, progress=progress, keep_curves=keep_curves)
        return copy.deepcopy(_GRID_RUNS[key])
    monkeypatch.setattr(cli, "run_grid", cached)

def test_run_grid_adds_one_line_per_combination_with_a_series(env, grid_once):    # noqa: F811
    t, _ = env
    p = t / "trials.jsonl"
    assert cli.main(grid_argv(t) + ["--trials", str(p)]) == 0
    lines = trials.read(p)
    stored = json.loads((t / "g.json").read_text())
    assert len(lines) == stored["meta"]["attempt_count"] == 12
    assert all(d["source"] == "grid" and d["run"] == "0003" and d["returns"] for d in lines)
    assert all("curve" not in r for r in stored["results"])              # the result file is as without --trials
    c = trials.counts(lines)
    assert c["distinct"] == 6                                             # 12 minus the cost dial


def test_run_grid_without_trials_writes_no_registry(env, grid_once):    # noqa: F811
    t, _ = env
    assert cli.main(grid_argv(t)) == 0
    assert not (t / "trials.jsonl").exists()


def test_a_grid_run_whose_registry_cannot_be_appended_leaves_no_result_file(env, capsys, grid_once):    # noqa: F811
    """26.9, A23 (P5-H): the registry lines go in before the result file is written; a failed append is a
    refusal with nothing written, and the rerun counts each combination once."""
    t, _ = env
    p = t / "trials.jsonl"
    (t / "trials.jsonl.lock").write_text("pid 1 token x\n")                  # another writer holds the registry
    assert cli.main(grid_argv(t) + ["--trials", str(p)]) == 2
    assert "lock" in capsys.readouterr().err
    assert not (t / "g.json").exists() and not p.exists()
    (t / "trials.jsonl.lock").unlink()
    assert cli.main(grid_argv(t) + ["--trials", str(p)]) == 0
    assert len(trials.read(p)) == 12 and (t / "g.json").exists()


def test_a_grid_run_with_a_corrupt_registry_is_refused_and_writes_no_result_file(env, capsys):    # noqa: F811
    t, _ = env
    p = t / "trials.jsonl"
    p.write_text("not json\n")
    assert cli.main(grid_argv(t) + ["--trials", str(p)]) == 2
    assert "REFUSED" in capsys.readouterr().err
    assert not (t / "g.json").exists() and p.read_text() == "not json\n"


def test_a_failed_result_write_after_the_append_is_counted_once_on_the_rerun(env, monkeypatch, capsys, grid_once):    # noqa: F811
    t, _ = env
    p = t / "trials.jsonl"
    real = cli.Path.write_text

    def boom(self, *a, **k):
        if self.name == "g.json":
            raise OSError("disk full")
        return real(self, *a, **k)

    monkeypatch.setattr(cli.Path, "write_text", boom)
    assert cli.main(grid_argv(t) + ["--trials", str(p)]) == 2
    assert not (t / "g.json").exists() and len(trials.read(p)) == 12     # the tries were counted first
    monkeypatch.setattr(cli.Path, "write_text", real)
    assert cli.main(grid_argv(t) + ["--trials", str(p)]) == 0
    assert len(trials.read(p)) == 12                                      # each combination once


def test_forward_sim_main_adds_its_results(tmp_path, monkeypatch):
    doc = forward([QQQ_VT, SPY])
    monkeypatch.setattr(forward_sim, "simulate", lambda *a, **k: doc)
    monkeypatch.setattr(forward_sim, "check_benchmark", lambda *a, **k: None)
    monkeypatch.setattr(forward_sim, "candidates", lambda *a, **k: [])
    monkeypatch.setattr(forward_sim, "load_limits", lambda p: {})
    monkeypatch.setattr(forward_sim, "load_costs", lambda p: {})
    out, p = tmp_path / "f.json", tmp_path / "trials.jsonl"
    assert forward_sim.main(["--bars-dir", str(tmp_path), "--out", str(out), "--trials", str(p)]) == 0
    assert [d["key"] for d in trials.read(p)] == ["QQQ hold + vol target 0.15", "SPY hold"]
    assert forward_sim.main(["--bars-dir", str(tmp_path), "--out", str(out), "--trials", str(p)]) == 0
    assert len(trials.read(p)) == 2


# ---- the decision line takes N from it ----------------------------------------------------------

HOLD = "symbol: QQQ\nstrategy: buyhold\nvol_target: 0.15\nset_on: 2026-12-04\nreason: \"start\"\n"


def decide(tmp_path, day, results=None, extra=()):
    (tmp_path / "hold.yaml").write_text(HOLD, encoding="utf-8")
    argv = ["--log", str(tmp_path / "decisions.jsonl"), "--date", day, "--before", str(tmp_path / "hold.yaml"),
            "--after", str(tmp_path / "hold.yaml"), "--reason", "made up", "--forward", str(tmp_path / "f.json"),
            "--trials", str(tmp_path / "trials.jsonl"), "--results-dir", str(results or tmp_path / "none")]
    return ld.main(argv + list(extra))


def test_loop_decision_takes_the_attempt_count_from_the_registry(tmp_path, capsys):
    (tmp_path / "f.json").write_text(json.dumps(forward([QQQ_VT, SPY, WEEKLY])))
    assert decide(tmp_path, "2026-12-07", extra=["--new-rules-tried", "9", "--first-count", "500"]) == 0
    assert loop_log.read(tmp_path / "decisions.jsonl")[0]["attempt_count"] == 3
    out = capsys.readouterr().out
    assert "3 evaluations, 3 distinct rules" in out and "not read" in out
    (tmp_path / "f.json").write_text(json.dumps(forward([QQQ_VT, SPY], n=7)))       # WEEKLY pruned
    assert decide(tmp_path, "2026-12-08") == 0
    assert loop_log.read(tmp_path / "decisions.jsonl")[1]["attempt_count"] == 3


def test_loop_decision_counts_the_stored_result_files(tmp_path):
    (tmp_path / "f.json").write_text(json.dumps(forward([QQQ_VT])))
    # the repo's two shakedown backtests end 2026-12-02, past the tuning edge; the loop's registry already holds
    # them (written before 24.23), so seed it that way: a line already stored is never refused again
    (tmp_path / "trials.jsonl").write_text("".join(
        json.dumps(d) + "\n" for d in trials.from_results_dir(ROOT / "results", recorded="2026-12-06")))
    assert decide(tmp_path, "2026-12-07", results=ROOT / "results") == 0
    n = loop_log.read(tmp_path / "decisions.jsonl")[0]["attempt_count"]
    assert n == len(trials.read(tmp_path / "trials.jsonl")) and n >= 154


def test_the_count_never_goes_below_the_last_line(tmp_path):
    (tmp_path / "f.json").write_text(json.dumps(forward([QQQ_VT])))
    loop_log.append(tmp_path / "decisions.jsonl", {
        "date": "2026-12-05", "action": "kept", "rule_before": QQQ_VT, "rule_after": QQQ_VT, "reason": "x",
        "forward_days": 2, "attempt_count": 154})
    assert decide(tmp_path, "2026-12-07") == 0
    assert loop_log.read(tmp_path / "decisions.jsonl")[1]["attempt_count"] == 154


def test_nothing_is_counted_when_the_line_is_refused(tmp_path):
    (tmp_path / "f.json").write_text(json.dumps(forward([QQQ_VT])))
    loop_log.append(tmp_path / "decisions.jsonl", {
        "date": "2026-12-08", "action": "kept", "rule_before": QQQ_VT, "rule_after": QQQ_VT, "reason": "x",
        "forward_days": 2, "attempt_count": 1})
    assert decide(tmp_path, "2026-12-07") == 2                       # before the last line's date
    assert not (tmp_path / "trials.jsonl").exists()


def test_without_trials_new_rules_tried_is_still_needed(tmp_path, capsys):
    (tmp_path / "hold.yaml").write_text(HOLD, encoding="utf-8")
    argv = ["--log", str(tmp_path / "d.jsonl"), "--date", "2026-12-07", "--before", str(tmp_path / "hold.yaml"),
            "--after", str(tmp_path / "hold.yaml"), "--reason", "x", "--forward-days", "2", "--first-count", "154"]
    assert ld.main(argv) == 2
    assert "new-rules-tried" in capsys.readouterr().err


def test_a7_a_stored_trial_line_with_an_unread_key_still_checks_and_keys_the_same():
    plain = {"symbol": "QQQ", "strategy": "trend"}
    d = trials.line("grid", {**plain, "weeks": 26}, ("2020-01-02", "2024-01-02"), run="x")
    assert trials.check(d) is d and d["key"] == trials.distinct_key(plain)


def test_20_5_a_crypto_rule_is_a_trial_line_and_counts(tmp_path):
    pair = {"symbol": "BTC/USD", "strategy": "trend_weekly", "weeks": 26}
    got = trials.from_forward(forward([QQQ_VT, pair]), recorded="2026-12-10")
    assert len(got) == 2 and got[1]["rule"] == pair
    assert got[1]["key"] == "BTC/USD weekly 26"
    p = tmp_path / "trials.jsonl"
    trials.append(p, got)
    assert trials.counts(trials.read(p))["n"] == 2


def test_regimes_order_is_one_identity_and_one_line(tmp_path):
    a = _fw({"symbol": "SPY", "strategy": "regime", "regimes": ["up-calm", "up-volatile"]})
    b = _fw({"symbol": "SPY", "strategy": "regime", "regimes": ["up-volatile", "up-calm"]})
    assert trials.identity(a) == trials.identity(b)
    p = tmp_path / "log" / "trials.jsonl"
    trials.append(p, [a, b])
    assert len(trials.read(p)) == 1


def test_a_failed_lock_note_leaves_no_lock(tmp_path, monkeypatch):
    p = tmp_path / "log" / "trials.jsonl"
    d = trials.line("forward", SPY, ("2026-12-03", "2026-12-04"), recorded="2026-12-08")

    def boom():
        raise OSError("no pid")
    monkeypatch.setattr(os, "getpid", boom)
    with pytest.raises(OSError):
        trials.append(p, [d])
    assert not (tmp_path / "log" / "trials.jsonl.lock").exists()
    monkeypatch.undo()
    assert trials.append(p, [d]) == [d]


def test_a_lock_removed_mid_append_is_not_an_error(tmp_path, monkeypatch):
    p = tmp_path / "log" / "trials.jsonl"
    lock = tmp_path / "log" / "trials.jsonl.lock"
    d = trials.line("forward", SPY, ("2026-12-03", "2026-12-04"), recorded="2026-12-08")
    real = trials.new_lines

    def remove_then(existing, lines):
        lock.unlink()
        return real(existing, lines)
    monkeypatch.setattr(trials, "new_lines", remove_then)
    assert trials.append(p, [d]) == [d]
    assert len(trials.read(p)) == 1


def test_a_lock_taken_over_by_another_writer_is_left_alone(tmp_path, monkeypatch):
    p = tmp_path / "log" / "trials.jsonl"
    lock = tmp_path / "log" / "trials.jsonl.lock"
    d = trials.line("forward", SPY, ("2026-12-03", "2026-12-04"), recorded="2026-12-08")
    real = trials.new_lines

    def swap(existing, lines):
        lock.write_text("pid 2 at 2026-12-09T00:00:00Z token other\n")
        return real(existing, lines)
    monkeypatch.setattr(trials, "new_lines", swap)
    assert trials.append(p, [d]) == [d]
    assert "token other" in lock.read_text()


# ---- plan/20, chunk 20.9 (A13): a crypto rule is a trial ------------------------------------------

BTC_WEEKLY = {"symbol": "BTC/USD", "strategy": "trend_weekly", "weeks": 26}


def test_20_9_a13_an_evaluated_crypto_rule_is_a_line_and_counts_in_n(tmp_path):
    p = tmp_path / "log" / "trials.jsonl"
    doc = forward([QQQ_VT, BTC_WEEKLY])
    doc["results"][1]["costs_assumed"] = True                         # the mark of 20.9 does not change the line
    lines = trials.from_forward(doc, recorded="2026-12-09")
    assert [d["rule"] for d in lines] == [QQQ_VT, BTC_WEEKLY]
    assert lines[1]["key"] == "BTC/USD weekly 26"
    assert len(trials.append(p, lines)) == 2
    assert trials.counts(trials.read(p))["n"] == 2
    assert trials.counts(trials.read(p))["distinct"] == 2
    assert trials.append(p, trials.from_forward(forward([QQQ_VT, BTC_WEEKLY], n=6), recorded="2026-12-10")) == []


def test_20_9_a13_a_crypto_line_says_its_costs_are_assumed(tmp_path):
    """A line for a crypto rule carries `costs_assumed` in its gate; a stock rule's line has no such key."""
    doc = forward([QQQ_VT, BTC_WEEKLY])
    for r in doc["results"]:
        if r["rule"]["symbol"] == "BTC/USD":
            r["costs_assumed"] = True
    stock, crypto = trials.from_forward(doc, recorded="2026-12-09")
    assert crypto["gate"]["costs_assumed"] is True
    assert "costs_assumed" not in stock["gate"]


# ---- plan/25, chunk 25.6 (A12, P1-J, D45): a line records the loop's date, not the machine's -------------------

def _clock(monkeypatch, day):
    """The machine's date, as `trials.line` reads it."""
    real = trials.date

    class Day(real):
        @classmethod
        def today(cls):
            return real.fromisoformat(day)
    monkeypatch.setattr(trials, "date", Day)


def test_25_6_a12_loop_decision_writes_recorded_equal_to_its_date_on_another_days_clock(tmp_path, monkeypatch):
    _clock(monkeypatch, "2026-12-08")                                 # the machine says the 8th
    (tmp_path / "f.json").write_text(json.dumps(forward([QQQ_VT, SPY])))
    assert decide(tmp_path, "2026-12-07") == 0                        # the loop is deciding the 7th
    assert {d["recorded"] for d in trials.read(tmp_path / "trials.jsonl")} == {"2026-12-07"}


def test_25_6_a12_registry_lines_pass_the_day_to_every_line_and_the_default_is_still_today(monkeypatch):
    _clock(monkeypatch, "2026-12-08")
    doc = forward([QQQ_VT, SPY])
    assert {d["recorded"] for d in ld.registry_lines(doc, ROOT / "results", "2026-12-07")} == {"2026-12-07"}
    assert {d["recorded"] for d in ld.registry_lines(doc, None)} == {"2026-12-08"}         # no day given: the clock


# ---- spec 28.5: the registry's return series, correlation and clusters on hand figures (MU-U) ----

def test_mu_u_returns_from_curve_is_the_return_after_the_first_point():
    # 110 / 100 - 1 = 0.1 on the second date; the first point has no return
    assert trials.returns_from_curve([["2026-01-02", 100], ["2026-01-05", 110]]) == [["2026-01-05", 0.1]]
    # 100 -> 110 -> 99: +0.1, then 99 / 110 - 1 = -0.1
    assert trials.returns_from_curve([["2026-01-02", 100], ["2026-01-05", 110], ["2026-01-06", 99]]) == \
        [["2026-01-05", 0.1], ["2026-01-06", -0.1]]


def _mu_u_dates(n=20):
    return [f"2026-02-{d:02d}" for d in range(1, n + 1)]


def _mu_u_series(values):
    return [[d, v] for d, v in zip(_mu_u_dates(len(values)), values)]


def test_mu_u_correlation_of_a_rising_and_an_alternating_series_is_the_hand_value():
    # x = 1..20, y = +1, -1, +1, ... over 20 dates (trials.MIN_OVERLAP).
    # y is 1.5, 0.5, 1.5, ... (1.0 + 0.5 * (+1, -1, ...)), a series of non-zero mean.
    # mean x 10.5, sum (x - 10.5)^2 = 20 * 399 / 12 = 665; mean y 1.0, sum (y - 1)^2 = 20 * 0.25 = 5.
    # sum (x - 10.5)(y - 1) = 0.5 * (ten pairs of -1) = -5.
    # r = -5 / sqrt(665 * 5) = -5 / 57.6628 = -0.086711
    x = _mu_u_series([float(i) for i in range(1, 21)])
    y = _mu_u_series([1.0 + 0.5 * (1.0 if i % 2 == 0 else -1.0) for i in range(20)])
    assert len(x) == trials.MIN_OVERLAP
    r = trials.correlation(x, y)
    assert r == pytest.approx(-0.086711, abs=1e-5)
    assert r != pytest.approx(1.0)
    assert trials.correlation(y, x) == pytest.approx(r)
    # 19 common dates is under MIN_OVERLAP: not known, however clear the pattern
    assert trials.correlation(x[:19], y[:19]) is None


# Period-4 patterns over 20 dates, each of mean 0 and sum of squares 20 (so a correlation is a cosine):
#   s = 1,1,-1,-1   t = 1,-1,-1,1   p = 1,-1,1,-1   (pairwise orthogonal)
#   A = s + p = 2,0,0,-2   B = t + p = 2,-2,0,0   sum A^2 = sum B^2 = 8 a period, sum A B = 4 a period
#   so corr(A, B) = 0.5, corr(A, 2A) = 1. The cut is 0.7.
def _mu_u_ab():
    a = [v * 0.01 for v in [2, 0, 0, -2] * 5]
    b = [v * 0.01 for v in [2, -2, 0, 0] * 5]
    return a, b


def test_mu_u_correlation_of_the_two_patterns_is_one_half():
    a, b = _mu_u_ab()
    assert trials.correlation(_mu_u_series(a), _mu_u_series(b)) == pytest.approx(0.5)
    assert trials.correlation(_mu_u_series(a), _mu_u_series([2 * v for v in a])) == pytest.approx(1.0)


def test_mu_u_clusters_of_two_near_identical_pairs_are_the_two_pairs():
    # average link between the pairs: four correlations of 0.5 over 2 * 2 members = 0.5, under 0.7.
    # `*` for `/` in the sum, or `/` for `*` in the member product, would read it as 2.0 or 8.0.
    a, b = _mu_u_ab()
    series = [_mu_u_series(a), _mu_u_series([2 * v for v in a]), _mu_u_series(b), _mu_u_series([2 * v for v in b])]
    got = trials.clusters(series)
    assert sorted(sorted(g) for g in got) == [[0, 1], [2, 3]]


def test_mu_u_clusters_of_a_pair_and_a_third_correlated_at_one_half():
    a, b = _mu_u_ab()
    series = [_mu_u_series(a), _mu_u_series([2 * v for v in a]), _mu_u_series(b)]
    assert sorted(sorted(g) for g in trials.clusters(series)) == [[0, 1], [2]]          # 0.5 < 0.7
    assert sorted(sorted(g) for g in trials.clusters(series, cut=0.4)) == [[0, 1, 2]]   # 0.5 >= 0.4


# ---- 32.2 (table 32.2: trials#127, #24, #0, #79, #109, #110, #44, #83, #114, #115, #165, #176, #15, #180) -------

def _mu3_line(rule=SPY, start="2016-01-04", end="2024-12-02", **kw):
    return trials.line("grid", rule, (start, end), run="0014", recorded="2026-12-06", **kw)


def test_mu3_trials_127_the_canonical_text_of_two_key_orders_is_the_same_text():
    a = _mu3_line({"symbol": "SPY", "strategy": "buyhold"})
    b = _mu3_line({"strategy": "buyhold", "symbol": "SPY"})
    text = '["grid","0014",{"strategy":"buyhold","symbol":"SPY"},"2016-01-04"]'      # keys in sorted order, no spaces
    assert trials.identity(a) == text
    assert trials.identity(b) == text
    # the series hash is of the same canonical text: keys of an object sorted, no spaces
    import hashlib
    assert trials.series_hash([["2026-12-04", 0.01], ["2026-12-07", -0.002]]) == \
        hashlib.sha256(b'[["2026-12-04",0.01],["2026-12-07",-0.002]]').hexdigest()
    assert trials._canon({"b": 1, "a": {"d": 1, "c": 2}}) == '{"a":{"c":2,"d":1},"b":1}'


def test_mu3_trials_24_a_line_with_no_returns_hashes_to_none_and_an_empty_series_does_not():
    import hashlib
    assert trials.series_hash(None) is None
    assert _mu3_line()["returns_sha256"] is None
    assert _mu3_line(returns=None)["returns"] is None
    assert trials.series_hash([]) == hashlib.sha256(b"[]").hexdigest()       # the text of an empty list, not None
    assert _mu3_line(returns=[])["returns_sha256"] == hashlib.sha256(b"[]").hexdigest()


def test_mu3_trials_0_returns_from_curve_pairs_each_point_with_the_next():
    # 100 -> 102 -> 101 -> 105: 102/100 - 1 = 0.02; 101/102 - 1 = -0.0098039216; 105/101 - 1 = 0.0396039604
    got = trials.returns_from_curve([["2026-01-02", 100], ["2026-01-05", 102], ["2026-01-06", 101], ["2026-01-07", 105]])
    assert got == [["2026-01-05", 0.02], ["2026-01-06", -0.0098039216], ["2026-01-07", 0.0396039604]]
    assert trials.returns_from_curve([["2026-01-02", 100]]) == []


def test_mu3_trials_79_109_110_a_last_line_with_no_newline_is_refused_and_append_leaves_the_file_alone(tmp_path):
    path = tmp_path / "trials.jsonl"
    one = json.dumps(_mu3_line(), ensure_ascii=False, allow_nan=False)
    path.write_bytes((one + "\n").encode("utf-8"))
    assert len(trials.read(path)) == 1                                   # with its newline the file reads
    path.write_bytes(one.encode("utf-8"))                                # the same line, newline missing
    with pytest.raises(trials.TrialsError, match="last line does not end in a newline"):
        trials.read(path)
    before = path.read_bytes()
    fresh = _mu3_line({"symbol": "QQQ", "strategy": "buyhold"})
    with pytest.raises(trials.TrialsError, match="last line does not end in a newline"):
        trials.append(path, [fresh])
    assert path.read_bytes() == before                                   # nothing was added after the open line
    assert not os.path.exists(trials.lock_path(path))                    # and the lock is gone
    path.write_bytes(b"")
    assert trials.read(path) == []                                       # an empty file is no lines, not an open line


def _mu3_series(values, n=trials.MIN_OVERLAP):
    return [[f"2026-02-{d:02d}", values[d - 1]] for d in range(1, n + 1)]


FLAT0 = [0.0] * 20                                                       # a rule that never traded
RAMP = [i / 20 for i in range(20)]


def test_mu3_trials_44_83_114_115_correlation_with_a_flat_series_is_not_known():
    # Twenty common dates (MIN_OVERLAP), so only the spread decides: a flat series has none.
    flat, ramp = _mu3_series(FLAT0), _mu3_series(RAMP)
    assert trials.correlation(flat, ramp) is None                        # the first is flat
    assert trials.correlation(ramp, flat) is None                        # the second is flat
    assert trials.correlation(flat, flat) is None                        # both are flat
    # neither is flat: y = 2x + 1 over the same dates is exactly 1, and y = -x exactly -1
    assert trials.correlation(ramp, _mu3_series([2 * x + 1 for x in RAMP])) == pytest.approx(1.0, abs=1e-12)
    assert trials.correlation(ramp, _mu3_series([-x for x in RAMP])) == pytest.approx(-1.0, abs=1e-12)


def test_mu3_trials_165_176_the_cluster_loop_never_pairs_a_group_with_itself():
    # four series that are the same ramp with a few thousandths of noise (pairwise correlation 1.0000), and a fifth
    # that alternates +1, -1 (correlation with a ramp -0.087). A group of four averages 12 * 1.0 / 16 = 0.75 over
    # its own pairs plus the diagonal of zeros, which is over the 0.7 cut, so a loop that also pairs a group with
    # itself would merge the four-group with itself and drop it.
    four = [_mu3_series([x + 0.001 * ((i * k) % 3 - 1) for i, x in enumerate(RAMP)]) for k in (1, 2, 3, 4)]
    alt = _mu3_series([(-1.0) ** i for i in range(20)])
    got = trials.clusters(four + [alt])
    assert [sorted(g) for g in got] == [[0, 1, 2, 3], [4]]
    # two near-identical series beside a third (28.5's shape): the two are one cluster, the third its own
    assert [sorted(g) for g in trials.clusters(four[:2] + [alt])] == [[0, 1], [2]]
    # nothing alike: every series is a cluster of its own
    assert trials.clusters([alt, _mu3_series([x for x in RAMP]), _mu3_series([(-1.0) ** (i // 2) for i in range(20)])]) \
        == [[0], [1], [2]]


def test_mu3_trials_15_180_a_forward_line_ends_on_the_last_date_and_keeps_its_series(tmp_path):
    import hashlib
    days = [f"2026-12-{d:02d}" for d in range(1, 31)]                    # 30 points
    vals = [100.0 + i for i in range(30)]                                # 100, 101, ... 129
    doc = {"forward_start": "2026-12-01", "costs_used": {"half_spread_bps": 1},
           "results": [{"rule": SPY, "label": "x", "curve": [[d, v] for d, v in zip(days, vals)],
                        "total_return": 0.29, "max_drawdown": 0.0}]}
    (d,) = trials.from_forward(doc, recorded="2026-12-31")
    assert d["window"] == {"start": "2026-12-01", "end": "2026-12-30"}   # the last point, not the one before
    assert len(d["returns"]) == 29                                       # one return a point after the first
    assert d["returns"][0] == ["2026-12-02", 0.01]                       # 101 / 100 - 1
    assert d["returns"][-1] == ["2026-12-30", round(129 / 128 - 1, 10)]
    text = json.dumps(d["returns"], separators=(",", ":")).encode("utf-8")
    assert d["returns_sha256"] == hashlib.sha256(text).hexdigest()
    # a one-point curve has no return: no series and no hash (an empty list is not stored)
    doc["results"][0]["curve"] = [["2026-12-01", 100.0]]
    (one,) = trials.from_forward(doc, recorded="2026-12-31")
    assert one["returns"] is None and one["returns_sha256"] is None
    assert one["window"] == {"start": "2026-12-01", "end": "2026-12-01"}

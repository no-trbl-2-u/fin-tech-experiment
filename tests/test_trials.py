"""The trial registry (plan/18, chunk 18.1, acceptance A1; docs/specs/loop-log.md "Trial registry").

Made-up series and made-up bars only: no network, no market data, nothing in the holdout.
"""
import json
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
    three volatility targets of experiments 0026 and 0027 (18%, 20%, 22%), which makes 41."""
    c = trials.counts(trials.from_results_dir(ROOT / "results"))
    assert c["distinct"] == 41 and c["n"] >= 165


def test_run_grid_adds_one_line_per_combination_with_a_series(env):    # noqa: F811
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


def test_run_grid_without_trials_writes_no_registry(env):    # noqa: F811
    t, _ = env
    assert cli.main(grid_argv(t)) == 0
    assert not (t / "trials.jsonl").exists()


def test_forward_sim_main_adds_its_results(tmp_path, monkeypatch):
    doc = forward([QQQ_VT, SPY])
    monkeypatch.setattr(forward_sim, "simulate", lambda *a, **k: doc)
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

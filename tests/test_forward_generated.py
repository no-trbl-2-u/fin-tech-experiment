"""Generated rules in the daily simulation, the registry and the evidence bar (plan/19, chunk 19.3, A1 and A2).

Made-up bars in a temporary folder: no network, no git, no file of data/ and nothing scored inside the holdout.
"""
import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import forward_sim as fs  # noqa: E402
import loop_decision as ld  # noqa: E402
import loop_generate as lg  # noqa: E402

from engine import loop_log, paper_rules, trials  # noqa: E402
from test_forward_sim import run, setup  # noqa: E402
from test_loop_generate import CANDIDATES, LEADER, write_csv  # noqa: E402


@pytest.fixture(autouse=True)
def _clock_far_ahead(monkeypatch):
    """loop_decision refuses a --date after today's New York date (25.12, D42); the days below are made up."""
    monkeypatch.setattr(ld, "_clock", lambda: datetime(2030, 1, 1, 12, tzinfo=timezone.utc))

REGIME = {"symbol": "QQQ", "strategy": "regime", "regimes": ["up-calm", "up-volatile"]}
TREND = {"symbol": "SPY", "strategy": "trend", "months": 7}


def write_generated(t, rules, name="g.yaml"):
    (t / name).write_text("# made up\n" + "".join(lg.entry(r) for r in rules), encoding="utf-8")
    return t / name


def out(t):
    return json.loads((t / "o.json").read_text())


# ---- scoring -------------------------------------------------------------------------------------

def test_a_generated_file_is_scored_after_the_candidates_and_marked(tmp_path, capsys):
    setup(tmp_path)
    g = write_generated(tmp_path, [REGIME, TREND])
    assert run(tmp_path, "--generated", str(g)) == 0
    r = out(tmp_path)["results"]
    assert [x["label"] for x in r] == ["QQQ hold", "SPY hold", "QQQ weekly 4", paper_rules.label(REGIME),
                                       paper_rules.label(TREND)]
    assert [x.get("generated") for x in r] == [None, None, None, True, True]
    assert [loop_log.rule_key(x["rule"]) for x in r[3:]] == [loop_log.rule_key(REGIME), loop_log.rule_key(TREND)]
    for x in r[3:]:
        assert list(x)[-1] == "generated" and x["current"] is False
        assert x["curve"][0][0] >= "2026-12-03" and "stressed" in x and "fragile" in x
    assert "(generated)" in capsys.readouterr().out


@pytest.mark.parametrize("make", ["missing", "empty", "comment only"])
def test_a_missing_or_empty_generated_file_changes_nothing(tmp_path, make):
    setup(tmp_path)
    assert run(tmp_path) == 0
    plain = (tmp_path / "o.json").read_bytes()
    g = tmp_path / "g.yaml"
    if make == "empty":
        g.write_text("", encoding="utf-8")
    elif make == "comment only":
        g.write_text("# nothing yet\n", encoding="utf-8")
    assert run(tmp_path, "--generated", str(g)) == 0
    assert (tmp_path / "o.json").read_bytes() == plain
    assert not any("generated" in x for x in out(tmp_path)["results"])


def test_an_entry_that_trades_as_a_candidate_or_the_rule_in_force_is_scored_once(tmp_path):
    setup(tmp_path)
    # QQQ hold is the rule in force; QQQ weekly 4 a candidate (spelled with a vol target off and keys swapped)
    g = write_generated(tmp_path, [{"symbol": "QQQ", "strategy": "buyhold"}, REGIME,
                                   {"strategy": "trend_weekly", "symbol": "QQQ", "weeks": 4}])
    (g).write_text(g.read_text() + "- {symbol: QQQ, strategy: regime, regimes: [up-volatile, up-calm]}\n")
    assert run(tmp_path, "--generated", str(g)) == 0
    r = out(tmp_path)["results"]
    keys = [loop_log.rule_key(x["rule"]) for x in r]
    assert len(keys) == len(set(keys)) == 4
    assert [x.get("generated") for x in r] == [None, None, None, True]
    assert r[0]["current"] is True and r[0]["label"] == "QQQ hold"


def test_a_bad_generated_entry_is_refused_like_a_bad_candidate(tmp_path):
    setup(tmp_path)
    (tmp_path / "g.yaml").write_text("- {symbol: QQQ, strategy: regime, regimes: [sideways]}\n")
    with pytest.raises(paper_rules.RulesError):
        run(tmp_path, "--generated", str(tmp_path / "g.yaml"))
    (tmp_path / "g.yaml").write_text("- {symbol: QQQ, strategy: buyhold, max_loss: 5}\n")
    with pytest.raises(paper_rules.RulesError):
        run(tmp_path, "--generated", str(tmp_path / "g.yaml"))


def test_candidates_keeps_its_two_item_shape_without_a_generated_file(tmp_path):
    setup(tmp_path)
    plain = fs.candidates(tmp_path / "c.yaml", tmp_path / "r.yaml")
    assert all(len(c) == 2 for c in plain)
    assert fs.candidates(tmp_path / "c.yaml", tmp_path / "r.yaml", tmp_path / "none.yaml") == plain
    with_g = fs.candidates(tmp_path / "c.yaml", tmp_path / "r.yaml", write_generated(tmp_path, [TREND]))
    assert with_g == plain + [(TREND, False, True)]


# ---- A3 stays true: a forward run never scores a holdout day, generated or not -----------------------

def test_a_generated_rule_is_scored_from_the_forward_start_only(tmp_path):
    ds = setup(tmp_path)
    assert ds[0] < fs.FORWARD_START                                     # warm-up bars before the start exist
    assert run(tmp_path, "--generated", str(write_generated(tmp_path, [REGIME]))) == 0
    g = [x for x in out(tmp_path)["results"] if x.get("generated")]
    assert g and all(d >= "2026-12-03" for x in g for d, _ in x["curve"])
    lines = trials.from_forward(out(tmp_path))
    assert all(d["window"]["start"] == "2026-12-03" for d in lines)


def test_a_holdout_dated_forward_bar_is_still_refused_for_a_generated_rule(tmp_path, monkeypatch):
    setup(tmp_path)
    real = fs._run.__defaults__[0]

    def early(strategy, bars, broker, led, start, end, **kw):    # a runner that hands back a holdout day
        curve = real(strategy, bars, broker, led, start, end, **kw)
        if type(strategy).__name__ != "RegimeFilter":                # the generated rule's run only
            return curve
        return [type(curve[0])(date(2026, 12, 2), curve[0].equity)] + list(curve)

    cands = fs.candidates(tmp_path / "c.yaml", None, write_generated(tmp_path, [REGIME]))
    assert cands[-1] == (REGIME, False, True)
    now = fs.datetime(2027, 6, 1, tzinfo=fs.timezone.utc)
    fs.simulate(cands, tmp_path, *limits_costs(tmp_path), now=now)  # the real runner: fine
    monkeypatch.setattr(fs._run, "__defaults__", (early, False))
    with pytest.raises(RuntimeError, match="holdout"):
        fs.simulate(cands, tmp_path, *limits_costs(tmp_path), now=now)


def limits_costs(t):
    from engine.broker import load_costs
    from engine.governor import load_limits
    return load_limits(str(t / "lim.yaml")), load_costs(str(t / "cost.yaml"))


# ---- A2: every scored generated rule is a registry line, and N counts it -----------------------------

def test_every_scored_generated_rule_is_a_registry_line(tmp_path):
    setup(tmp_path)
    reg = tmp_path / "trials.jsonl"
    assert run(tmp_path, "--generated", str(write_generated(tmp_path, [REGIME, TREND])), "--trials", str(reg)) == 0
    keys = [d["key"] for d in trials.read(reg)]
    assert trials.distinct_key(REGIME) in keys and trials.distinct_key(TREND) in keys
    assert trials.counts(trials.read(reg))["n"] == len(out(tmp_path)["results"]) == 5
    # the next day it is the same evaluation: counted once
    assert run(tmp_path, "--generated", str(tmp_path / "g.yaml"), "--trials", str(reg)) == 0
    assert len(trials.read(reg)) == 5


def test_the_days_n_in_the_decision_line_includes_the_generated_rules(tmp_path):
    setup(tmp_path)
    assert run(tmp_path, "--generated", str(write_generated(tmp_path, [REGIME, TREND]))) == 0
    (tmp_path / "hold.yaml").write_text(
        "symbol: QQQ\nstrategy: buyhold\nset_on: 2026-12-04\nreason: start\n", encoding="utf-8")
    argv = ["--log", str(tmp_path / "decisions.jsonl"), "--date", "2026-12-17", "--before", str(tmp_path / "hold.yaml"),
            "--after", str(tmp_path / "hold.yaml"), "--reason", "made up", "--forward", str(tmp_path / "o.json"),
            "--trials", str(tmp_path / "trials.jsonl"), "--results-dir", str(tmp_path / "none")]
    assert ld.main(argv) == 0
    assert loop_log.read(tmp_path / "decisions.jsonl")[0]["attempt_count"] == 5
    keys = {d["key"] for d in trials.read(tmp_path / "trials.jsonl")}
    assert {trials.distinct_key(REGIME), trials.distinct_key(TREND)} <= keys


def test_a_generated_rule_is_a_challenger_under_the_same_evidence_bar(tmp_path):
    setup(tmp_path)
    assert run(tmp_path, "--generated", str(write_generated(tmp_path, [REGIME]))) == 0
    doc = out(tmp_path)
    plain = json.loads(json.dumps(doc))
    for x in plain["results"]:
        x.pop("generated", None)
    before = {"symbol": "QQQ", "strategy": "buyhold"}
    counted = trials.counts(trials.from_forward(doc))
    got = ld.evidence([], before, REGIME, doc, counted)
    assert got == ld.evidence([], before, REGIME, plain, counted)          # the marker changes nothing
    assert got["limbs"]["challenger_sessions"]["value"] == len(doc["results"][-1]["curve"])   # found
    assert got["passed"] is False                                          # 10 sessions: under the bar of 60


# ---- A1: the loop's generator writes a rule beside the candidates, and the simulation scores it --------

def test_a1_a_rule_the_loop_generates_is_new_and_scored_the_next_day(tmp_path):
    pc = tmp_path / "pc"
    (pc / "log").mkdir(parents=True)
    write_csv(tmp_path / "spy.csv")
    write_csv(tmp_path / "qqq.csv", seed=0.0015)
    (pc / "candidates.yaml").write_text(CANDIDATES, encoding="utf-8")
    (pc / "paper_rules.yaml").write_text(LEADER, encoding="utf-8")
    owner = {p: p.read_bytes() for p in (pc / "candidates.yaml", pc / "paper_rules.yaml")}
    argv = ["--rules", str(pc / "paper_rules.yaml"), "--candidates", str(pc / "candidates.yaml"),
            "--generated", str(pc / "generated.yaml"), "--archive", str(pc / "generated-archive.yaml"),
            "--log", str(pc / "log" / "generated.jsonl"), "--trials", str(pc / "log" / "trials.jsonl"),
            "--date", "2026-12-07", "--start", "2023-06-01", "--csv", f"SPY={tmp_path / 'spy.csv'}",
            "--csv", f"QQQ={tmp_path / 'qqq.csv'}", "--cash-rate", "none"]
    assert lg.main(argv) == 0
    assert {p: p.read_bytes() for p in owner} == owner                    # no owner file edited
    made = yaml.safe_load((pc / "generated.yaml").read_text(encoding="utf-8"))
    cand_keys = {loop_log.rule_key(c) for c in yaml.safe_load(CANDIDATES)}
    assert made and not {loop_log.rule_key(r) for r in made} & cand_keys
    # the next simulation scores them as candidates
    sim = tmp_path / "sim"
    sim.mkdir()
    setup(sim)
    (sim / "c.yaml").write_text(CANDIDATES, encoding="utf-8")
    (sim / "r.yaml").write_text(LEADER, encoding="utf-8")
    assert run(sim, "--generated", str(pc / "generated.yaml"), "--trials", str(pc / "log" / "trials.jsonl")) == 0
    g = [x for x in out(sim)["results"] if x.get("generated")]
    assert {loop_log.rule_key(x["rule"]) for x in g} == {loop_log.rule_key(r) for r in made}
    fwd = [d for d in trials.read(pc / "log" / "trials.jsonl") if d["source"] == "forward"]
    assert {loop_log.rule_key(r) for r in made} <= {loop_log.rule_key(d["rule"]) for d in fwd}

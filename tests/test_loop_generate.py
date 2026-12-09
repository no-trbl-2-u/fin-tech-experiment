"""The script the daily loop calls to propose rules (plan/19, chunk 19.1; scripts/loop_generate.py).

Made-up bars in a temporary folder: no network, no git, no file of data/ and nothing from the holdout.
"""
import ast
import json
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import loop_generate as lg  # noqa: E402

from engine import data as edata  # noqa: E402
from engine import generator as gen  # noqa: E402
from engine import holdout, trials  # noqa: E402

DAY = "2026-12-07"
CANDIDATES = """\
- {symbol: SPY, strategy: buyhold}
- {symbol: QQQ, strategy: buyhold}
- {symbol: QQQ, strategy: buyhold, vol_target: 0.15}
- {symbol: SPY, strategy: buyhold, vol_target: 0.15}
- {symbol: QQQ, strategy: trend_weekly, weeks: 26}
- {symbol: SPY, strategy: trend_weekly, weeks: 26}
- {symbol: QQQ, strategy: trend_weekly, weeks: 26, vol_target: 0.15}
- {symbol: QQQ, strategy: tsmom, months: 12}
"""
LEADER = "symbol: QQQ\nstrategy: buyhold\nvol_target: 0.15\nset_on: 2026-12-04\nset_by: claude\nreason: x\n"
WEEKLY = "symbol: SPY\nstrategy: trend_weekly\nweeks: 20\nset_on: 2026-12-04\nset_by: claude\nreason: x\n"


def write_csv(path, start=date(2023, 1, 2), end=date(2024, 12, 2), seed=0.001):
    d, px, rows, i = start, 100.0, ["date,open,high,low,close,volume"], 0
    while d <= end:
        if d.weekday() < 5:
            i += 1
            px *= 1 + seed + (0.012 if i % 3 == 0 else -0.004) + (0.02 if i % 50 == 0 else 0)
            rows.append(f"{d.isoformat()},{px:.4f},{px * 1.01:.4f},{px * 0.99:.4f},{px:.4f},1000")
        d += timedelta(days=1)
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    return path


@pytest.fixture
def box(tmp_path):
    (tmp_path / "log").mkdir()
    write_csv(tmp_path / "spy.csv")
    write_csv(tmp_path / "qqq.csv", seed=0.0015)
    (tmp_path / "candidates.yaml").write_text(CANDIDATES, encoding="utf-8")
    (tmp_path / "rules.yaml").write_text(LEADER, encoding="utf-8")
    return tmp_path


def args(t, day=DAY, rules="rules.yaml", **kw):
    a = ["--rules", str(t / rules), "--candidates", str(t / "candidates.yaml"), "--generated", str(t / "generated.yaml"),
         "--archive", str(t / "generated-archive.yaml"), "--log", str(t / "log" / "generated.jsonl"),
         "--trials", str(t / "log" / "trials.jsonl"), "--date", day, "--start", "2023-06-01",
         "--csv", f"SPY={t / 'spy.csv'}", "--csv", f"QQQ={t / 'qqq.csv'}", "--cash-rate", "none"]
    for k, v in kw.items():
        a += [f"--{k.replace('_', '-')}", v]
    return a


def snapshot(t):
    return {p.relative_to(t).as_posix(): p.read_bytes() for p in sorted(t.rglob("*")) if p.is_file()}


def generated(t):
    return yaml.safe_load((t / "generated.yaml").read_text(encoding="utf-8")) or []


def log(t):
    return lg.read_log(t / "log" / "generated.jsonl")


# ---- A1 (partial): a rule not in the candidates file, written beside it --------------------------------

def test_proposes_neighbours_not_in_the_candidates_file(box, capsys):
    before = (box / "candidates.yaml").read_bytes()
    assert lg.main(args(box)) == 0
    got = generated(box)
    pool = gen.fresh(gen.proposals(yaml.safe_load(LEADER)), yaml.safe_load(CANDIDATES))
    assert len(got) == 3 and {gen.key(r) for r in got} <= {gen.key(r) for r in pool}
    assert {gen.key(r) for r in pool} >= {"QQQ hold + vol target 0.1", "QQQ hold + vol target 0.2",
                                          "QQQ regime up-calm", "QQQ regime up-calm+up-volatile"}
    cand_keys = {gen.key(c) for c in yaml.safe_load(CANDIDATES)}
    assert not any(gen.key(r) in cand_keys for r in got)
    assert (box / "candidates.yaml").read_bytes() == before            # the owner file is untouched
    assert (box / "generated.yaml").read_text(encoding="utf-8").startswith("# Paper rules proposed")
    lines = log(box)
    assert [d["key"] for d in lines] == [gen.key(r) for r in got]
    assert all(d["date"] == DAY and d["leader"] == "QQQ hold + vol target 0.15" for d in lines)
    assert "proposed QQQ " in capsys.readouterr().out


def test_generated_entries_have_the_candidates_shape(box):
    assert lg.main(args(box)) == 0
    for r in generated(box):
        assert set(r) <= {"symbol", "strategy", "months", "weeks", "regimes", "vol_target"}
        assert gen.checked(r) == r


# ---- A2 (partial): every rule scored is a registry line ------------------------------------------------

def test_every_scored_rule_is_a_trial_line_kept_or_not(box):
    (box / "rules.yaml").write_text(WEEKLY, encoding="utf-8")
    assert lg.main(args(box)) == 0
    reg = trials.read(box / "log" / "trials.jsonl")
    scored = gen.fresh(gen.proposals(yaml.safe_load(WEEKLY)), yaml.safe_load(CANDIDATES))
    assert len(scored) > 3
    assert sorted(d["key"] for d in reg) == sorted(gen.key(r) for r in scored)
    assert all(d["source"] == "loop" and d["run"] == gen.RUN and d["recorded"] == DAY for d in reg)
    assert {d["key"] for d in log(box)} <= {d["key"] for d in reg}
    assert trials.counts(reg)["n"] == len(scored)


def test_a_rule_scored_again_on_the_same_window_is_not_counted_twice(box):
    (box / "rules.yaml").write_text(WEEKLY, encoding="utf-8")
    assert lg.main(args(box)) == 0
    n = len(trials.read(box / "log" / "trials.jsonl"))
    assert lg.main(args(box, day="2026-12-08")) == 0                # the rest, scored again
    assert len(trials.read(box / "log" / "trials.jsonl")) == n


# ---- 27.2 A4/A5: every proposal of one run is scored on one window ------------------------------------------

def test_27_2_a4_a_run_with_two_symbols_scores_every_rule_on_one_window(box, capsys):
    write_csv(box / "spy.csv", start=date(2022, 6, 1))
    write_csv(box / "qqq.csv", start=date(2023, 9, 1), seed=0.0015)
    (box / "candidates.yaml").write_text(CANDIDATES.replace("- {symbol: SPY, strategy: buyhold, vol_target: 0.15}\n", ""),
                                         encoding="utf-8")                  # so the SPY swap is proposed
    a = args(box)
    a[a.index("--start") + 1] = "2022-06-01"
    assert lg.main(a) == 0
    reg = trials.read(box / "log" / "trials.jsonl")
    wins = {json.dumps(d["window"], sort_keys=True) for d in log(box) + reg}
    assert len(wins) == 1
    w = json.loads(wins.pop())
    assert "2023-09-01" <= w["start"] <= "2023-09-05" and w["end"] == "2024-12-02"
    assert {d["rule"]["symbol"] for d in reg} == {"QQQ", "SPY"}
    assert "common window 2023-09-01..2024-12-02" in capsys.readouterr().out      # A5: the run prints it


def test_27_2_a5_with_one_symbol_the_window_is_the_feeds_own(box, capsys):
    (box / "rules.yaml").write_text("symbol: IWM\nstrategy: buyhold\nset_on: 2026-12-04\nset_by: claude\nreason: x\n",
                                    encoding="utf-8")
    write_csv(box / "iwm.csv", start=date(2023, 1, 2))
    a = args(box) + ["--csv", f"IWM={box / 'iwm.csv'}"]
    assert lg.main(a) == 0
    reg = trials.read(box / "log" / "trials.jsonl")
    assert {d["rule"]["symbol"] for d in reg} == {"IWM"}
    assert {(d["window"]["start"], d["window"]["end"]) for d in reg} == {("2023-06-01", "2024-12-02")}
    assert "common window 2023-06-01..2024-12-02" in capsys.readouterr().out


# ---- 27.3: no registry, an output that is an input, a window too short -----------------------------------------

def test_27_3_a6_without_trials_exits_2_and_writes_nothing(box, capsys):
    a = args(box)
    i = a.index("--trials")
    del a[i:i + 2]
    before = snapshot(box)
    with pytest.raises(SystemExit) as e:
        lg.main(a)
    assert e.value.code == 2
    assert snapshot(box) == before
    assert "--trials" in capsys.readouterr().err


@pytest.mark.parametrize("flag", ["generated", "log", "trials"])
@pytest.mark.parametrize("target", ["rules.yaml", "candidates.yaml", "generated-archive.yaml"])
@pytest.mark.parametrize("spelling", ["plain", "dotted", "symlink"])
def test_27_3_a7_an_output_that_is_an_input_exits_2_and_changes_nothing(box, capsys, flag, target, spelling):
    (box / "generated-archive.yaml").write_text("- {symbol: SPY, strategy: tsmom, months: 7, archived_on: '2026-12-01', "
                                                "reason: x}\n", encoding="utf-8")
    real = box / target
    if spelling == "plain":
        name = str(real)
    elif spelling == "dotted":
        name = str(box / "log" / ".." / target)
    else:
        (box / "alias.yaml").symlink_to(real)
        name = str(box / "alias.yaml")
    a = args(box)
    a[a.index(f"--{flag}") + 1] = name
    before = snapshot(box)
    assert lg.main(a) == 2
    assert snapshot(box) == before
    err = capsys.readouterr().err
    assert "loop_generate:" in err and f"--{flag}" in err and "same file" in err


@pytest.mark.parametrize("start", ["2024-12-02", "2024-11-29", "2024-01-02"])
def test_27_3_a8_a_window_under_252_sessions_exits_2_with_a_message(box, capsys, start):
    a = args(box)
    a[a.index("--start") + 1] = start
    before = snapshot(box)
    assert lg.main(a) == 2
    assert snapshot(box) == before                                    # no registry line either
    err = capsys.readouterr().err
    assert "252" in err and "Traceback" not in err and "loop_generate:" in err


# ---- A4: at most 3 a day, counted from the log -----------------------------------------------------------

def test_cap_three_a_day_and_a_rerun_adds_none(box, capsys):
    (box / "rules.yaml").write_text(WEEKLY, encoding="utf-8")
    assert lg.main(args(box)) == 0
    assert len(generated(box)) == 3 and len(log(box)) == 3
    before = snapshot(box)
    assert lg.main(args(box)) == lg.NOTHING
    assert snapshot(box) == before                                    # nothing written
    assert "cap is reached" in capsys.readouterr().out
    assert lg.main(args(box, day="2026-12-08")) == 0
    assert len(log(box)) > 3 and sum(d["date"] == "2026-12-08" for d in log(box)) <= 3


def test_a_second_run_the_same_day_adds_only_the_remainder(box):
    (box / "rules.yaml").write_text(WEEKLY, encoding="utf-8")
    seed = {"date": DAY, "rule": {"symbol": "SPY", "strategy": "buyhold"}, "key": "SPY hold", "leader": "x",
            "window": {"start": "2023-06-01", "end": "2024-12-02"}, "sharpe": 1.0, "total_return": 0.1,
            "max_drawdown": 0.1}
    (box / "log" / "generated.jsonl").write_text((json.dumps(seed) + "\n") * 2, encoding="utf-8")
    assert lg.main(args(box)) == 0
    assert len(generated(box)) == 1 and len(log(box)) == 3


def test_kept_rules_are_the_best_ranked(box):
    (box / "rules.yaml").write_text(WEEKLY, encoding="utf-8")
    assert lg.main(args(box)) == 0
    reg = trials.read(box / "log" / "trials.jsonl")
    best = sorted(reg, key=lambda d: (-d["gate"]["sharpe"], -d["gate"]["total_return"], d["key"]))[:3]
    assert {d["key"] for d in best} == {d["key"] for d in log(box)}


# ---- dedupe -------------------------------------------------------------------------------------

def test_drops_rules_in_the_generated_and_archive_files(box):
    (box / "generated.yaml").write_text(
        "- {symbol: QQQ, strategy: buyhold, vol_target: 0.10}\n- {symbol: QQQ, strategy: regime, regimes: [up-calm]}\n"
        "- {symbol: QQQ, strategy: regime, regimes: [up-volatile, up-calm]}\n"               # any order
        "- {strategy: regime, symbol: QQQ, regimes: [up-calm, down-calm]}\n", encoding="utf-8")
    (box / "generated-archive.yaml").write_text(
        "- {symbol: QQQ, strategy: buyhold, vol_target: 0.2, archived_on: '2026-12-06', reason: trails}\n"
        "- {symbol: QQQ, strategy: regime, regimes: [up-volatile, down-calm, up-calm], reason: trails}\n",
        encoding="utf-8")
    before = snapshot(box)
    assert lg.main(args(box)) == lg.NOTHING                          # every proposal is known
    assert snapshot(box) == before


# ---- 19.2: regime-tag signals, beside the neighbours, under the same cap ------------------------------------

def test_a1_regime_signals_are_proposed_written_and_counted_under_the_same_cap(box):
    (box / "generated.yaml").write_text("- {symbol: QQQ, strategy: buyhold, vol_target: 0.1}\n"
                                        "- {symbol: QQQ, strategy: buyhold, vol_target: 0.2}\n", encoding="utf-8")
    assert lg.main(args(box)) == 0                                   # only regime signals are left to propose
    new = generated(box)[2:]
    assert len(new) == 3 and all(r["strategy"] == "regime" and r["symbol"] == "QQQ" for r in new)
    assert all(r["regimes"] == sorted(r["regimes"]) and gen.checked(r) == r for r in new)
    cand_keys = {gen.key(c) for c in yaml.safe_load(CANDIDATES)}
    assert not any(gen.key(r) in cand_keys for r in new)              # A1: rules not in the candidates file
    reg = trials.read(box / "log" / "trials.jsonl")
    assert sorted(d["key"] for d in reg) == sorted(gen.key(r) for r in gen.regime_signals(yaml.safe_load(LEADER)))
    assert [d["key"] for d in log(box)] == [gen.key(r) for r in new]
    text = (box / "generated.yaml").read_text(encoding="utf-8")
    assert "regimes: [up-calm]" in text or "regimes: [up-calm, up-volatile]" in text
    assert lg.main(args(box)) == lg.NOTHING                          # the cap counts regime signals too


def test_neighbours_and_regime_signals_share_one_ranked_pool_and_the_cap(box):
    seed = {"date": DAY, "rule": {"symbol": "SPY", "strategy": "buyhold"}, "key": "SPY hold", "leader": "x",
            "window": {"start": "2023-06-01", "end": "2024-12-02"}, "sharpe": 1.0, "total_return": 0.1,
            "max_drawdown": 0.1}
    (box / "log" / "generated.jsonl").write_text((json.dumps(seed) + "\n") * 2, encoding="utf-8")
    assert lg.main(args(box)) == 0
    reg = trials.read(box / "log" / "trials.jsonl")
    kinds = {d["rule"]["strategy"] for d in reg}
    assert kinds == {"buyhold", "regime"}                             # both kinds scored together
    best = sorted(reg, key=lambda d: (-d["gate"]["sharpe"], -d["gate"]["total_return"], d["key"]))[0]
    assert len(generated(box)) == 1 and gen.key(generated(box)[0]) == best["key"] and len(log(box)) == 3


def test_appends_never_rewrites_the_generated_file(box):
    old = "# mine\n- {symbol: SPY, strategy: tsmom, months: 7}"         # no final newline
    (box / "generated.yaml").write_text(old, encoding="utf-8")
    assert lg.main(args(box)) == 0
    text = (box / "generated.yaml").read_text(encoding="utf-8")
    assert text.startswith(old + "\n") and len(generated(box)) == 4      # the old entry and 3 new


# ---- exit 2 and write-both-or-neither -----------------------------------------------------------------

@pytest.mark.parametrize("change", [
    lambda t, a: a.__setitem__(a.index("--date") + 1, "2026-13-01"),
    lambda t, a: a.__setitem__(a.index("--generated") + 1, str(lg.ROOT / "config" / "generated.yaml")),
    lambda t, a: a.__setitem__(a.index("--log") + 1, str(t / "generated.yaml")),
    lambda t, a: (t / "log" / "generated.jsonl").write_text("not json\n", encoding="utf-8"),
    lambda t, a: (t / "log" / "generated.jsonl").write_text("", encoding="utf-8"),
    lambda t, a: (t / "candidates.yaml").write_text("- {symbol: QQQ, strategy: nope}\n", encoding="utf-8"),
    lambda t, a: (t / "rules.yaml").write_text("symbol: QQQ\n", encoding="utf-8"),
    lambda t, a: (t / "log" / "trials.jsonl").write_text("{}\n", encoding="utf-8"),
    lambda t, a: a.__setitem__(a.index("--start") + 1, "2025-01-02"),
    lambda t, a: a.__setitem__(a.index(f"QQQ={t / 'qqq.csv'}"), f"QQQ={t / 'missing.csv'}"),
])
def test_bad_input_exits_2_and_writes_nothing(box, change, capsys):
    a = args(box)
    change(box, a)
    before = snapshot(box)
    assert lg.main(a) == 2
    assert snapshot(box) == before
    assert "loop_generate:" in capsys.readouterr().err


def test_a_failed_log_write_leaves_the_generated_file_as_it_was(box, monkeypatch):
    real = lg._append

    def boom(path, data):
        if str(path).endswith("generated.jsonl"):
            raise OSError("disk full")
        real(path, data)
    monkeypatch.setattr(lg, "_append", boom)
    assert lg.main(args(box)) == 2
    assert not (box / "generated.yaml").exists() and not (box / "log" / "generated.jsonl").exists()
    (box / "generated.yaml").write_text("- {symbol: SPY, strategy: tsmom, months: 7}\n", encoding="utf-8")
    before = (box / "generated.yaml").read_bytes()
    assert lg.main(args(box)) == 2
    assert (box / "generated.yaml").read_bytes() == before


# ---- A3: no holdout bar --------------------------------------------------------------------------

def test_a3_bars_into_the_holdout_are_clamped_and_the_window_ends_by_the_tuning_end(box):
    write_csv(box / "qqq.csv", end=date(2025, 6, 30), seed=0.0015)
    assert lg.main(args(box)) == 0
    for d in log(box) + trials.read(box / "log" / "trials.jsonl"):
        assert date.fromisoformat(d["window"]["end"]) <= holdout.TUNING_END
    for d in trials.read(box / "log" / "trials.jsonl"):
        assert all(date.fromisoformat(x) <= holdout.TUNING_END for x, _ in d["returns"])


def test_a3_a_holdout_bar_handed_to_the_generator_raises_and_nothing_is_written(box, monkeypatch, capsys):
    write_csv(box / "qqq.csv", end=date(2025, 6, 30), seed=0.0015)
    monkeypatch.setattr(lg, "load_tuning_bars", edata.load_bars_csv)       # a loader that forgot to clamp
    before = snapshot(box)
    assert lg.main(args(box)) == 2
    assert snapshot(box) == before
    assert "holdout" in capsys.readouterr().err


# ---- no git, no network --------------------------------------------------------------------------------

def test_reads_no_git_and_no_network():
    tree = ast.parse((ROOT / "scripts" / "loop_generate.py").read_text(encoding="utf-8"))
    names = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    names |= {n.module.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    assert not names & {"subprocess", "socket", "urllib", "requests", "http", "git"}
    gtree = ast.parse((ROOT / "engine" / "generator.py").read_text(encoding="utf-8"))
    assert not any(isinstance(n, ast.Call) and getattr(n.func, "id", "") == "open" for n in ast.walk(gtree))


# ---- 24.4: the candidates, generated and archive files and the rules go through the strict reader (A10) ----
@pytest.mark.parametrize("name", ["candidates.yaml", "generated.yaml", "generated-archive.yaml"])
@pytest.mark.parametrize("entry,word", [("- {symbol: QQQ, strategy: trend, months: 6, months: 7}\n", "months"),
                                        ("- {symbol: QQQ, strategy: trend, months: 010}\n", "010")])
def test_a_list_file_with_a_repeated_key_or_a_leading_zero_exits_2(box, capsys, name, entry, word):
    (box / name).write_text(entry, encoding="utf-8")
    before = snapshot(box)
    assert lg.main(args(box)) == 2
    assert snapshot(box) == before
    err = capsys.readouterr().err
    assert "loop_generate:" in err and word in err and name in err


@pytest.mark.parametrize("text,word", [("months: 6\nmonths: 7\n", "months"), ("months: 010\n", "010")])
def test_a_rules_file_with_a_repeated_key_or_a_leading_zero_exits_2(box, capsys, text, word):
    (box / "rules.yaml").write_text("symbol: QQQ\nstrategy: trend\nset_on: 2026-12-04\nreason: x\n" + text,
                                    encoding="utf-8")
    before = snapshot(box)
    assert lg.main(args(box)) == 2
    assert snapshot(box) == before
    assert word in capsys.readouterr().err


# ---- 24.4 fix: stored history still reads (A7); new proposals stay strict (A8) ---------------------------------
def test_an_archive_entry_with_an_unread_key_still_reads(box):
    (box / "generated-archive.yaml").write_text(
        "- {symbol: QQQ, strategy: buyhold, months: 6, archived_on: '2026-12-06', reason: trails, sessions: 40, "
        "return: 0.01, rule_in_force_return: 0.02}\n", encoding="utf-8")
    assert lg.main(args(box)) == 0


def test_a_generated_entry_with_an_unread_key_still_reads(box):
    (box / "generated.yaml").write_text("- {symbol: QQQ, strategy: buyhold, months: 6}\n", encoding="utf-8")
    assert lg.main(args(box)) == 0


def test_a_candidates_entry_with_an_unread_key_is_refused(box, capsys):
    (box / "candidates.yaml").write_text("- {symbol: QQQ, strategy: buyhold, months: 6}\n", encoding="utf-8")
    before = snapshot(box)
    assert lg.main(args(box)) == 2
    assert snapshot(box) == before
    assert "months" in capsys.readouterr().err

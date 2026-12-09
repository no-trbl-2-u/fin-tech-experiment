"""Archiving generated rules that trail the rule in force, and the floor (plan/19, chunk 19.4, acceptance A5).

Made-up forward files in a temporary folder: no network, no git, no market data.
"""
import ast
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import loop_archive as la  # noqa: E402
import loop_generate as lg  # noqa: E402

from engine import archive as arc  # noqa: E402
from engine import generator as gen  # noqa: E402
from engine import loop_log  # noqa: E402

DAY = "2027-02-01"
IN_FORCE = {"symbol": "QQQ", "strategy": "buyhold", "vol_target": 0.15}
RULES = "symbol: QQQ\nstrategy: buyhold\nvol_target: 0.15\nset_on: 2026-12-04\nset_by: claude\nreason: x\n"
A = {"symbol": "QQQ", "strategy": "buyhold", "vol_target": 0.1}
B = {"symbol": "QQQ", "strategy": "regime", "regimes": ["up-calm", "up-volatile"]}
C = {"symbol": "SPY", "strategy": "trend", "months": 7}


def dates(n):
    d, out = date(2026, 12, 3), []
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d.isoformat())
        d += timedelta(days=1)
    return out


def result(rule, ret, n, current=False, generated=False, ds=None):
    ds = ds or dates(n)
    r = {"rule": rule, "label": "x", "current": current, "total_return": ret,
         "curve": [[d, 2000.0] for d in ds]}
    if generated:
        r["generated"] = True
    return r


def forward(t, rows, n=40):
    doc = {"forward_start": "2026-12-03", "days": n, "results": rows}
    (t / "forward.json").write_text(json.dumps(doc), encoding="utf-8")


def gen_file(t, rules):
    (t / "generated.yaml").write_text("# header\n# two\n" + "".join(lg.entry(r) for r in rules), encoding="utf-8")


@pytest.fixture
def box(tmp_path):
    (tmp_path / "log").mkdir()
    (tmp_path / "paper_rules.yaml").write_text(RULES, encoding="utf-8")
    gen_file(tmp_path, [A, B, C])
    return tmp_path


def args(t, **kw):
    a = ["--forward", str(t / "forward.json"), "--rules", str(t / "paper_rules.yaml"),
         "--generated", str(t / "generated.yaml"), "--archive", str(t / "generated-archive.yaml"),
         "--decisions", str(t / "log" / "decisions.jsonl"), "--date", DAY]
    for k, v in kw.items():
        a += [f"--{k.replace('_', '-')}", v]
    return a


def snapshot(t):
    return {p.relative_to(t).as_posix(): p.read_bytes() for p in sorted(t.rglob("*")) if p.is_file()}


def generated(t):
    return yaml.safe_load((t / "generated.yaml").read_text(encoding="utf-8")) or []


def archive(t):
    p = t / "generated-archive.yaml"
    return (yaml.safe_load(p.read_text(encoding="utf-8")) or []) if p.exists() else []


def rows(n=40, a=-0.05, b=0.02, c=0.10, rif=0.01):
    return [result(IN_FORCE, rif, n, current=True), result(A, a, n, generated=True),
            result(B, b, n, generated=True), result(C, c, n, generated=True)]


# ---- when a rule is archived ---------------------------------------------------------------------

def test_archived_at_40_sessions_when_it_trails(box, capsys):
    forward(box, rows())
    assert la.MIN_SESSIONS == arc.MIN_SESSIONS == 40
    assert la.main(args(box)) == 0
    assert [loop_log.rule_key(r) for r in generated(box)] == [loop_log.rule_key(B), loop_log.rule_key(C)]
    [e] = archive(box)
    assert arc.rule_of(e) == A
    assert list(e)[-5:] == list(arc.FIELDS)
    assert e["archived_on"] == DAY and e["sessions"] == 40
    assert e["return"] == -0.05 and e["rule_in_force_return"] == 0.01
    assert "40 forward sessions" in e["reason"] and "-5.00%" in e["reason"] and "+1.00%" in e["reason"]
    assert "\n" not in e["reason"]
    out = capsys.readouterr().out
    assert "archived QQQ hold + vol target 10%" in out
    assert "floor: best archived rule QQQ hold + vol target 10% -5.00%" in out


def test_not_archived_at_39_sessions(box):
    forward(box, rows(n=39), n=39)
    before = snapshot(box)
    assert la.main(args(box)) == la.NOTHING
    assert snapshot(box) == before


def test_min_sessions_is_a_flag(box):
    forward(box, rows(n=39), n=39)
    assert la.main(args(box, min_sessions="39")) == 0


@pytest.mark.parametrize("a", [0.01, 0.02])                       # level, ahead
def test_not_archived_when_level_or_ahead(box, a):
    forward(box, rows(a=a))
    before = snapshot(box)
    assert la.main(args(box)) == la.NOTHING
    assert snapshot(box) == before


@pytest.mark.parametrize("which", ["rule", "rule in force"])
def test_a_null_figure_is_never_archived(box, which):
    r = rows()
    if which == "rule":
        r[1]["total_return"] = None
    else:
        r[0]["total_return"] = None
    forward(box, r)
    before = snapshot(box)
    assert la.main(args(box)) == la.NOTHING
    assert snapshot(box) == before


def test_no_result_or_other_dates_is_never_archived(box):
    r = rows()
    r[1]["curve"] = [[d, 2000.0] for d in dates(41)[1:]]            # 40 sessions, but not the same ones
    del r[3]                                                         # C: no result at all
    r[2]["total_return"] = -0.5
    r[2]["curve"] = r[2]["curve"][:39]
    forward(box, r)
    before = snapshot(box)
    assert la.main(args(box)) == la.NOTHING
    assert snapshot(box) == before


def test_the_rule_in_force_and_changed_decision_rules_are_never_archived(box):
    (box / "paper_rules.yaml").write_text("symbol: QQQ\nstrategy: buyhold\nvol_target: 0.1\nset_on: 2026-12-04\n"
                                          "reason: x\n", encoding="utf-8")          # A is the rule in force now
    loop_log.append(box / "log" / "decisions.jsonl", {
        "date": "2027-01-20", "action": "changed", "rule_before": C, "rule_after": A, "reason": "r",
        "forward_days": 30, "attempt_count": 200})
    r = [result(A, 0.01, 40, current=True), result(IN_FORCE, 0.5, 40), result(B, -0.5, 40, generated=True),
         result(C, -0.9, 40, generated=True)]
    forward(box, r)
    assert la.main(args(box)) == 0
    assert [arc.rule_of(e) for e in archive(box)] == [B]               # C was a changed line's old rule
    assert [loop_log.rule_key(x) for x in generated(box)] == [loop_log.rule_key(A), loop_log.rule_key(C)]


def test_a_missing_decisions_file_is_empty(box):
    forward(box, rows())
    assert not (box / "log" / "decisions.jsonl").exists()
    assert la.main(args(box)) == 0


# ---- move, never delete --------------------------------------------------------------------------

def test_move_semantics_and_the_archive_is_append_only_across_runs(box):
    forward(box, rows(a=-0.05, b=0.03, c=0.5))
    assert la.main(args(box)) == 0
    first = (box / "generated-archive.yaml").read_text(encoding="utf-8")
    assert first.startswith("# Generated rules moved out of generated.yaml")
    assert (box / "generated.yaml").read_text(encoding="utf-8").startswith("# header\n# two\n")   # comments kept
    forward(box, rows(n=60, a=0.0, b=-0.02, c=0.5), n=60)              # A is gone from generated: not judged again
    assert la.main(args(box, date="2027-03-01")) == 0
    second = (box / "generated-archive.yaml").read_text(encoding="utf-8")
    assert second.startswith(first)                                    # appended, nothing rewritten
    z = archive(box)
    assert [arc.rule_of(e) for e in z] == [A, B]
    assert [e["archived_on"] for e in z] == [DAY, "2027-03-01"]
    assert [loop_log.rule_key(x) for x in generated(box)] == [loop_log.rule_key(C)]
    # nothing deleted: every rule is in one of the two files
    keys = {loop_log.rule_key(x) for x in generated(box)} | {loop_log.rule_key(arc.rule_of(e)) for e in z}
    assert keys == {loop_log.rule_key(r) for r in (A, B, C)}


def test_the_forward_simulation_stops_scoring_an_archived_rule(box):
    import forward_sim
    (box / "candidates.yaml").write_text("- {symbol: SPY, strategy: buyhold}\n", encoding="utf-8")
    forward(box, rows())
    assert la.main(args(box)) == 0
    scored = [loop_log.rule_key(c[0]) for c in forward_sim.candidates(
        str(box / "candidates.yaml"), str(box / "paper_rules.yaml"), str(box / "generated.yaml")) if c[2:]]
    assert scored == [loop_log.rule_key(B), loop_log.rule_key(C)]


def test_the_registry_is_never_read_or_written():
    src = (ROOT / "scripts" / "loop_archive.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    names = {n.names[0].name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)} | \
            {a.name for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names}
    assert "trials" not in names and "subprocess" not in names and "urllib" not in names and "requests" not in names
    assert "git" not in {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}


def test_the_generator_never_proposes_an_archived_rule_again(box):
    forward(box, rows())
    assert la.main(args(box)) == 0
    _, known = lg.read_rules("archive", box / "generated-archive.yaml", missing_ok=True, archive=True)
    assert [gen.key(r) for r in known] == [gen.key(A)]
    proposals = gen.proposals(IN_FORCE)
    assert gen.key(A) in {gen.key(r) for r in proposals}              # a neighbour of the rule in force...
    assert gen.key(A) not in {gen.key(r) for r in gen.fresh(proposals, [IN_FORCE], generated(box), known)}


def test_the_generators_reader_refuses_another_archive_shape(tmp_path):
    p = tmp_path / "z.yaml"
    p.write_text("- {rule: {symbol: QQQ, strategy: buyhold}, archived_on: '2026-12-06'}\n", encoding="utf-8")
    with pytest.raises(lg.GenError, match="archive: entry 1"):
        lg.read_rules("archive", p, archive=True)


# ---- both or neither, exit codes -----------------------------------------------------------------

def test_both_files_or_neither(box, monkeypatch):
    forward(box, rows())
    before = snapshot(box)

    def boom(path, data):
        raise OSError("disk full")
    monkeypatch.setattr(la, "_write_new", boom)
    assert la.main(args(box)) == 2
    assert snapshot(box) == before                                   # the archive did not stay grown


def test_both_or_neither_with_an_existing_archive(box, monkeypatch):
    forward(box, rows())
    assert la.main(args(box)) == 0
    forward(box, rows(b=-0.5))
    before = snapshot(box)
    real = la._write_new
    calls = []

    def once(path, data):
        calls.append(path)
        if len(calls) == 1:
            raise OSError("disk full")
        return real(path, data)
    monkeypatch.setattr(la, "_write_new", once)
    assert la.main(args(box)) == 2
    assert snapshot(box) == before


# ---- 27.7 A14: the archive is written whole -----------------------------------------------------------------

def test_27_7_a14_a_partial_write_of_the_archive_leaves_it_byte_for_byte(box, monkeypatch, capsys):
    forward(box, rows())
    assert la.main(args(box)) == 0                                   # an archive with one entry
    forward(box, rows(b=-0.5))
    before = snapshot(box)
    real = la.os.fsync

    def boom(fd):
        raise OSError("disk full")                                   # after some bytes are written
    monkeypatch.setattr(la.os, "fsync", boom)
    assert la.main(args(box)) == 2
    monkeypatch.setattr(la.os, "fsync", real)
    assert snapshot(box) == before                                   # no half entry, no temporary file
    assert "unchanged" in capsys.readouterr().err
    assert la.main(args(box)) in (0, la.NOTHING)                     # the next run reads it


def test_27_7_a14_a_failed_write_of_a_new_archive_leaves_no_file(box, monkeypatch):
    forward(box, rows())
    before = snapshot(box)

    def boom(fd):
        raise OSError("disk full")
    monkeypatch.setattr(la.os, "fsync", boom)
    assert la.main(args(box)) == 2
    assert snapshot(box) == before


# ---- 27.7 A15: a rule archived once; a bad entry is a message ------------------------------------------------

def test_27_7_a15_a_rule_in_both_files_leaves_generated_with_no_second_entry(box, capsys):
    forward(box, rows(a=0.5))                                        # A does not trail now
    (box / "generated-archive.yaml").write_text(
        "- {symbol: QQQ, strategy: buyhold, vol_target: 0.1, archived_on: '2027-01-01', reason: r, sessions: 40, "
        "return: -0.05, rule_in_force_return: 0.01}\n", encoding="utf-8")
    archived_before = (box / "generated-archive.yaml").read_bytes()
    assert la.main(args(box)) == 0
    assert [loop_log.rule_key(r) for r in generated(box)] == [loop_log.rule_key(B), loop_log.rule_key(C)]
    assert (box / "generated-archive.yaml").read_bytes() == archived_before
    assert "already archived" in capsys.readouterr().out


def test_27_7_a15_a_stale_duplicate_beside_a_new_move_archives_only_the_new_one(box):
    forward(box, rows(a=-0.05, b=-0.5))
    (box / "generated-archive.yaml").write_text(
        "- {symbol: QQQ, strategy: buyhold, vol_target: 0.1, archived_on: '2027-01-01', reason: r, sessions: 40, "
        "return: -0.05, rule_in_force_return: 0.01}\n", encoding="utf-8")
    assert la.main(args(box)) == 0
    assert [loop_log.rule_key(r) for r in generated(box)] == [loop_log.rule_key(C)]
    assert [loop_log.rule_key(arc.rule_of(e)) for e in archive(box)] == [loop_log.rule_key(A), loop_log.rule_key(B)]


@pytest.mark.parametrize("key", ["set_on", "reason", "archived_on"])
def test_27_7_a15_a_generated_entry_with_a_meta_key_exits_2_naming_it(box, capsys, key):
    forward(box, rows())
    (box / "generated.yaml").write_text("- {symbol: QQQ, strategy: trend, months: 6, %s: x}\n" % key, encoding="utf-8")
    before = snapshot(box)
    assert la.main(args(box)) == 2
    assert snapshot(box) == before
    err = capsys.readouterr().err
    assert key in err and "generated" in err and "Traceback" not in err


@pytest.mark.parametrize("bad", [
    {"date": "2027-2-1"}, {"min_sessions": "0"}, {"forward": "nope.json"}, {"generated_entry": True},
    {"archive_entry": True}, {"forward_text": "not json"}, {"decisions_text": "garbage\n"},
    {"rules_text": "symbol: qqq\n"}, {"multi_line": True}, {"same_file": True}])
def test_bad_input_is_exit_2_with_nothing_written(box, bad, capsys):
    forward(box, rows())
    kw = {}
    if "date" in bad:
        kw["date"] = bad["date"]
    if "min_sessions" in bad:
        kw["min_sessions"] = bad["min_sessions"]
    if "forward" in bad:
        kw["forward"] = str(box / bad["forward"])
    if "generated_entry" in bad:
        (box / "generated.yaml").write_text("- {symbol: QQQ, strategy: nope}\n", encoding="utf-8")
    if "archive_entry" in bad:
        (box / "generated-archive.yaml").write_text("- {symbol: QQQ, strategy: buyhold, extra: 1}\n", encoding="utf-8")
    if "forward_text" in bad:
        (box / "forward.json").write_text(bad["forward_text"], encoding="utf-8")
    if "decisions_text" in bad:
        (box / "log" / "decisions.jsonl").write_text(bad["decisions_text"], encoding="utf-8")
    if "rules_text" in bad:
        (box / "paper_rules.yaml").write_text(bad["rules_text"], encoding="utf-8")
    if "multi_line" in bad:
        (box / "generated.yaml").write_text("- symbol: QQQ\n  strategy: buyhold\n  vol_target: 0.1\n", encoding="utf-8")
    if "same_file" in bad:
        kw["archive"] = str(box / "generated.yaml")
    before = snapshot(box)
    assert la.main(args(box, **kw)) == 2
    assert snapshot(box) == before
    assert "loop_archive: bad input" in capsys.readouterr().err


def test_never_writes_under_config(box):
    forward(box, rows())
    assert la.main(args(box, archive=str(ROOT / "config" / "generated-archive.yaml"))) == 2
    assert not (ROOT / "config" / "generated-archive.yaml").exists()


def test_a_missing_generated_file_is_nothing_to_archive(box):
    (box / "generated.yaml").unlink()
    forward(box, rows())
    assert la.main(args(box)) == la.NOTHING
    assert not (box / "generated.yaml").exists() and not (box / "generated-archive.yaml").exists()


# ---- the floor -----------------------------------------------------------------------------------

def test_the_floor_is_the_best_archived_return_and_none_when_empty(capsys, tmp_path):
    assert arc.floor([]) is None
    assert arc.floor_line([]) == "no archived rules yet"
    z = [arc.entry(A, "2027-01-01", {"why": "w", "sessions": 40, "return": -0.05, "rule_in_force_return": 0.0}),
         arc.entry(B, "2027-01-02", {"why": "w", "sessions": 40, "return": -0.01, "rule_in_force_return": 0.0}),
         arc.entry(C, "2027-01-03", {"why": "w", "sessions": 40, "return": -0.03, "rule_in_force_return": 0.0})]
    f = arc.floor(z)
    assert f["rule"] == B and f["return"] == -0.01 and f["label"] == "QQQ regime up-calm+up-volatile"
    assert arc.floor_line(z) == "floor: best archived rule QQQ regime up-calm+up-volatile -1.00%"
    p = tmp_path / "z.yaml"
    assert la.main(["--archive", str(p), "--floor-only"]) == 0
    assert capsys.readouterr().out.strip() == "loop_archive: no archived rules yet"
    p.write_text(la.dump(z), encoding="utf-8")
    assert la.main(["--archive", str(p), "--floor-only"]) == 0
    assert "floor: best archived rule QQQ regime up-calm+up-volatile -1.00%" in capsys.readouterr().out


def test_nothing_to_archive_still_prints_the_floor_and_why_each_stays(box, capsys):
    forward(box, rows(n=10), n=10)
    assert la.main(args(box)) == la.NOTHING
    out = capsys.readouterr().out
    assert "10 forward sessions, under 40" in out and "loop_archive: no archived rules yet" in out


def test_the_owners_40_is_written_where_a_reviewer_sees_it():
    assert arc.MIN_SESSIONS == 40 and "owner" in arc.__doc__ and "owner" in la.__doc__
    spec = (ROOT / "docs" / "specs" / "loop-log.md").read_text(encoding="utf-8")
    sec = spec[spec.index("## Archived generated rules"):]
    assert "owner confirmed 40" in sec


# ---- the daily-loop skill ------------------------------------------------------------------------

SKILL = (ROOT / ".claude" / "skills" / "daily-loop" / "SKILL.md").read_text(encoding="utf-8")
FLAT = " ".join(SKILL.split())


def test_skill_runs_the_archive_in_step_5_just_before_the_generator():
    s5 = FLAT[FLAT.index("5. **Scorecard"):FLAT.index("6. **Decide.**")]
    assert "scripts/loop_postmortem.py" in s5
    assert s5.index("scripts/loop_postmortem.py") < s5.index("PY scripts/loop_archive.py") \
        < s5.index("PY scripts/loop_generate.py")


def test_skill_archive_command_passes_every_flag_on_paper_config_files():
    cmd = re.search(r"`PY scripts/loop_archive\.py (--forward[^`]*)`", SKILL).group(1)
    assert " ".join(cmd.split()) == (
        "--forward <tmp>/forward.json --rules <pc>/paper_rules.yaml --generated <pc>/generated.yaml "
        "--archive <pc>/generated-archive.yaml --decisions <pc>/log/decisions.jsonl --date YYYY-MM-DD")
    have = {s for a in la.parser()._actions for s in a.option_strings}
    assert set(re.findall(r"--[a-z-]+", cmd)) <= have and "config/" not in cmd
    assert "`PY scripts/loop_archive.py --archive <pc>/generated-archive.yaml --floor-only`" in SKILL


def test_skill_names_the_exit_codes_and_carries_on():
    m = re.search(r"Archived generated rules \(plan spec 19, chunk 19\.4\)(.*?)(?=- Generated rules \(plan spec 19)",
                  FLAT)
    text = m.group(1)
    assert "Exit 0" in text and "Exit 10" in text and "that is normal" in text
    assert re.search(r"Exit 2: nothing was written[^.]*carry on", text)
    assert "never deleted" in text and "registry lines stay" in text


def test_skill_commits_both_files_in_step_7():
    s7 = FLAT[FLAT.index("7. **Write the log.**"):FLAT.index("8. **AI trader.**")]
    commit = re.search(r"Then commit `log/`.*?push `paper-config`", s7).group(0)
    assert "`generated.yaml`" in commit and "`generated-archive.yaml`" in commit


def test_skill_dashboard_marks_generated_rules_and_shows_the_floor_never_a_zero():
    s9 = FLAT[FLAT.index("9. **Dashboard.**"):FLAT.index("10. **Report**")]
    assert '"generated": true' in s9 and 'marked "generated"' in s9
    assert '"floor: best archived rule <label> <return>"' in s9
    assert '"no archived rules yet"' in s9 and "never as a zero" in s9


# ---- 24.4: the rules, generated and archive files go through the strict reader (A10) ----------------
@pytest.mark.parametrize("entry,word", [("- {symbol: QQQ, strategy: trend, months: 6, months: 7}\n", "months"),
                                        ("- {symbol: QQQ, strategy: trend, months: 010}\n", "010")])
@pytest.mark.parametrize("name", ["generated.yaml", "generated-archive.yaml"])
def test_a_list_file_with_a_repeated_key_or_a_leading_zero_is_exit_2(box, capsys, name, entry, word):
    forward(box, rows())
    (box / name).write_text(entry, encoding="utf-8")
    before = snapshot(box)
    assert la.main(args(box)) == 2
    assert snapshot(box) == before
    err = capsys.readouterr().err
    assert "loop_archive: bad input" in err and word in err


@pytest.mark.parametrize("text,word", [("months: 6\nmonths: 7\n", "months"), ("months: 010\n", "010")])
def test_a_rules_file_with_a_repeated_key_or_a_leading_zero_is_exit_2(box, capsys, text, word):
    forward(box, rows())
    (box / "paper_rules.yaml").write_text("symbol: QQQ\nstrategy: trend\nset_on: 2026-12-04\nreason: x\n" + text,
                                          encoding="utf-8")
    before = snapshot(box)
    assert la.main(args(box)) == 2
    assert snapshot(box) == before
    assert word in capsys.readouterr().err

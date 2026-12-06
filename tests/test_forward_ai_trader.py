"""The AI trader in the forward file and the scorecard's reading of it (plan/12, chunk 12.3, closes A2;
docs/specs/loop-log.md, "AI trader in the forward file"; docs/specs/ai-trader.md).

Made-up bars, made-up decision files and made-up forward dicts: no network, no git, no broker call, no
model call. Nothing is scored before 2026-12-03 and every decision is for a session on or after it, so
nothing is in the holdout. tests/test_forward_sim.py and tests/test_loop_scorecard.py are as they were.
"""
import copy
import json
import os
import sys
from datetime import date

import pytest
import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import forward_sim as fs  # noqa: E402
import loop_scorecard as sc  # noqa: E402

from engine import loop_log  # noqa: E402

from helpers import costs, relaxed_limits  # noqa: E402
from synth import weekdays, write_csv  # noqa: E402

RULE_KEYS = ["rule", "label", "current", "total_return", "max_drawdown", "benchmark_return",
             "benchmark_max_drawdown", "beats_return", "drawdown_ok", "fills", "refusals", "curve", "stressed",
             "fragile", "realised_pnl", "start_equity", "end_equity"]      # the last three since 14.5
TOP_KEYS = ["forward_start", "last_date", "days", "benchmark", "benchmark_series", "series", "results",
            "benchmark_curve", "benchmark_result", "costs_used", "cost_model", "opens", "baselines", "shadow"]
COSTS = dict(half_spread_bps=5.0, slippage_bps=5.0)          # not zero: a fill must cost what a rule's costs


def setup(tmp_path, forward_days=10, cost=None, limits=None, extra=()):
    """Bars for SPY and QQQ (and `extra`), a rule in use (QQQ hold), two candidates, limits and costs."""
    pytest.importorskip("exchange_calendars")               # a decision's session and open come from it
    ds = weekdays(date(2025, 6, 2), 400)
    ds = [d for d in ds if d < fs.FORWARD_START][-300:] + [d for d in ds if d >= fs.FORWARD_START][:forward_days]
    for sym, k in (("SPY", 1.0), ("QQQ", 1.5), *extra):
        write_csv(tmp_path / f"{sym}.csv", ds, [100 + k * i * 0.1 for i in range(len(ds))])
    (tmp_path / "c.yaml").write_text(yaml.safe_dump([{"symbol": "SPY", "strategy": "buyhold"},
                                                     {"symbol": "QQQ", "strategy": "trend_weekly", "weeks": 4}]))
    (tmp_path / "r.yaml").write_text("symbol: QQQ\nstrategy: buyhold\nset_on: 2026-12-04\nreason: x\n")
    (tmp_path / "lim.yaml").write_text(yaml.safe_dump(limits or relaxed_limits()))
    (tmp_path / "cost.yaml").write_text(yaml.safe_dump(costs(**(COSTS if cost is None else cost))))
    return [d for d in ds if d >= fs.FORWARD_START]


def log(tmp_path, *files, name="ai_trader"):
    """A decision folder. Each file is (session, targets), stamped one minute before a 14:30 UTC open."""
    folder = tmp_path / name
    folder.mkdir()
    for day, targets in files:
        (folder / f"{day.isoformat()}.json").write_text(json.dumps(
            {"session": day.isoformat(), "written_at": f"{day.isoformat()}T14:29:00Z", "targets": targets,
             "reason": "made up"}), encoding="utf-8")
    return folder


def run(tmp_path, folder=None, out="o.json"):
    argv = ["--now", "2027-06-01T00:00:00", "--bars-dir", str(tmp_path), "--out", str(tmp_path / out),
            "--candidates", str(tmp_path / "c.yaml"), "--rules", str(tmp_path / "r.yaml"), "--limits",
            str(tmp_path / "lim.yaml"), "--costs", str(tmp_path / "cost.yaml")]
    code = fs.main(argv + (["--ai-decisions", str(folder)] if folder is not None else []))
    return code, (tmp_path / out).read_text()


def ai_of(f):
    return [r for r in f["results"] if r.get("kind") == "ai_trader"]


def without_ai(f):
    """The file as text with the AI trader's entry and note taken out: what a run without the flag writes."""
    g = {k: v for k, v in f.items() if k != "ai_trader_note"}
    g["results"] = [r for r in f["results"] if r.get("kind") != "ai_trader"]
    return json.dumps(g, indent=1, default=str)


# ---- A2: the log is replayed as one more entry of `results` -------------------------------------

def test_a2_the_entry_is_the_last_result_with_a_rules_fields_and_a_decisions_count(tmp_path):
    fwd = setup(tmp_path)
    code, text = run(tmp_path, log(tmp_path, (fwd[1], {"QQQ": 0.6, "SPY": 0.3}), (fwd[4], {"SPY": 1})))
    f = json.loads(text)
    assert code == 0 and [r["label"] for r in f["results"]] == ["QQQ hold", "SPY hold", "QQQ weekly 4", "AI trader"]
    e = f["results"][-1]
    assert list(e) == ["kind", *RULE_KEYS, "decisions"]
    assert (e["kind"], e["rule"], e["label"], e["current"], e["decisions"]) == ("ai_trader", None, "AI trader", False, 2)
    assert list(e["stressed"]) == list(f["results"][0]["stressed"]) and e["fragile"] in (True, False, None)
    assert e["fills"] >= 3 and e["benchmark_return"] == f["results"][0]["benchmark_return"]
    for r in f["results"][:-1]:                              # a rule's entry gains no field
        assert list(r) == RULE_KEYS
    assert f["ai_trader_note"] is None


def test_a2_the_curve_has_the_benchmarks_dates_exactly(tmp_path):
    fwd = setup(tmp_path)
    _, text = run(tmp_path, log(tmp_path, (fwd[2], {"QQQ": 0.5})))
    f = json.loads(text)
    (e,) = ai_of(f)
    assert [p[0] for p in e["curve"]] == [p[0] for p in f["benchmark_curve"]] == [d.isoformat() for d in fwd]
    assert e["curve"][0][0] == "2026-12-03" and e["curve"][0][1] == fs.CAPITAL


def test_a2_same_capital_start_and_costs_as_a_rule(tmp_path):
    # All of the account in QQQ from the second forward day is what the rule "QQQ hold" does: it decides at
    # the first forward close and fills at the next open. Same engine, capital and costs: the same numbers.
    fwd = setup(tmp_path)
    _, text = run(tmp_path, log(tmp_path, (fwd[1], {"QQQ": 1})))
    f = json.loads(text)
    rule, (e,) = f["results"][0], ai_of(f)
    assert rule["label"] == "QQQ hold" and rule["fills"] == 1
    for k in RULE_KEYS[3:]:
        assert e[k] == rule[k], k
    (tmp_path / "cost.yaml").write_text(yaml.safe_dump(costs()))            # and the costs are really charged
    cheap = ai_of(json.loads(run(tmp_path, tmp_path / "ai_trader", "z.json")[1]))[0]
    assert cheap["total_return"] > e["total_return"] > e["stressed"]["total_return"]


def test_a2_the_governor_checks_its_orders_with_the_limits_file_as_for_a_rule(tmp_path):
    fwd = setup(tmp_path, limits=relaxed_limits(max_order_usd=100))         # a $2,000 buy is refused
    _, text = run(tmp_path, log(tmp_path, (fwd[1], {"QQQ": 1})))
    f = json.loads(text)
    rule, (e,) = f["results"][0], ai_of(f)
    assert rule["refusals"] >= 1 and rule["fills"] == 0
    assert (e["refusals"], e["fills"]) == (rule["refusals"], rule["fills"])
    assert all(p[1] == fs.CAPITAL for p in e["curve"])


def test_a2_a_missing_day_holds_and_an_empty_file_is_cash(tmp_path):
    fwd = setup(tmp_path, cost={})
    _, text = run(tmp_path, log(tmp_path, (fwd[1], {"QQQ": 1}), (fwd[5], {})))
    (e,) = ai_of(json.loads(text))
    eq = [p[1] for p in e["curve"]]
    assert eq[0] == fs.CAPITAL and eq[4] > eq[1]             # held through the days with no file
    assert eq[5] == eq[6] == eq[-1] and e["fills"] == 2 and e["decisions"] == 2      # sold at fwd[5]'s open


def test_a2_a_file_for_the_first_forward_day_is_never_used(tmp_path):
    fwd = setup(tmp_path)
    _, text = run(tmp_path, log(tmp_path, (fwd[0], {"SPY": 1}), (fwd[2], {"SPY": 1})))
    f = json.loads(text)
    (e,) = ai_of(f)
    assert e["decisions"] == 1 and e["fills"] == 1
    assert e["curve"][0][1] == e["curve"][1][1] == fs.CAPITAL and e["curve"][2][1] != fs.CAPITAL
    assert f["ai_trader_note"] == (f"1 decision file not replayed: {fwd[0].isoformat()} "
                                   f"(the first forward day, which has no close before it)")


def test_a2_a_file_for_a_session_after_the_last_bar_is_left_out_and_named(tmp_path):
    fwd = setup(tmp_path)
    later = weekdays(fwd[-1], 2)[1]
    _, text = run(tmp_path, log(tmp_path, (fwd[1], {"SPY": 1}), (later, {"IWM": 1})))      # IWM has no bars
    f = json.loads(text)
    (e,) = ai_of(f)
    assert e["decisions"] == 1
    assert f["ai_trader_note"] == f"1 decision file not replayed: {later.isoformat()} (after the last forward day)"


def test_a2_a_symbol_no_rule_holds_is_loaded_and_listed(tmp_path):
    fwd = setup(tmp_path, extra=(("IWM", 0.5),))
    _, text = run(tmp_path, log(tmp_path, (fwd[1], {"IWM": 0.5, "SPY": 0.5})))
    f = json.loads(text)
    assert ai_of(f) and list(f["series"]) == ["SPY", "QQQ", "IWM"] and list(f["opens"])[:3] == ["SPY", "QQQ", "IWM"]
    assert f["series"]["IWM"] == {"symbol": "IWM", "feed": "unknown", "adjustment": "unknown", "dividends": None}


def test_a2_the_same_inputs_give_the_same_bytes(tmp_path):
    fwd = setup(tmp_path)
    folder = log(tmp_path, (fwd[1], {"QQQ": 0.6, "SPY": 0.3}))
    assert run(tmp_path, folder)[1] == run(tmp_path, folder, "again.json")[1]


# ---- without the flag, and everything but the entry with it -------------------------------------

def test_without_the_flag_there_is_no_ai_key_and_with_it_every_other_byte_is_the_same(tmp_path):
    fwd = setup(tmp_path)
    _, plain = run(tmp_path, None, "plain.json")
    assert list(json.loads(plain)) == TOP_KEYS and "ai_trader" not in plain
    _, text = run(tmp_path, log(tmp_path, (fwd[1], {"QQQ": 0.6, "SPY": 0.3})))
    f = json.loads(text)
    i = TOP_KEYS.index("costs_used")
    assert list(f) == TOP_KEYS[:i] + ["ai_trader_note"] + TOP_KEYS[i:] and list(f)[-1] == "shadow"
    assert without_ai(f) == plain


# ---- a bad log never costs the rules their results ----------------------------------------------

def refused(tmp_path, folder, forward_days=10, extra=()):
    """Run with a log that cannot be scored: exit 0, no entry, the rules as without the flag. Returns the note."""
    code, text = run(tmp_path, folder)
    f = json.loads(text)
    assert code == 0 and ai_of(f) == []
    assert without_ai(f) == run(tmp_path, None, "plain.json")[1]
    assert len(f["results"]) == (3 if forward_days else 0)
    note = f["ai_trader_note"]
    assert isinstance(note, str) and note and "\n" not in note
    return note


def test_a_folder_that_is_not_there_gives_no_entry_and_a_note(tmp_path):
    setup(tmp_path)
    note = refused(tmp_path, tmp_path / "nowhere")
    assert note.startswith("decision log refused: dir: ") and "is not a folder" in note


def test_an_empty_folder_gives_no_entry_and_a_note(tmp_path):
    setup(tmp_path)
    assert refused(tmp_path, log(tmp_path)) == "no decision file in the folder"


def test_a_refused_file_gives_no_entry_and_a_note_naming_it(tmp_path):
    fwd = setup(tmp_path)
    folder = log(tmp_path, (fwd[1], {"QQQ": 1}), (fwd[2], {"QQQ": 1.5}))    # a share above 1
    assert refused(tmp_path, folder).startswith(f"decision log refused: {fwd[2].isoformat()}.json: targets: QQQ")


def test_a_late_file_gives_no_entry_and_a_note(tmp_path):
    fwd = setup(tmp_path)
    folder = log(tmp_path, (fwd[1], {"QQQ": 1}))
    late = {"session": fwd[2].isoformat(), "written_at": f"{fwd[2].isoformat()}T14:30:00Z", "targets": {"SPY": 1},
            "reason": "made up, written at the open"}
    (folder / f"{fwd[2].isoformat()}.json").write_text(json.dumps(late))
    assert refused(tmp_path, folder).startswith(f"decision log refused: {fwd[2].isoformat()}.json: written_at")


def test_a_file_that_is_not_a_decision_gives_no_entry_and_a_note(tmp_path):
    fwd = setup(tmp_path)
    folder = log(tmp_path, (fwd[1], {"QQQ": 1}))
    (folder / "notes.txt").write_text("not a decision")
    assert refused(tmp_path, folder).startswith("decision log refused: notes.txt: file")


def test_the_blocked_symbol_is_refused_before_any_bar_is_read(tmp_path):
    fwd = setup(tmp_path)
    blocked = "".join(("A", "N", "T"))
    note = refused(tmp_path, log(tmp_path, (fwd[1], {blocked: 0.1})))
    assert note.startswith(f"decision log refused: {fwd[1].isoformat()}.json: targets: {blocked}: always blocked")


def test_a_symbol_with_no_bars_gives_no_entry_and_a_note(tmp_path):
    fwd = setup(tmp_path)
    assert refused(tmp_path, log(tmp_path, (fwd[1], {"QQQ": 0.5}), (fwd[3], {"IWM": 0.5}))) == "IWM: no bars file that can be read"


def test_a_symbol_with_other_forward_days_gives_no_entry_and_leaves_no_trace(tmp_path):
    fwd = setup(tmp_path)                                    # DIA: a symbol no baseline loads (15.3: IWM is one's)
    write_csv(tmp_path / "DIA.csv", fwd[:-1], [50 + i for i in range(len(fwd) - 1)])       # a day short
    folder = log(tmp_path, (fwd[1], {"DIA": 0.5}))
    assert refused(tmp_path, folder) == "DIA: its forward dates are not the benchmark's"
    f = json.loads((tmp_path / "o.json").read_text())
    assert "DIA" not in f["series"] and "DIA" not in f["opens"]


def test_a_symbol_fetched_with_another_adjustment_gives_no_entry_and_a_note(tmp_path):
    fwd = setup(tmp_path, extra=(("IWM", 0.5),))
    (tmp_path / "IWM.meta.json").write_text(json.dumps({"symbol": "IWM", "feed": "iex", "adjustment": "raw"}))
    note = refused(tmp_path, log(tmp_path, (fwd[1], {"IWM": 0.5})))
    assert note == "IWM: its bars' adjustment is 'raw', the benchmark's is 'unknown'"


def test_only_a_file_for_the_first_forward_day_gives_no_entry(tmp_path):
    fwd = setup(tmp_path)
    note = refused(tmp_path, log(tmp_path, (fwd[0], {"SPY": 1})))
    assert note.startswith("no decision file can be replayed yet: 1 decision file not replayed: 2026-12-03 (")


def test_no_forward_days_gives_no_entry_and_a_note(tmp_path):
    setup(tmp_path, forward_days=0)
    folder = log(tmp_path, (date(2026, 12, 4), {"SPY": 1}))
    assert refused(tmp_path, folder, forward_days=0) == "no forward days yet"
    f = json.loads((tmp_path / "o.json").read_text())
    assert list(f) == [k for k in TOP_KEYS[:7]] + ["ai_trader_note"] + TOP_KEYS[9:]       # no curve, no result


def test_the_command_line_says_whether_the_ai_trader_was_scored(tmp_path, capsys):
    fwd = setup(tmp_path)
    run(tmp_path, None, "plain.json")
    plain = capsys.readouterr().out
    assert "AI trader" not in plain and "3 rules scored" in plain
    run(tmp_path, log(tmp_path, (fwd[1], {"QQQ": 1})))
    out = capsys.readouterr().out
    assert "3 rules scored" in out and "    AI trader: scored\n" in out and "    AI trader:" in out
    run(tmp_path, log(tmp_path, name="empty"))
    assert "    AI trader: not scored (no decision file in the folder)\n" in capsys.readouterr().out


# ---- the scorecard reads the file ---------------------------------------------------------------

def test_forward_sim_then_the_scorecard_exit_0_and_the_scorecard_is_what_it_is_without_the_entry(tmp_path, capsys):
    fwd = setup(tmp_path)
    for sym in ("SPY", "QQQ"):                              # what fetch_bars.py records beside each CSV
        (tmp_path / f"{sym}.meta.json").write_text(json.dumps({"symbol": sym, "feed": "iex", "adjustment": "all"}))
    code, text = run(tmp_path, log(tmp_path, (fwd[1], {"QQQ": 0.6, "SPY": 0.3}), (fwd[4], {"SPY": 1})))
    assert code == 0 and len(ai_of(json.loads(text))) == 1
    run(tmp_path, None, "plain.json")
    qqq, spy = {"symbol": "QQQ", "strategy": "buyhold"}, {"symbol": "SPY", "strategy": "buyhold"}
    (tmp_path / "d.jsonl").write_text(json.dumps(
        {"date": fwd[2].isoformat(), "action": "changed", "rule_before": spy, "rule_after": qqq,
         "reason": "made up", "forward_days": 3, "attempt_count": 31}) + "\n")
    cards = []
    for name in ("o", "plain"):
        assert sc.main(["--decisions", str(tmp_path / "d.jsonl"), "--forward", str(tmp_path / f"{name}.json"),
                        "--out", str(tmp_path / f"card-{name}.json")]) == 0
        cards.append(json.loads((tmp_path / f"card-{name}.json").read_bytes()))
    assert rules_only(cards[0]) == rules_only(cards[1]) and capsys.readouterr().err == ""
    card = cards[0]
    assert list(card) == ["schema", "forward", "totals", "luck", "changes", "baselines", "ai_trader", "shadow"]
    assert card["schema"] == 3                                    # `shadow` since 18.8: forward_sim.py writes one
    assert card["luck"]["label"] == "QQQ hold" and card["changes"][0]["status"] == "scored"
    # 12.5: the real writer's entry fills the scorecard's own section; without the flag it reads not tracked
    e = ai_of(json.loads(text))[0]
    ai = card["ai_trader"]
    assert (ai["tracked"], ai["label"], ai["days"], ai["decisions"]) == (True, "AI trader", 10, 2)
    assert (ai["fills"], ai["refusals"], ai["note"]) == (e["fills"], e["refusals"], None)
    assert ai["forward_return"] == round(e["curve"][-1][1] / e["curve"][0][1] - 1, 6)
    assert ai["ahead"] is (ai["forward_return"] > ai["benchmark_return"])                # these bars have dividends
    assert cards[1]["ai_trader"] == {"tracked": False, "label": "AI trader", "days": None, "decisions": None,
                                     "forward_return": None, "benchmark_return": None, "ahead": None, "fills": None,
                                     "refusals": None, "note": "not in the forward file"}


def rules_only(card):
    """The scorecard's text without its `ai_trader` section (12.5): the sections that are about the rules."""
    return sc.dumps({k: v for k, v in card.items() if k != "ai_trader"})


QQQ = {"symbol": "QQQ", "strategy": "buyhold"}
WEEKLY = {"symbol": "QQQ", "strategy": "trend_weekly", "weeks": 26}
TREND = {"symbol": "SPY", "strategy": "trend"}
FIVE_DAYS = ["2026-12-03", "2026-12-04", "2026-12-07", "2026-12-08", "2026-12-09"]


def _series(sym):
    return {"symbol": sym, "feed": "iex", "adjustment": "all", "dividends": True}


def made_up(current=0):
    """A forward dict with three rules, the one at `current` in use (None: no rule is marked)."""
    eqs = [(QQQ, [2000, 2000, 2100, 2200, 2310]), (WEEKLY, [2000, 1000, 1000, 1100, 1210]),
           (TREND, [2000, 2000, 2000, 1900, 1800])]
    return {"forward_start": "2026-12-03", "last_date": FIVE_DAYS[-1], "days": 5, "benchmark": "SPY",
            "benchmark_series": _series("SPY"), "series": {"SPY": _series("SPY"), "QQQ": _series("QQQ")},
            "results": [{"rule": r, "label": "x", "current": i == current, "curve": [[d, e] for d, e in zip(FIVE_DAYS, eq)]}
                        for i, (r, eq) in enumerate(eqs)],
            "benchmark_curve": [[d, e] for d, e in zip(FIVE_DAYS, [2000, 4000, 4000, 4000, 4200])],
            "baselines": [{"id": "spy-trend", "label": "SPY trend", "status": "ran",
                           "curve": [[d, e] for d, e in zip(FIVE_DAYS, [2000, 2000, 2050, 2100, 2150])]}]}


def with_ai(f, eq=(2000, 2000, 2500, 3000, 9000), **over):
    """`f` with an AI trader entry as forward_sim.py writes it, far ahead of every rule."""
    g = copy.deepcopy(f)
    g["results"].append({"kind": "ai_trader", "rule": None, "label": "AI trader", "current": False,
                         "total_return": 3.5, "fills": 2, "curve": [[d, e] for d, e in zip(FIVE_DAYS, eq)],
                         "decisions": 2, **over})
    g["ai_trader_note"] = None
    return g


def line(day, before, after, n=31):
    return {"date": day, "action": "kept" if loop_log.rule_key(before) == loop_log.rule_key(after) else "changed",
            "rule_before": before, "rule_after": after, "reason": "made up", "forward_days": 1, "attempt_count": n}


LINES = {"none": [], "kept": [line("2026-12-03", QQQ, QQQ)],
         "changed": [line("2026-12-03", QQQ, QQQ), line("2026-12-04", QQQ, WEEKLY, 32)],
         "last-day": [line("2026-12-09", QQQ, TREND)],
         "not-tracked": [line("2026-12-04", {"symbol": "QQQ", "strategy": "tsmom"}, WEEKLY)]}


@pytest.mark.parametrize("name", sorted(LINES))
def test_every_section_is_byte_for_byte_the_same_with_and_without_the_entry(name):
    # Every section but the scorecard's own `ai_trader` (12.5), which is the one place the entry and note are read.
    for current in (0, 1, None):
        f = made_up(current)
        want = rules_only(sc.score(LINES[name], f))
        assert rules_only(sc.score(LINES[name], with_ai(f))) == want
        assert rules_only(sc.score(LINES[name], with_ai(f, current=True))) == want     # never the rule in use
        g = with_ai(f)
        g["results"].insert(0, g["results"].pop())                                    # wherever it sits
        assert rules_only(sc.score(LINES[name], g)) == want
        g["ai_trader_note"] = "1 decision file not replayed: 2026-12-03 (made up)"     # the note changes none of them
        assert rules_only(sc.score(LINES[name], g)) == want


def test_the_rule_in_use_comes_from_rule_entries_only():
    f = with_ai(made_up(None), current=True)                 # no rule is marked; the AI entry (wrongly) is
    assert sc.rule_in_use([], f)[0] is None
    card = sc.score([], f)
    assert card["luck"]["rule"] is None and card["baselines"]["rule"] is None
    assert card["baselines"]["entries"][0]["ahead"] is None
    f = with_ai(made_up(1), current=True)
    card = sc.score([], f)
    assert card["luck"]["rule"] == WEEKLY and card["baselines"]["rule"] == WEEKLY
    assert card["luck"]["forward_return"] == -0.395          # the weekly rule's curve, not the AI trader's


def test_load_forward_takes_the_entry_in_and_answers_rules_only():
    ds, bench, curves = sc.load_forward(with_ai(made_up()))
    assert ds == FIVE_DAYS and len(curves) == 3
    assert curves == sc.load_forward(made_up())[2]
    assert [sc.is_ai(r) for r in with_ai(made_up())["results"]] == [False, False, False, True]


def test_score_leaves_a_file_with_the_entry_alone():
    f = with_ai(made_up())
    before = copy.deepcopy(f)
    sc.score(LINES["changed"], f)
    assert f == before


BAD = [
    ("results[3].curve", with_ai(made_up(), eq=(2000, 2000, 2500, 3000))),                 # a day short
    ("results[3].curve", with_ai(made_up(), curve=[[d, 2000] for d in ["2026-12-02"] + FIVE_DAYS[1:]])),
    ("results[3].curve", with_ai(made_up(), curve="none")),
    ("results[3].curve", with_ai(made_up(), eq=(2000, 2000, 0, 3000, 9000))),
    ("results[3].rule", with_ai(made_up(), rule=QQQ)),                                    # a rule is not the AI trader
    ("results[4]", with_ai(with_ai(made_up()))),
    ("results[3].rule", with_ai(made_up(), kind="ai")),                                   # any other kind is read as a rule
    ("results[3].curve", {**made_up(), "results": made_up()["results"] + [{"kind": "ai_trader", "rule": None}]}),
    ("results[3].rule", {**made_up(), "results": made_up()["results"] + [{"kind": "ai_trader", "curve": []}]}),
]


@pytest.mark.parametrize("field, f", BAD, ids=[f"{i}-{b[0]}" for i, b in enumerate(BAD)])
def test_a_bad_ai_entry_is_refused_by_field_name(field, f):
    with pytest.raises(sc.ScorecardError) as e:
        sc.score([], f)
    assert str(e.value).startswith(field + ":")


def test_cli_a_bad_ai_entry_exits_two_and_writes_nothing(tmp_path, capsys):
    (tmp_path / "f.json").write_text(json.dumps(with_ai(made_up(), eq=(2000, 2000, 2500, 3000))))
    assert sc.main(["--decisions", str(tmp_path / "none.jsonl"), "--forward", str(tmp_path / "f.json"),
                    "--out", str(tmp_path / "card.json")]) == 2
    assert capsys.readouterr().err.startswith("loop_scorecard: bad input: results[3].curve")
    assert not (tmp_path / "card.json").exists()

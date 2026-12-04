"""Scorecard of the daily loop's rule changes (plan/08, chunk 08.2; docs/specs/loop-log.md "Scorecard").

Made-up decision lines and forward dicts only: no network, no market data, nothing in the holdout.
"""
import json
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import loop_scorecard as sc  # noqa: E402

from engine import loop_log  # noqa: E402

QQQ = {"symbol": "QQQ", "strategy": "buyhold"}
WEEKLY = {"symbol": "QQQ", "strategy": "trend_weekly", "weeks": 26}
TREND = {"symbol": "SPY", "strategy": "trend"}                       # 10 months by default
TREND_10 = {"symbol": "SPY", "strategy": "trend", "months": 10}      # the same rule, default written out
MOM = {"symbol": "QQQ", "strategy": "tsmom"}                         # in no forward file below


def days(n, start=date(2026, 12, 3)):
    """n weekdays from the forward start, as ISO strings. 2026-12-03 is a Thursday."""
    out, d = [], start
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d.isoformat())
        d += timedelta(days=1)
    return out


def series(symbol, adjustment="all", feed="iex"):
    """One price series as scripts/forward_sim.py describes it (08.4). `adjustment` None is unknown."""
    if adjustment is None:
        return {"symbol": symbol, "feed": "unknown", "adjustment": "unknown", "dividends": None}
    return {"symbol": symbol, "feed": feed, "adjustment": adjustment, "dividends": adjustment in ("dividend", "all")}


def forward(curves, bench, ds=None, symbol="SPY", adjustment="all"):
    """A forward file as scripts/forward_sim.py writes it, with only the fields the scorecard reads
    plus two it must ignore. `curves` is [(rule, [equity...])]; `bench` is the benchmark's equities.
    Every symbol's bars were fetched with `adjustment` (default: with dividends); "old" leaves the
    two series fields out, as a file written before 08.4 does."""
    ds = ds or days(len(bench))
    res = [{"rule": r, "label": "x", "current": i == 0, "total_return": 9.99, "fills": 1,
            "curve": [[d, e] for d, e in zip(ds, eq)]} for i, (r, eq) in enumerate(curves)]
    out = {"forward_start": "2026-12-03", "last_date": ds[-1] if ds else None, "days": len(ds),
           "benchmark": symbol, "results": res}
    if adjustment != "old":
        out["benchmark_series"] = series(symbol, adjustment)
        out["series"] = {s: series(s, adjustment) for s in sorted({symbol} | {r["symbol"] for r, _ in curves})}
    if ds:
        out["benchmark_curve"] = [[d, e] for d, e in zip(ds, bench)]
    return out


def line(day, before, after, n=31):
    return {"date": day, "action": "kept" if loop_log.rule_key(before) == loop_log.rule_key(after) else "changed",
            "rule_before": before, "rule_after": after, "reason": "made up", "forward_days": 1, "attempt_count": n}


# Five days: 12-03 Thu, 12-04 Fri, 12-07 Mon, 12-08 Tue, 12-09 Wed.
FIVE = forward([(QQQ, [2000, 2000, 2100, 2200, 2310]),
                (WEEKLY, [2000, 1000, 1000, 1100, 1210]),
                (TREND, [2000, 2000, 2000, 1900, 1800])],
               [2000, 4000, 4000, 4000, 4200])


# ---- A2: one change, scored -------------------------------------------------------------------

def test_one_change_gets_three_returns_and_helped():
    out = sc.score([line("2026-12-04", QQQ, WEEKLY)], FIVE)
    (c,) = out["changes"]
    assert c["date"] == "2026-12-04" and c["status"] == "scored"
    assert (c["from_date"], c["to_date"], c["days_scored"]) == ("2026-12-04", "2026-12-09", 3)
    assert c["new_rule"] == {"rule": WEEKLY, "label": "QQQ weekly 26", "status": "tracked", "return": 0.21}
    assert c["old_rule"] == {"rule": QQQ, "label": "QQQ hold", "status": "tracked", "return": 0.155}
    assert c["benchmark"] == {"symbol": "SPY", "return": 0.05}
    assert c["helped"] is True and c["beat_benchmark"] is True


def test_return_is_a_ratio_of_two_curve_points_not_total_return():
    # WEEKLY lost 39.5% since the forward start but gained 21% since the change on 12-04.
    out = sc.score([line("2026-12-04", QQQ, WEEKLY)], FIVE)
    assert out["changes"][0]["new_rule"]["return"] == 0.21
    assert "9.99" not in json.dumps(out)                    # the file's total_return is never read


def test_helped_is_strict_and_false_is_a_real_answer():
    f = forward([(QQQ, [2000, 2000, 2200]), (WEEKLY, [2000, 1000, 1100]), (TREND, [2000, 2000, 2100])],
                [2000, 2000, 2200])
    tie = sc.score([line("2026-12-04", QQQ, WEEKLY)], f)["changes"][0]
    assert tie["new_rule"]["return"] == tie["old_rule"]["return"] == 0.1
    assert tie["helped"] is False and tie["beat_benchmark"] is False       # equal is not better
    worse = sc.score([line("2026-12-04", QQQ, TREND)], f)["changes"][0]
    assert worse["status"] == "scored" and worse["helped"] is False
    assert sc.score([line("2026-12-04", QQQ, TREND)], f)["totals"]["changes_helped"] == 0


def test_benchmark_symbol_comes_from_the_file():
    f = forward([(QQQ, [2000, 2100]), (WEEKLY, [2000, 2200])], [2000, 2020], symbol="VTI")
    out = sc.score([line("2026-12-03", QQQ, WEEKLY)], f)
    assert out["forward"]["benchmark"] == "VTI"
    assert out["changes"][0]["benchmark"] == {"symbol": "VTI", "return": 0.01}


# ---- not tracked ------------------------------------------------------------------------------

def test_old_rule_without_a_curve_reads_not_tracked():
    out = sc.score([line("2026-12-04", MOM, WEEKLY)], FIVE)
    c = out["changes"][0]
    assert c["status"] == "not tracked"
    assert c["old_rule"]["status"] == "not tracked" and c["old_rule"]["return"] is None
    assert c["new_rule"]["status"] == "tracked" and c["new_rule"]["return"] == 0.21
    assert c["helped"] is None                              # unknown, not "did not help"
    assert c["beat_benchmark"] is True                      # the new rule and the benchmark are both known
    assert c["days_scored"] == 3
    t = out["totals"]
    assert (t["changes_made"], t["changes_scored"], t["changes_not_tracked"], t["changes_helped"]) == (1, 0, 1, 0)


def test_new_rule_without_a_curve_reads_not_tracked():
    c = sc.score([line("2026-12-04", QQQ, MOM)], FIVE)["changes"][0]
    assert c["status"] == "not tracked"
    assert c["new_rule"]["status"] == "not tracked" and c["new_rule"]["return"] is None
    assert c["old_rule"]["return"] == 0.155
    assert c["helped"] is None and c["beat_benchmark"] is None
    assert c["benchmark"]["return"] == 0.05


def test_not_tracked_is_never_zero():
    text = json.dumps(sc.score([line("2026-12-04", MOM, WEEKLY)], FIVE)["changes"][0]["old_rule"])
    assert "0.0" not in text and '"return": null' in text


# ---- not scored yet ---------------------------------------------------------------------------

@pytest.mark.parametrize("day", ["2026-12-09",       # the curve's last day: no day after it yet
                                 "2026-12-10",       # after the curve's last day
                                 "2026-12-02"])      # before the curve's first day: no base point
def test_change_with_no_days_after_it_is_not_scored_yet(day):
    out = sc.score([line(day, QQQ, WEEKLY)], FIVE)
    c = out["changes"][0]
    assert c["status"] == "not scored yet" and c["days_scored"] == 0
    assert c["helped"] is None and c["beat_benchmark"] is None
    assert c["new_rule"] == {"rule": WEEKLY, "label": "QQQ weekly 26", "status": "tracked", "return": None}
    assert c["old_rule"]["return"] is None and c["benchmark"]["return"] is None
    assert c["to_date"] is None
    t = out["totals"]
    assert (t["changes_made"], t["changes_scored"], t["changes_not_scored_yet"], t["changes_not_tracked"],
            t["changes_helped"]) == (1, 0, 1, 0, 0)


def test_not_scored_yet_still_says_which_rule_has_no_curve():
    c = sc.score([line("2026-12-09", MOM, WEEKLY)], FIVE)["changes"][0]
    assert c["status"] == "not scored yet"                  # counted once, under not scored yet
    assert c["old_rule"]["status"] == "not tracked"


def test_change_on_a_non_trading_day_starts_from_the_close_before_it():
    sat = sc.score([line("2026-12-05", QQQ, WEEKLY)], FIVE)["changes"][0]       # a Saturday
    fri = sc.score([line("2026-12-04", QQQ, WEEKLY)], FIVE)["changes"][0]
    assert sat["status"] == "scored" and sat["from_date"] == "2026-12-04" and sat["days_scored"] == 3
    assert sat["date"] == "2026-12-05"
    for k in ("new_rule", "old_rule", "benchmark", "helped", "beat_benchmark", "to_date"):
        assert sat[k] == fri[k]


def test_forward_file_with_no_days_scores_nothing():
    f = forward([], [])
    assert "benchmark_curve" not in f and f["last_date"] is None
    out = sc.score([line("2026-12-04", QQQ, WEEKLY)], f)
    assert out["changes"][0]["status"] == "not scored yet"
    assert out["totals"]["forward_days"] == 0 and out["totals"]["too_few_days"] is True


# ---- two results, one key ---------------------------------------------------------------------

def test_two_results_sharing_a_key_are_one_curve():
    eq = [2000, 2000, 2000, 1900, 1800]
    f = forward([(QQQ, [2000, 2000, 2100, 2200, 2310]), (TREND, eq), (TREND_10, eq)], [2000] * 5)
    for new in (TREND, TREND_10, {"months": 10, "strategy": "trend", "symbol": "SPY", "weeks": 4}):
        c = sc.score([line("2026-12-04", QQQ, new)], f)["changes"][0]
        assert c["status"] == "scored" and c["new_rule"]["return"] == -0.1
        assert c["new_rule"]["label"] == "SPY trend 10m" and c["helped"] is False


def test_two_results_sharing_a_key_with_different_curves_are_refused():
    f = forward([(TREND, [2000, 2100]), (TREND_10, [2000, 2200])], [2000, 2000])
    with pytest.raises(sc.ScorecardError, match="SPY trend 10m"):
        sc.score([], f)


# ---- A3: totals with zero, one and several changes --------------------------------------------

def test_totals_with_zero_changes():
    out = sc.score([], FIVE)
    assert out["changes"] == []
    assert out["totals"] == {"decisions": 0, "kept": 0, "changes_made": 0, "changes_scored": 0,
                             "changes_helped": 0, "changes_not_tracked": 0, "changes_not_scored_yet": 0,
                             "forward_days": 5, "too_few_days": True}
    kept = sc.score([line("2026-12-03", QQQ, QQQ), line("2026-12-04", QQQ, QQQ)], FIVE)
    assert kept["changes"] == []
    assert kept["totals"]["decisions"] == 2 and kept["totals"]["kept"] == 2 and kept["totals"]["changes_made"] == 0


def test_totals_with_one_change():
    out = sc.score([line("2026-12-03", QQQ, QQQ), line("2026-12-04", QQQ, WEEKLY)], FIVE)
    assert out["totals"] == {"decisions": 2, "kept": 1, "changes_made": 1, "changes_scored": 1,
                             "changes_helped": 1, "changes_not_tracked": 0, "changes_not_scored_yet": 0,
                             "forward_days": 5, "too_few_days": True}


def test_totals_with_several_changes():
    lines = [line("2026-12-03", QQQ, WEEKLY, 31),       # scored: -39.5% against +15.5%, did not help
             line("2026-12-04", WEEKLY, WEEKLY, 31),    # kept
             line("2026-12-06", WEEKLY, QQQ, 32),       # Sunday, base 12-04: +15.5% against +21%, did not help
             line("2026-12-07", QQQ, MOM, 33),          # new rule has no curve
             line("2026-12-08", MOM, WEEKLY, 34),       # old rule has no curve
             line("2026-12-09", WEEKLY, TREND, 35),     # the last day: not scored yet
             line("2026-12-11", TREND, QQQ, 36)]        # after the last day: not scored yet
    out = sc.score(lines, FIVE)
    assert [c["date"] for c in out["changes"]] == ["2026-12-03", "2026-12-06", "2026-12-07", "2026-12-08",
                                                   "2026-12-09", "2026-12-11"]
    assert [c["status"] for c in out["changes"]] == ["scored", "scored", "not tracked", "not tracked",
                                                     "not scored yet", "not scored yet"]
    assert [c["helped"] for c in out["changes"]] == [False, False, None, None, None, None]
    assert out["changes"][0]["new_rule"]["return"] == -0.395 and out["changes"][0]["days_scored"] == 4
    t = out["totals"]
    assert t == {"decisions": 7, "kept": 1, "changes_made": 6, "changes_scored": 2, "changes_helped": 0,
                 "changes_not_tracked": 2, "changes_not_scored_yet": 2, "forward_days": 5, "too_few_days": True}
    assert t["changes_made"] == t["changes_scored"] + t["changes_not_tracked"] + t["changes_not_scored_yet"]
    assert t["decisions"] == t["kept"] + t["changes_made"]

    back = [line("2026-12-04", WEEKLY, QQQ, 31), line("2026-12-07", QQQ, WEEKLY, 32)]
    assert [c["helped"] for c in sc.score(back, FIVE)["changes"]] == [False, True]
    assert sc.score(back, FIVE)["totals"]["changes_helped"] == 1


@pytest.mark.parametrize("n, too_few", [(0, True), (19, True), (20, False), (21, False)])
def test_too_few_days_is_under_twenty_forward_days(n, too_few):
    f = forward([(QQQ, [2000.0 + i for i in range(n)])], [2000.0] * n) if n else forward([], [])
    t = sc.score([], f)["totals"]
    assert t["forward_days"] == n and t["too_few_days"] is too_few


# ---- shape and determinism --------------------------------------------------------------------

def test_shape_is_named_sections_with_a_schema_number():
    out = sc.score([line("2026-12-04", QQQ, WEEKLY)], FIVE)
    assert list(out) == ["schema", "forward", "totals", "luck", "changes"]     # `luck` since 08.5
    assert out["schema"] == 2 and isinstance(out["schema"], int)     # 2 since 08.4: see the spec, "Schema"
    assert out["forward"] == {"forward_start": "2026-12-03", "last_date": "2026-12-09", "days": 5,
                              "benchmark": "SPY", "min_days": 20,
                              "benchmark_series": {"symbol": "SPY", "feed": "iex", "adjustment": "all",
                                                   "dividends": True},
                              "benchmark_note": "SPY with dividends reinvested (iex, adjustment all)"}
    assert list(out["changes"][0]) == ["date", "reason", "status", "from_date", "to_date", "days_scored",
                                       "new_rule", "old_rule", "benchmark", "helped", "beat_benchmark"]


def test_returns_are_fractions_rounded_to_six_places():
    f = forward([(QQQ, [2000, 2000, 2024.60]), (WEEKLY, [2000, 3000, 3000.01])], [2000, 2000, 2000])
    c = sc.score([line("2026-12-04", QQQ, WEEKLY)], f)["changes"][0]
    assert c["old_rule"]["return"] == 0.0123                # 1.23% is 0.0123
    assert c["new_rule"]["return"] == 0.000003              # 0.01 / 3000 = 0.00000333...
    assert c["benchmark"]["return"] == 0.0


def test_score_leaves_its_inputs_alone():
    lines, f = [line("2026-12-04", QQQ, WEEKLY)], json.loads(json.dumps(FIVE))
    a, b = json.dumps(lines), json.dumps(f)
    sc.score(lines, f)
    assert (json.dumps(lines), json.dumps(f)) == (a, b)


# ---- bad forward files ------------------------------------------------------------------------

def _without(key):
    f = json.loads(json.dumps(FIVE))
    del f[key]
    return f


def _with(**kv):
    return {**json.loads(json.dumps(FIVE)), **kv}


def _curve(i, curve):
    f = json.loads(json.dumps(FIVE))
    f["results"][i]["curve"] = curve
    return f


FIVE_DAYS = days(5)

BAD = [
    ("forward_start", _without("forward_start")),
    ("last_date", _without("last_date")),
    ("days", _without("days")),
    ("benchmark", _without("benchmark")),
    ("results", _without("results")),
    ("benchmark_curve", _without("benchmark_curve")),
    ("days", _with(days="5")),
    ("days", _with(days=True)),
    ("days", _with(days=-1)),
    ("days", _with(days=6)),                                          # not the benchmark curve's length
    ("last_date", _with(last_date="2026-12-10")),                     # not the benchmark curve's last day
    ("benchmark", _with(benchmark="")),
    ("results", _with(results={})),
    ("benchmark_curve", _with(benchmark_curve=[["2026-12-03", 2000]] * 5)),      # dates repeat
    ("benchmark_curve", _with(benchmark_curve=[[d, 0] for d in FIVE_DAYS])),     # no return from zero
    ("benchmark_curve", _with(benchmark_curve=[[d, "2000"] for d in FIVE_DAYS])),
    ("benchmark_curve", _with(benchmark_curve=[[d, float("nan")] for d in FIVE_DAYS])),
    ("benchmark_curve", _with(benchmark_curve=[["12/03/2026", 2000]] + FIVE["benchmark_curve"][1:])),
    ("results[1].curve", _curve(1, FIVE["results"][1]["curve"][:-1])),             # a day short of the benchmark
    ("results[1].curve", _curve(1, [["2026-12-02", 2000]] + FIVE["results"][1]["curve"][1:])),
    ("results[2].curve", _curve(2, "none")),
    ("results[0].curve", _curve(0, [[d] for d in FIVE_DAYS])),
    ("results[0].rule", {**_without("results"), "results": [{"curve": FIVE["results"][0]["curve"]}]}),
    ("results[0].rule", {**_without("results"), "results": [{"rule": {"symbol": "QQQ", "strategy": "nope"},
                                                             "curve": FIVE["results"][0]["curve"]}]}),
    ("results[0]", _with(results=["x"])),
    ("forward file", [1, 2]),
]


@pytest.mark.parametrize("field, f", BAD, ids=[f"{i}-{b[0]}" for i, b in enumerate(BAD)])
def test_bad_forward_file_is_refused_by_field_name(field, f):
    with pytest.raises(sc.ScorecardError) as e:
        sc.score([line("2026-12-04", QQQ, WEEKLY)], f)
    assert str(e.value).startswith(field)


def test_mismatched_curve_is_refused_even_when_no_decision_uses_it():
    with pytest.raises(sc.ScorecardError, match="benchmark"):
        sc.score([], _curve(2, FIVE["results"][2]["curve"][1:]))


# ---- command line -----------------------------------------------------------------------------

def files(tmp_path, lines, f=FIVE):
    dec, fwd, out = tmp_path / "decisions.jsonl", tmp_path / "forward.json", tmp_path / "out" / "scorecard.json"
    for d in lines:
        loop_log.append(str(dec), d)
    fwd.write_text(f if isinstance(f, str) else json.dumps(f), encoding="utf-8")
    return dec, fwd, out


def cli(dec, fwd, out):
    return sc.main(["--decisions", str(dec), "--forward", str(fwd), "--out", str(out)])


def test_cli_writes_the_scorecard_and_exits_zero(tmp_path, capsys):
    lines = [line("2026-12-03", QQQ, QQQ), line("2026-12-04", QQQ, WEEKLY, 32)]
    dec, fwd, out = files(tmp_path, lines)
    assert cli(dec, fwd, out) == 0
    got = json.loads(out.read_text(encoding="utf-8"))
    assert got == sc.score(lines, FIVE)
    assert got["totals"]["changes_helped"] == 1
    assert "1 of 1 scored changes helped" in capsys.readouterr().out
    assert [p.name for p in out.parent.iterdir()] == ["scorecard.json"]       # no temporary file left


def test_cli_exits_zero_when_no_change_helped(tmp_path):
    dec, fwd, out = files(tmp_path, [line("2026-12-03", QQQ, WEEKLY)])
    assert cli(dec, fwd, out) == 0                          # information only: never blocks
    assert json.loads(out.read_text(encoding="utf-8"))["totals"]["changes_helped"] == 0


def test_cli_output_is_byte_identical_for_the_same_inputs(tmp_path):
    dec, fwd, out = files(tmp_path, [line("2026-12-04", QQQ, WEEKLY)])
    assert cli(dec, fwd, out) == 0
    first = out.read_bytes()
    assert cli(dec, fwd, out) == 0
    assert out.read_bytes() == first
    assert first.endswith(b"}\n") and b"\r" not in first
    assert first == sc.dumps(sc.score(loop_log.read(str(dec)), FIVE)).encode("utf-8")


def test_cli_absent_decisions_file_is_an_empty_record(tmp_path):
    dec, fwd, out = files(tmp_path, [])
    assert not dec.exists()
    assert cli(dec, fwd, out) == 0
    t = json.loads(out.read_text(encoding="utf-8"))["totals"]
    assert t["decisions"] == 0 and t["changes_made"] == 0 and t["forward_days"] == 5


def bad_run(tmp_path, capsys, dec, fwd, out, word):
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("old", encoding="utf-8")                 # a scorecard from an earlier, good run
    assert cli(dec, fwd, out) == 2
    err = capsys.readouterr().err
    assert err.startswith("loop_scorecard: bad input: ") and word in err
    assert out.read_text(encoding="utf-8") == "old"         # untouched
    assert [p.name for p in out.parent.iterdir()] == ["scorecard.json"]


def test_cli_malformed_decisions_file_exits_two(tmp_path, capsys):
    dec, fwd, out = files(tmp_path, [line("2026-12-03", QQQ, QQQ)])
    with open(dec, "ab") as f:
        f.write(b'{"date": "2026-12-04"}\n')
    bad_run(tmp_path, capsys, dec, fwd, out, "line 2")


def test_cli_unreadable_decisions_file_exits_two(tmp_path, capsys):
    dec, fwd, out = files(tmp_path, [])
    dec.mkdir()                                             # a folder where the file should be
    bad_run(tmp_path, capsys, dec, fwd, out, "decisions")


def test_cli_forward_file_missing_a_field_exits_two(tmp_path, capsys):
    dec, fwd, out = files(tmp_path, [line("2026-12-04", QQQ, WEEKLY)], _without("benchmark_curve"))
    bad_run(tmp_path, capsys, dec, fwd, out, "benchmark_curve")


def test_cli_mismatched_curve_dates_exit_two(tmp_path, capsys):
    dec, fwd, out = files(tmp_path, [line("2026-12-04", QQQ, WEEKLY)],
                          _curve(1, FIVE["results"][1]["curve"][:-1]))
    bad_run(tmp_path, capsys, dec, fwd, out, "results[1].curve")


def test_cli_forward_file_that_is_not_json_or_not_there_exits_two(tmp_path, capsys):
    dec, fwd, out = files(tmp_path, [line("2026-12-04", QQQ, WEEKLY)], "{not json")
    bad_run(tmp_path, capsys, dec, fwd, out, "forward")
    fwd.unlink()
    bad_run(tmp_path, capsys, dec, fwd, out, "forward")


def test_cli_bad_run_with_no_earlier_output_writes_nothing(tmp_path, capsys):
    dec, fwd, out = files(tmp_path, [], _without("days"))
    assert cli(dec, fwd, out) == 2
    assert not out.exists() and not out.parent.exists()


def test_reads_a_file_that_forward_sim_wrote(tmp_path):
    """The real writer's field names, not this file's copy of them."""
    import yaml
    import forward_sim as fs
    from helpers import costs, relaxed_limits
    from synth import weekdays, write_csv
    ds = weekdays(fs.FORWARD_START, 6)                      # buy and hold needs no bars before the start
    for sym, k in (("SPY", 1.0), ("QQQ", 1.5)):
        write_csv(tmp_path / f"{sym}.csv", ds, [100 + k * i * 0.1 for i in range(len(ds))])
        (tmp_path / f"{sym}.meta.json").write_text(json.dumps(     # what write_bars records beside the CSV
            {"symbol": sym, "feed": "iex", "adjustment": "all"}))
    (tmp_path / "c.yaml").write_text(yaml.safe_dump([{"symbol": "SPY", "strategy": "buyhold"}]))
    (tmp_path / "r.yaml").write_text("symbol: QQQ\nstrategy: buyhold\nset_on: 2026-12-04\nreason: x\n")
    (tmp_path / "lim.yaml").write_text(yaml.safe_dump(relaxed_limits()))
    (tmp_path / "cost.yaml").write_text(yaml.safe_dump(costs()))
    assert fs.main(["--now", "2027-06-01T00:00:00", "--bars-dir", str(tmp_path), "--out", str(tmp_path / "f.json"),
                    "--candidates", str(tmp_path / "c.yaml"), "--rules", str(tmp_path / "r.yaml"),
                    "--limits", str(tmp_path / "lim.yaml"), "--costs", str(tmp_path / "cost.yaml")]) == 0
    f = json.loads((tmp_path / "f.json").read_text())
    spy = {"symbol": "SPY", "strategy": "buyhold"}
    out = sc.score([line(f["benchmark_curve"][1][0], spy, QQQ)], f)
    c = out["changes"][0]
    assert c["status"] == "scored" and c["days_scored"] == 4 and out["totals"]["forward_days"] == 6
    assert c["old_rule"]["return"] == c["benchmark"]["return"]        # SPY hold is the benchmark
    assert c["helped"] is True and c["beat_benchmark"] is True        # QQQ rises faster in these made-up bars


# ---- 08.4, A5: the benchmark's price series, and no beat claimed without dividends --------------

RAW, OLD, UNKNOWN = (forward([(r, [p[1] for p in x["curve"]]) for r, x in zip((QQQ, WEEKLY, TREND), FIVE["results"])],
                             [p[1] for p in FIVE["benchmark_curve"]], adjustment=a) for a in ("raw", "old", None))


def test_benchmark_with_dividends_is_named_as_such():
    f = sc.score([line("2026-12-04", QQQ, WEEKLY)], FIVE)["forward"]
    assert f["benchmark_series"] == {"symbol": "SPY", "feed": "iex", "adjustment": "all", "dividends": True}
    assert f["benchmark_note"] == "SPY with dividends reinvested (iex, adjustment all)"
    div = forward([(QQQ, [2000, 2100])], [2000, 2020], adjustment="dividend")
    assert sc.score([], div)["forward"]["benchmark_note"] == "SPY with dividends reinvested (iex, adjustment dividend)"


@pytest.mark.parametrize("adjustment", ["raw", "split"])
def test_benchmark_without_dividends_says_so_and_claims_no_beat(adjustment):
    f = forward([(QQQ, [2000, 2000, 2100, 2200, 2310]), (WEEKLY, [2000, 1000, 1000, 1100, 1210])],
                [2000, 4000, 4000, 4000, 4200], adjustment=adjustment)
    out = sc.score([line("2026-12-04", QQQ, WEEKLY)], f)
    assert out["forward"]["benchmark_series"] == {"symbol": "SPY", "feed": "iex", "adjustment": adjustment,
                                                  "dividends": False}
    assert out["forward"]["benchmark_note"] == (f"SPY without dividends (iex, adjustment {adjustment}): "
                                                "this understates the benchmark, so no beat is claimed")
    c = out["changes"][0]
    assert c["beat_benchmark"] is None                      # +21% against +5% would read true with dividends
    assert c["benchmark"] == {"symbol": "SPY", "return": 0.05}       # the number stays, labelled by the note


def test_rule_against_rule_numbers_do_not_depend_on_the_benchmark_series():
    lines = [line("2026-12-03", QQQ, WEEKLY), line("2026-12-06", WEEKLY, QQQ, 32), line("2026-12-07", QQQ, MOM, 33)]
    with_div = sc.score(lines, FIVE)
    assert [c["beat_benchmark"] for c in with_div["changes"]] == [False, True, None]
    for f in (RAW, OLD, UNKNOWN):
        got = sc.score(lines, f)
        assert got["totals"] == with_div["totals"]
        assert [c["beat_benchmark"] for c in got["changes"]] == [None, None, None]
        for c, w in zip(got["changes"], with_div["changes"]):
            assert {k: v for k, v in c.items() if k != "beat_benchmark"} == \
                   {k: v for k, v in w.items() if k != "beat_benchmark"}


def test_unknown_series_is_never_reported_as_dividends_true():
    out = sc.score([line("2026-12-04", QQQ, WEEKLY)], UNKNOWN)
    assert out["forward"]["benchmark_series"] == {"symbol": "SPY", "feed": "unknown", "adjustment": "unknown",
                                                  "dividends": None}
    assert out["forward"]["benchmark_note"] == "SPY, price series unknown: no beat is claimed"
    assert out["changes"][0]["beat_benchmark"] is None and out["changes"][0]["helped"] is True


def test_forward_file_from_before_the_series_fields_still_scores_and_reads_unknown():
    assert "benchmark_series" not in OLD and "series" not in OLD
    out = sc.score([line("2026-12-04", QQQ, WEEKLY)], OLD)
    assert out["forward"]["benchmark_series"] == {"symbol": "SPY", "feed": "unknown", "adjustment": "unknown",
                                                  "dividends": None}
    assert out["forward"]["benchmark_note"] == "SPY, price series unknown: no beat is claimed"
    c = out["changes"][0]
    assert c["status"] == "scored" and c["helped"] is True and c["beat_benchmark"] is None
    assert c["new_rule"]["return"] == 0.21 and c["benchmark"]["return"] == 0.05


def _series(**kv):
    f = json.loads(json.dumps(FIVE))
    for k, v in kv.items():
        if v is None:
            del f[k]
        else:
            f[k] = v
    return f


def test_candidate_fetched_with_another_adjustment_than_the_benchmark_is_refused():
    f = _series(series={"SPY": series("SPY", "all"), "QQQ": series("QQQ", "raw")})
    with pytest.raises(sc.ScorecardError) as e:
        sc.score([], f)                                     # also when no decision uses the rule
    assert str(e.value).startswith("series.QQQ") and "raw" in str(e.value) and "all" in str(e.value)
    for other in (None, "split", "dividend"):               # unknown beside known is a mismatch too
        with pytest.raises(sc.ScorecardError, match="series.QQQ"):
            sc.score([], _series(series={"SPY": series("SPY", "all"), "QQQ": series("QQQ", other)}))
    both_raw = _series(benchmark_series=series("SPY", "raw"),
                       series={"SPY": series("SPY", "raw"), "QQQ": series("QQQ", "raw")})
    assert sc.score([], both_raw)["forward"]["benchmark_series"]["dividends"] is False     # same series: fine


BAD_SERIES = [
    ("benchmark_series", _series(benchmark_series="all")),
    ("benchmark_series", _series(benchmark_series={"symbol": "SPY", "feed": "iex", "adjustment": "all"})),
    ("benchmark_series", _series(benchmark_series={**series("SPY"), "dividends": "yes"})),
    ("benchmark_series", _series(benchmark_series={**series("SPY"), "feed": 3})),
    ("benchmark_series", _series(benchmark_series={**series("SPY", "raw"), "dividends": True})),   # raw has none
    ("benchmark_series", _series(benchmark_series={**series("SPY", None), "dividends": True})),    # unknown is not true
    ("benchmark_series", _series(benchmark_series={**series("SPY"), "dividends": None})),
    ("benchmark_series", _series(benchmark_series=series("QQQ"))),                  # not the benchmark's symbol
    ("benchmark_series", _series(benchmark_series=None)),                           # a series map without it
    ("series", _series(series=[series("SPY")])),
    ("series", _series(series={"QQQ": series("QQQ")})),                             # no entry for the benchmark
    ("series", _series(series={"SPY": series("SPY", "split"), "QQQ": series("QQQ", "split")})),    # not benchmark_series
    ("series", _series(series={"SPY": series("SPY")})),                             # no entry for a rule's symbol
    ("series.QQQ", _series(series={"SPY": series("SPY"), "QQQ": series("SPY")})),   # entry names another symbol
    ("series.QQQ", _series(series={"SPY": series("SPY"), "QQQ": "all"})),
]


@pytest.mark.parametrize("field, f", BAD_SERIES, ids=[f"{i}-{b[0]}" for i, b in enumerate(BAD_SERIES)])
def test_bad_series_fields_are_refused_by_field_name(field, f):
    with pytest.raises(sc.ScorecardError) as e:
        sc.score([line("2026-12-04", QQQ, WEEKLY)], f)
    assert str(e.value).startswith(field)


def test_benchmark_series_alone_is_enough():
    out = sc.score([line("2026-12-04", QQQ, WEEKLY)], _series(series=None))
    assert out["forward"]["benchmark_series"]["dividends"] is True and out["changes"][0]["beat_benchmark"] is True


def test_cli_series_mismatch_exits_two(tmp_path, capsys):
    f = _series(series={"SPY": series("SPY", "all"), "QQQ": series("QQQ", "raw")})
    dec, fwd, out = files(tmp_path, [line("2026-12-04", QQQ, WEEKLY)], f)
    bad_run(tmp_path, capsys, dec, fwd, out, "series.QQQ")


def test_cli_prints_the_benchmark_note(tmp_path, capsys):
    dec, fwd, out = files(tmp_path, [line("2026-12-04", QQQ, WEEKLY)], RAW)
    assert cli(dec, fwd, out) == 0
    assert "SPY without dividends (iex, adjustment raw)" in capsys.readouterr().out


def _fetched_run(tmp_path, adjustment):
    """Made-up bars written by the repo's own write_bars (CSV and meta), run through forward_sim.py."""
    import yaml
    import forward_sim as fs
    from engine.fetch import Row, write_bars
    from helpers import costs, relaxed_limits
    from synth import weekdays
    ds = weekdays(fs.FORWARD_START, 6)
    tmp_path.mkdir(exist_ok=True)
    for sym, k in (("SPY", 1.0), ("QQQ", 1.5)):
        if adjustment:
            write_bars([Row(d, c, c + 1, c - 1, c, 1000.0) for d, c in ((d, 100 + k * i * 0.1) for i, d in enumerate(ds))],
                       tmp_path / f"{sym}.csv", sym, "iex", adjustment)
        else:
            from synth import write_csv
            write_csv(tmp_path / f"{sym}.csv", ds, [100 + k * i * 0.1 for i in range(len(ds))])     # no meta file
    (tmp_path / "c.yaml").write_text(yaml.safe_dump([{"symbol": "SPY", "strategy": "buyhold"}]))
    (tmp_path / "r.yaml").write_text("symbol: QQQ\nstrategy: buyhold\nset_on: 2026-12-04\nreason: x\n")
    (tmp_path / "lim.yaml").write_text(yaml.safe_dump(relaxed_limits()))
    (tmp_path / "cost.yaml").write_text(yaml.safe_dump(costs()))
    assert fs.main(["--now", "2027-06-01T00:00:00", "--bars-dir", str(tmp_path), "--out", str(tmp_path / "f.json"),
                    "--candidates", str(tmp_path / "c.yaml"), "--rules", str(tmp_path / "r.yaml"),
                    "--limits", str(tmp_path / "lim.yaml"), "--costs", str(tmp_path / "cost.yaml")]) == 0
    f = json.loads((tmp_path / "f.json").read_text())
    return sc.score([line(f["benchmark_curve"][1][0], {"symbol": "SPY", "strategy": "buyhold"}, QQQ)], f)


def test_a_data_file_without_dividends_is_reported_as_such(tmp_path):
    """A5. The bars file says `raw`; the forward file and then the scorecard say no dividends, no beat."""
    out = _fetched_run(tmp_path, "raw")
    assert out["forward"]["benchmark_series"] == {"symbol": "SPY", "feed": "iex", "adjustment": "raw",
                                                  "dividends": False}
    assert "without dividends" in out["forward"]["benchmark_note"]
    assert "no beat is claimed" in out["forward"]["benchmark_note"]
    c = out["changes"][0]
    assert c["status"] == "scored" and c["helped"] is True and c["beat_benchmark"] is None


def test_a_data_file_with_dividends_and_one_with_no_metadata(tmp_path):
    with_div = _fetched_run(tmp_path / "all", "all")
    assert with_div["forward"]["benchmark_note"] == "SPY with dividends reinvested (iex, adjustment all)"
    assert with_div["changes"][0]["beat_benchmark"] is True
    bare = _fetched_run(tmp_path / "bare", None)
    assert bare["forward"]["benchmark_note"] == "SPY, price series unknown: no beat is claimed"
    assert bare["changes"][0]["beat_benchmark"] is None and bare["changes"][0]["helped"] is True

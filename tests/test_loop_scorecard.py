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
    # `luck` since 08.5, `baselines` since 15.4, `ai_trader` since 12.5
    assert list(out) == ["schema", "forward", "totals", "luck", "changes", "baselines", "ai_trader"]
    assert out["schema"] == 3 and isinstance(out["schema"], int)     # 3 since 16.1: see the spec, "Schema"
    assert out["forward"] == {"forward_start": "2026-12-03", "last_date": "2026-12-09", "days": 5,
                              "benchmark": "SPY", "min_days": 20,
                              "benchmark_series": {"symbol": "SPY", "feed": "iex", "adjustment": "all",
                                                   "dividends": True},
                              "benchmark_note": "SPY with dividends reinvested (iex, adjustment all)"}
    assert list(out["changes"][0]) == ["date", "reason", "status", "from_date", "to_date", "days_scored",
                                       "new_rule", "old_rule", "benchmark", "helped", "beat_benchmark", "helped_note"]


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
    assert fs.main(["--now", f"{(ds[-1] + timedelta(days=1)).isoformat()}T00:10:00", "--bars-dir", str(tmp_path), "--out", str(tmp_path / "f.json"),
                    "--candidates", str(tmp_path / "c.yaml"), "--rules", str(tmp_path / "r.yaml"),
                    "--limits", str(tmp_path / "lim.yaml"), "--costs", str(tmp_path / "cost.yaml")]) == 0
    f = json.loads((tmp_path / "f.json").read_text())
    spy = {"symbol": "SPY", "strategy": "buyhold"}
    out = sc.score([line(f["benchmark_curve"][1][0], spy, QQQ)], f)
    c = out["changes"][0]
    assert c["status"] == "scored" and c["days_scored"] == 4 and out["totals"]["forward_days"] == 6
    assert c["old_rule"]["return"] == c["benchmark"]["return"]        # SPY hold is the benchmark
    assert c["helped"] is True and c["beat_benchmark"] is True        # QQQ rises faster in these made-up bars
    rows = out["baselines"]["entries"]                                # 15.4: the real writer's `baselines` list
    assert [b["id"] for b in rows] == ["spy-trend", "spy-vol-target", "dual-momentum", "btc-trend"]
    assert {b["status"] for b in rows} <= {"no bars", "not built"}    # six days of bars: too short for a signal
    assert all(b["ahead"] is None and b["note"] for b in rows)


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
    assert fs.main(["--now", f"{(ds[-1] + timedelta(days=1)).isoformat()}T00:10:00", "--bars-dir", str(tmp_path), "--out", str(tmp_path / "f.json"),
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


# ---- 15.4, plan 15 A3: is the rule in use ahead of each baseline --------------------------------
# A3 (the scorecard says whether the rule in use beats each baseline):
#   test_a3_each_baseline_says_whether_the_rule_in_use_is_ahead,
#   test_a3_returns_are_ratios_of_curve_points_never_total_return_or_a_price_level,
#   test_a3_ahead_is_null_never_false_when_it_is_not_known, test_a3_under_twenty_days_the_section_says_too_few_days,
#   test_a3_a_forward_file_with_no_baselines_key_gives_an_empty_section,
#   test_a3_the_rule_in_use_is_the_luck_panels, test_a3_every_other_section_is_byte_for_byte_what_it_was

SECTION_KEYS = ["rule", "label", "rule_note", "forward_days", "too_few_days", "from_date", "to_date", "note",
                "entries"]
ENTRY_KEYS = ["id", "label", "status", "reason", "return", "rule_return", "ahead", "note"]


def ran(bid, label, eq, ds=None):
    """A baseline that ran, as scripts/forward_sim.py writes it. Its `total_return` must never be read."""
    return {"id": bid, "label": label, "symbols": ["SPY"], "parameters": {"months": 10}, "status": "ran",
            "total_return": 7.77, "max_drawdown": 0.0, "fills": 1, "refusals": 0,
            "curve": [[d, e] for d, e in zip(ds or days(len(eq)), eq)]}


def did_not_run(bid, label, status, reason):
    return {"id": bid, "label": label, "symbols": ["SPY"], "parameters": {}, "status": status, "reason": reason}


NO_BARS = did_not_run("dual-momentum", "Dual momentum SPY, QQQ, IWM or IEF", "no bars", "IEF: no bars file")
NOT_BUILT = did_not_run("btc-trend", "BTC/USD 200-day trend", "not built", "its strategy has not shipped yet")
# The rule in use in FIVE is QQQ hold: 2000 to 2310, +15.5% over the five days.
FOUR = [ran("spy-trend", "SPY 10-month trend", [4000, 4000, 4000, 4200, 4400]),            # +10%: the rule is ahead
        ran("spy-vol-target", "SPY volatility target 15%", [1000, 1050, 1100, 1150, 1200]),  # +20%: behind
        NO_BARS, NOT_BUILT]


def with_baselines(f, rows):
    return dict(json.loads(json.dumps(f)), baselines=json.loads(json.dumps(rows)))


def section(lines, f):
    return sc.score(lines, f)["baselines"]


def test_a3_each_baseline_says_whether_the_rule_in_use_is_ahead():
    s = section([], with_baselines(FIVE, FOUR))
    assert list(s) == SECTION_KEYS and all(list(e) == ENTRY_KEYS for e in s["entries"])
    assert (s["rule"], s["label"], s["rule_note"], s["note"]) == (QQQ, "QQQ hold", None, None)
    assert (s["forward_days"], s["from_date"], s["to_date"]) == (5, "2026-12-03", "2026-12-09")
    assert s["entries"][0] == {"id": "spy-trend", "label": "SPY 10-month trend", "status": "ran", "reason": None,
                               "return": 0.1, "rule_return": 0.155, "ahead": True, "note": None}
    assert s["entries"][1] == {"id": "spy-vol-target", "label": "SPY volatility target 15%", "status": "ran",
                               "reason": None, "return": 0.2, "rule_return": 0.155, "ahead": False, "note": None}
    assert [e["id"] for e in s["entries"]] == ["spy-trend", "spy-vol-target", "dual-momentum", "btc-trend"]
    assert [e["ahead"] for e in s["entries"]] == [True, False, None, None]


def test_a3_returns_are_ratios_of_curve_points_never_total_return_or_a_price_level():
    # spy-trend ends on 4400 against the rule's 2310: a compare of levels would call the rule behind.
    out = sc.score([], with_baselines(FIVE, FOUR))
    e = out["baselines"]["entries"][0]
    assert (e["return"], e["rule_return"], e["ahead"]) == (0.1, 0.155, True)
    text = json.dumps(out)
    assert "7.77" not in text and "9.99" not in text         # neither file's `total_return` is read
    assert "4400" not in json.dumps(out["baselines"])        # no equity level in the section


def test_a3_a_tie_is_not_ahead():
    s = section([], with_baselines(FIVE, [ran("spy-trend", "SPY 10-month trend", [1000, 1000, 1000, 1100, 1155])]))
    (e,) = s["entries"]
    assert e["return"] == e["rule_return"] == 0.155 and e["ahead"] is False


def test_a3_a_forward_file_with_no_baselines_key_gives_an_empty_section():
    assert "baselines" not in FIVE
    for f in (FIVE, forward([(QQQ, [2000, 2100])], [2000, 2020], adjustment="old"), forward([], [])):
        s = section([line("2026-12-04", QQQ, WEEKLY)], f)
        assert list(s) == SECTION_KEYS and s["entries"] == []
    assert section([], with_baselines(FIVE, []))["entries"] == []


def test_a3_ahead_is_null_never_false_when_it_is_not_known():
    def nulls(s):
        assert s["entries"] and all(e["ahead"] is None and e["note"] for e in s["entries"])
        assert '"ahead": false' not in json.dumps(s)
        return s
    # A baseline with no bars, and one not built: its own reason is carried, and the rule's return is still known.
    s = section([], with_baselines(FIVE, [NO_BARS, NOT_BUILT]))
    nulls(s)
    assert [(e["status"], e["reason"], e["return"], e["rule_return"]) for e in s["entries"]] == [
        ("no bars", "IEF: no bars file", None, 0.155),
        ("not built", "its strategy has not shipped yet", None, 0.155)]
    assert s["entries"][0]["note"] == ("This baseline has no bars (IEF: no bars file), so it is not known whether "
                                       "the rule in use is ahead of it.")
    assert s["entries"][1]["note"] == ("This baseline is not built (its strategy has not shipped yet), so it is not "
                                       "known whether the rule in use is ahead of it.")
    # No rule marked in use.
    none = with_baselines(FIVE, FOUR)
    for r in none["results"]:
        r["current"] = False
    s = nulls(section([line("2026-12-09", QQQ, WEEKLY)], none))        # the decision record is not a guess either
    assert (s["rule"], s["label"]) == (None, None)
    assert s["note"] == ("No rule is marked as the one in use in the forward file, so it is not known whether the "
                         "rule in use is ahead of a baseline.")
    assert [(e["return"], e["rule_return"]) for e in s["entries"][:2]] == [(0.1, None), (0.2, None)]
    assert s["entries"][0]["note"] == s["note"]
    # More than one marked.
    two = with_baselines(FIVE, FOUR)
    for r in two["results"][:2]:
        r["current"] = True
    s = nulls(section([], two))
    assert s["rule"] is None and s["note"].startswith("2 rules are marked as the one in use in the forward file")
    # No forward days: forward_sim.py lists every baseline as `no bars`.
    empty = with_baselines(forward([], []), [did_not_run("spy-trend", "SPY 10-month trend", "no bars",
                                                         "no forward days yet"), NOT_BUILT])
    s = nulls(section([], empty))
    assert (s["forward_days"], s["from_date"], s["to_date"], s["too_few_days"]) == (0, None, None, True)
    # One forward day: one close, so no return yet for the rule or for a baseline.
    one = with_baselines(forward([(QQQ, [2000])], [2000]), [ran("spy-trend", "SPY 10-month trend", [2000])])
    s = nulls(section([], one))
    assert s["rule"] == QQQ and s["note"].startswith("1 forward day:")
    assert (s["entries"][0]["return"], s["entries"][0]["rule_return"]) == (None, None)
    # The rule in use has no curve (a rule the decision record brought in on the last day, not tracked yet).
    s = nulls(section([line("2026-12-09", QQQ, MOM)], with_baselines(FIVE, FOUR)))
    assert s["label"] == "QQQ momentum 12m" and "no curve yet for the rule in use" in s["note"]
    assert [(e["return"], e["rule_return"]) for e in s["entries"][:2]] == [(0.1, None), (0.2, None)]


@pytest.mark.parametrize("n, too_few", [(2, True), (19, True), (20, False), (21, False)])
def test_a3_under_twenty_days_the_section_says_too_few_days(n, too_few):
    f = with_baselines(forward([(QQQ, [2000 + i for i in range(n)])], [2000] * n),
                       [ran("spy-trend", "SPY 10-month trend", [2000] * n)])
    out = sc.score([], f)
    assert out["baselines"]["too_few_days"] is too_few is out["totals"]["too_few_days"]
    assert out["baselines"]["entries"][0]["ahead"] is True      # still said under 20 days: the flag is the warning


def test_a3_the_rule_in_use_is_the_luck_panels():
    f = with_baselines(FIVE, FOUR)
    for lines in ([], [line("2026-12-03", QQQ, QQQ)], [line("2026-12-04", QQQ, WEEKLY)],
                  [line("2026-12-09", QQQ, WEEKLY)], [line("2026-12-09", QQQ, MOM)]):
        out = sc.score(lines, f)
        for k in ("rule", "label", "rule_note"):
            assert out["baselines"][k] == out["luck"][k], k
    # A change on the last forward day: the new rule, WEEKLY, 2000 to 1210, is behind both.
    s = section([line("2026-12-09", QQQ, WEEKLY)], f)
    assert s["rule"] == WEEKLY and s["rule_note"].startswith("The rule changed on 2026-12-09 from QQQ hold")
    assert [(e["rule_return"], e["ahead"]) for e in s["entries"][:2]] == [(-0.395, False), (-0.395, False)]
    # A change dated before the last forward day leaves the forward file's mark.
    assert section([line("2026-12-04", QQQ, WEEKLY)], f)["rule"] == QQQ


def test_a3_the_benchmarks_price_series_does_not_change_the_section():
    # Rule against baseline, like rule against rule (`helped`): given whatever the benchmark's series is.
    want = section([], with_baselines(FIVE, FOUR))
    for adjustment in ("raw", None, "old"):
        f = forward([(QQQ, [2000, 2000, 2100, 2200, 2310])], [2000, 4000, 4000, 4000, 4200], adjustment=adjustment)
        assert section([], with_baselines(f, FOUR)) == want


BEFORE_15_4 = [                                              # the five sections' text, from the code before 15.4
    ("none", lambda: [], "3386eb6e30a547dcb224245a05790a64b7b04fc302df110df5de9d088dd1af39"),
    ("kept", lambda: [line("2026-12-03", QQQ, QQQ)], "01751464e1f93e8027c8a6e0a18dea60dedfc09d8d12f04245417a55838da808"),
    ("changed", lambda: [line("2026-12-03", QQQ, QQQ), line("2026-12-04", QQQ, WEEKLY, 32)],
     "af35e455420b1a2ac3bb1b6e256ee478e819d89eebf5e84bd400f64e33ec8666"),
    ("last-day", lambda: [line("2026-12-09", QQQ, TREND)],
     "18a90b034efb91d19215641383310a012d96afe38d942ad79d2721473a25f41a"),
    ("not-tracked", lambda: [line("2026-12-04", MOM, WEEKLY)],
     "79651f69a0aab3eacdb08222af7857cc11356c9a860fac3b94c4f927d9ef4092"),
]


def _old_view(out, keys):
    """`keys` of a card as it was before 25.28: a scored change has no `helped_note` (the one key added since)."""
    view = {k: out[k] for k in keys}
    view["changes"] = [{k: v for k, v in c.items() if k != "helped_note"} for c in out["changes"]]
    return view


@pytest.mark.parametrize("name, lines, sha", BEFORE_15_4, ids=[b[0] for b in BEFORE_15_4])
def test_a3_every_other_section_is_byte_for_byte_what_it_was(name, lines, sha):
    import hashlib
    old = ("schema", "forward", "totals", "luck", "changes")
    for f in (FIVE, with_baselines(FIVE, FOUR), with_baselines(FIVE, [NO_BARS])):
        out = sc.score(lines(), f)
        before = sc.dumps(_old_view(out, old))
        assert hashlib.sha256(before.encode("utf-8")).hexdigest() == sha
        assert list(out) == [*old, "baselines", "ai_trader"] and out["schema"] == 3     # `ai_trader` since 12.5
        whole = sc.dumps(out)                                # the new section is the tail of the file
        assert whole.startswith(sc.dumps({k: out[k] for k in old})[:-3] + ',\n "baselines": {')


def test_a3_score_leaves_a_baselines_list_alone():
    f = with_baselines(FIVE, FOUR)
    before = json.dumps(f)
    sc.score([line("2026-12-04", QQQ, WEEKLY)], f)
    assert json.dumps(f) == before


def _base(**kv):
    row = ran("spy-trend", "SPY 10-month trend", [2000, 2000, 2000, 2100, 2200])
    row.update(kv)
    return [row]


def _dropped(key):
    row = _base()[0]
    del row[key]
    return [row]


BAD_BASELINES = [
    ("baselines", {"spy-trend": 1}),
    ("baselines[0]", ["spy-trend"]),
    ("baselines[0].id", _dropped("id")),
    ("baselines[0].id", _base(id="")),
    ("baselines[0].label", _dropped("label")),
    ("baselines[0].label", _base(label=7)),
    ("baselines[0].status", _dropped("status")),
    ("baselines[0].status", _base(status="ahead")),
    ("baselines[0].curve", _dropped("curve")),
    ("baselines[0].curve", _base(curve=[["2026-12-03", 2000]])),                          # not the benchmark's days
    ("baselines[0].curve", _base(curve=[[d, 0] for d in days(5)])),
    ("baselines[0].reason", [did_not_run("btc-trend", "BTC/USD 200-day trend", "not built", "")]),
    ("baselines[0].reason", [{"id": "btc-trend", "label": "BTC/USD 200-day trend", "status": "no bars"}]),
    ("baselines[1].id", _base() + _base()),                                                # the same id twice
]


@pytest.mark.parametrize("field, rows", BAD_BASELINES, ids=[f"{i}-{b[0]}" for i, b in enumerate(BAD_BASELINES)])
def test_a_bad_baselines_list_is_refused_by_field_name(field, rows):
    f = dict(json.loads(json.dumps(FIVE)), baselines=rows)
    with pytest.raises(sc.ScorecardError) as e:
        sc.score([], f)
    assert str(e.value).startswith(field + ": ")


def test_cli_writes_the_baselines_section_and_prints_one_line_for_each(tmp_path, capsys):
    f = with_baselines(FIVE, FOUR)
    dec, fwd, out = files(tmp_path, [line("2026-12-03", QQQ, QQQ)], f)
    assert cli(dec, fwd, out) == 0
    first = out.read_bytes()
    assert cli(dec, fwd, out) == 0 and out.read_bytes() == first
    assert json.loads(first)["baselines"] == section([line("2026-12-03", QQQ, QQQ)], f)
    said = capsys.readouterr().out
    assert "loop_scorecard: baseline SPY 10-month trend: QQQ hold is ahead so far (+15.50% against +10.00%)" in said
    assert ("loop_scorecard: baseline SPY volatility target 15%: QQQ hold is not ahead so far (+15.50% against "
            "+20.00%)") in said
    assert "loop_scorecard: baseline BTC/USD 200-day trend: not known. This baseline is not built" in said
    assert "5 forward days: too few to judge" in said
    (tmp_path / "bad").mkdir()
    assert cli(*files(tmp_path / "bad", [], dict(f, baselines=7))) == 2
    assert "bad input: baselines: " in capsys.readouterr().err


def test_cli_with_no_baselines_key_prints_no_baseline_line(tmp_path, capsys):
    assert cli(*files(tmp_path, [])) == 0
    assert "loop_scorecard: baseline" not in capsys.readouterr().out


# ---- 12.5, plan 12 A3 (part): the AI trader's own section, beside the rules ----------------------
# A3, "the dashboard shows the AI trader beside the rules", the scorecard's half:
#   test_a3_ai_section_is_always_there_and_is_the_last, test_a3_ai_tracked_gives_the_figures_from_the_entry,
#   test_a3_ai_returns_are_curve_ratios_never_total_return, test_a3_ai_not_tracked_is_null_never_zero,
#   test_a3_ai_ahead_is_null_unless_the_benchmark_has_dividends, test_a3_ai_section_never_says_beat,
#   test_a3_ai_every_other_section_is_byte_for_byte_what_it_was. The skill's half: tests/test_daily_loop_skill.py.

AI_KEYS = ["tracked", "label", "days", "decisions", "forward_return", "benchmark_return", "ahead", "fills",
           "refusals", "note"]
NOT_TRACKED_AI = {"tracked": False, "label": "AI trader", "days": None, "decisions": None, "forward_return": None,
                  "benchmark_return": None, "ahead": None, "fills": None, "refusals": None}
LEFT_OUT = "1 decision file not replayed: 2026-12-03 (the first forward day, which has no close before it)"


def ai_entry(eq, ds=None, **over):
    """The AI trader's entry of `results` as scripts/forward_sim.py writes it (12.3). Its `total_return` and
    `benchmark_return` must never be read: the section's returns are curve ratios."""
    return {"kind": "ai_trader", "rule": None, "label": "AI trader", "current": False, "total_return": 7.77,
            "max_drawdown": 0.0, "benchmark_return": 8.88, "benchmark_max_drawdown": 0.0, "beats_return": True,
            "drawdown_ok": True, "fills": 3, "refusals": 1,
            "curve": [[d, e] for d, e in zip(ds or days(len(eq)), eq)],
            "stressed": {"cost_multiplier": 2, "total_return": 6.66, "max_drawdown": 0.0, "benchmark_return": 5.55,
                         "beats_return": True}, "fragile": False, "decisions": 2, **over}


def with_ai(f, eq=(2000, 2000, 2500, 3000, 9000), note=None, **over):
    """`f` as a run with `--ai-decisions` writes it: the entry last in `results`, and the top-level note."""
    g = json.loads(json.dumps(f))
    g["results"].append(ai_entry(list(eq), [p[0] for p in g.get("benchmark_curve", [])], **over))
    g["ai_trader_note"] = note
    return g


def ai(lines, f):
    return sc.score(lines, f)["ai_trader"]


def test_a3_ai_section_is_always_there_and_is_the_last():
    for f in (FIVE, with_ai(FIVE), with_baselines(FIVE, FOUR), forward([], [], ds=[])):
        out = sc.score([], f)
        assert list(out)[-2:] == ["baselines", "ai_trader"] and out["schema"] == 3
        assert list(out["ai_trader"]) == AI_KEYS


def test_a3_ai_tracked_gives_the_figures_from_the_entry():
    # FIVE's benchmark goes 2000 to 4200 (+110%); the AI trader's curve 2000 to 9000 (+350%).
    assert ai([], with_ai(FIVE)) == {"tracked": True, "label": "AI trader", "days": 5, "decisions": 2,
                                     "forward_return": 3.5, "benchmark_return": 1.1, "ahead": True, "fills": 3,
                                     "refusals": 1, "note": None}
    behind = ai([], with_ai(FIVE, eq=(2000, 2000, 2000, 2100, 2200)))
    assert (behind["forward_return"], behind["ahead"]) == (0.1, False)
    level = ai([], with_ai(FIVE, eq=(1000, 2000, 2000, 2000, 2100)))          # a tie is not ahead, as with `helped`
    assert (level["forward_return"], level["benchmark_return"], level["ahead"]) == (1.1, 1.1, False)


def test_a3_ai_returns_are_curve_ratios_never_total_return():
    # A curve that ends under the benchmark's in dollars and is still ahead in return; the entry's own
    # `total_return` (7.77), its `benchmark_return` (8.88) and its stressed figures appear nowhere.
    s = ai([], with_ai(FIVE, eq=(100, 100, 100, 200, 400)))
    assert (s["forward_return"], s["benchmark_return"], s["ahead"]) == (3.0, 1.1, True)
    text = sc.dumps(sc.score([], with_ai(FIVE)))
    for figure in ("7.77", "8.88", "6.66", "5.55"):
        assert figure not in text
    odd = ai([], with_ai(FIVE, eq=(2000, 2100, 2000, 2000, 2333.3333)))
    assert odd["forward_return"] == 0.166667                                  # rounded to six places, as the rest


def test_a3_ai_the_section_does_not_depend_on_the_decision_record_or_the_rule_in_use():
    want = ai([], with_ai(FIVE))
    assert ai([line("2026-12-03", QQQ, QQQ), line("2026-12-04", QQQ, WEEKLY, 32)], with_ai(FIVE)) == want
    f = with_ai(FIVE)
    for r in f["results"]:
        r["current"] = False                                                   # no rule in use: no luck panel
    assert ai([], f) == want
    f["results"].insert(0, f["results"].pop())                                 # found by `is_ai`, wherever it sits
    assert ai([], f) == want and sc.is_ai(f["results"][0])


def test_a3_ai_not_tracked_is_null_never_zero():
    plain = ai([], FIVE)                                                       # the flag was not passed: no note key
    assert plain == {**NOT_TRACKED_AI, "note": "not in the forward file"}
    assert all(plain[k] is None for k in AI_KEYS[2:-1])                        # every figure: null, not 0, not false
    f = dict(json.loads(json.dumps(FIVE)), ai_trader_note="no decision file in the folder")
    assert ai([], f) == {**NOT_TRACKED_AI, "note": "no decision file in the folder"}
    for empty in (None, "", 7, ["x"]):                                         # a note that says nothing
        assert ai([], dict(f, ai_trader_note=empty)) == {**NOT_TRACKED_AI, "note": "not in the forward file"}
    assert ai([], forward([], [], ds=[])) == {**NOT_TRACKED_AI, "note": "not in the forward file"}


def test_a3_ai_a_note_does_not_mean_no_entry():
    s = ai([], with_ai(FIVE, note=LEFT_OUT))                                   # an entry and a note: files left out
    assert s["tracked"] is True and s["note"] == LEFT_OUT and s["forward_return"] == 3.5 and s["decisions"] == 2


def test_a3_ai_ahead_is_null_unless_the_benchmark_has_dividends():
    curves = [(QQQ, [2000, 2000, 2100, 2200, 2310])]
    bench = [2000, 4000, 4000, 4000, 4200]
    for adjustment in ("all", "dividend"):
        assert ai([], with_ai(forward(curves, bench, adjustment=adjustment)))["ahead"] is True
    want = dict(ai([], with_ai(forward(curves, bench))), ahead=None)
    for adjustment in ("raw", "split", None, "old"):                           # without dividends, and unknown
        s = ai([], with_ai(forward(curves, bench, adjustment=adjustment)))
        assert s == want and s["forward_return"] == 3.5 and s["benchmark_return"] == 1.1
        behind = ai([], with_ai(forward(curves, bench, adjustment=adjustment), eq=(2000, 2000, 2000, 2000, 2000)))
        assert behind["ahead"] is None                                         # null, never false


def test_a3_ai_one_forward_day_gives_no_return_and_says_why():
    one = forward([(QQQ, [2000])], [2000])
    s = ai([], with_ai(one, eq=(2000,)))
    assert (s["tracked"], s["days"], s["decisions"], s["fills"]) == (True, 1, 2, 3)
    assert (s["forward_return"], s["benchmark_return"], s["ahead"]) == (None, None, None)
    assert s["note"] == "1 forward day: a return needs two closes"
    s = ai([], with_ai(one, eq=(2000,), note=LEFT_OUT))
    assert s["note"] == LEFT_OUT + "; 1 forward day: a return needs two closes"
    two = forward([(QQQ, [2000, 2100])], [2000, 2200])
    assert ai([], with_ai(two, eq=(2000, 2300)))["forward_return"] == 0.15


def test_a3_ai_a_count_the_entry_does_not_give_is_null_and_named():
    f = with_ai(FIVE)
    del f["results"][-1]["refusals"]
    f["results"][-1]["fills"] = True
    f["results"][-1]["decisions"] = -1
    s = ai([], f)
    assert (s["decisions"], s["fills"], s["refusals"]) == (None, None, None) and s["forward_return"] == 3.5
    assert s["note"] == "decisions, fills and refusals are not given as a count in the forward file"
    del f["results"][-1]["fills"]
    f["results"][-1]["decisions"] = 0
    f["results"][-1]["refusals"] = 4
    s = ai([], dict(f, ai_trader_note=LEFT_OUT))
    assert (s["decisions"], s["fills"], s["refusals"]) == (0, None, 4)
    assert s["note"] == LEFT_OUT + "; fills is not given as a count in the forward file"


def test_a3_ai_section_never_says_beat():
    notes = [None, LEFT_OUT, "no decision file in the folder", "no forward days yet",
             "decision log refused: 2026-12-07.json: targets: QQQ: must be above 0 and at most 1"]
    for f in (FIVE, forward([(QQQ, [2000])], [2000]), forward([(QQQ, [2000, 2100])], [2000, 2200], adjustment="raw")):
        n = f["days"]
        for note in notes:
            for g in (with_ai(f, eq=[2000 + 500 * i for i in range(n)], note=note), dict(f, ai_trader_note=note)):
                s = ai([], g)
                assert "beat" not in json.dumps(s).lower() and list(s) == AI_KEYS


BEFORE_12_5 = [                                              # the six sections' text, from the code before 12.5
    ("none", lambda: [], "5340e4dd0a3c226e1f4934083ba05794a3f53b810f75e0c6eda3ef4f0da64457"),
    ("kept", lambda: [line("2026-12-03", QQQ, QQQ)], "cc6ee563c9b1135ad2e6f1c652910577c712351d653d7ca3b78b3fbfde96fcfc"),
    ("changed", lambda: [line("2026-12-03", QQQ, QQQ), line("2026-12-04", QQQ, WEEKLY, 32)],
     "a56fecf91b002c6c0fb5d28a04be7bfa8c256eb8e23b7221e818cfbfd7e972f7"),
    ("last-day", lambda: [line("2026-12-09", QQQ, TREND)],
     "b17e14a7592f7bb0a45f6cb612e4517d991778684434552eff0e262522a29026"),
    ("not-tracked", lambda: [line("2026-12-04", MOM, WEEKLY)],
     "f0282ceef9a79cc88046cf5b5fcef086ab9831ee4e52705b2e8518519bb832e4"),
]


@pytest.mark.parametrize("name, lines, sha", BEFORE_12_5, ids=[b[0] for b in BEFORE_12_5])
def test_a3_ai_every_other_section_is_byte_for_byte_what_it_was(name, lines, sha):
    import hashlib
    old = ("schema", "forward", "totals", "luck", "changes", "baselines")
    f = with_baselines(FIVE, FOUR)
    for g in (f, with_ai(f), with_ai(f, note=LEFT_OUT), dict(f, ai_trader_note="no decision file in the folder")):
        out = sc.score(lines(), g)
        before = sc.dumps(_old_view(out, old))
        assert hashlib.sha256(before.encode("utf-8")).hexdigest() == sha
        assert list(out) == [*old, "ai_trader"]
        assert sc.dumps(out).startswith(sc.dumps({k: out[k] for k in old})[:-3] + ',\n "ai_trader": {')      # the new section is the file's tail


def test_a3_ai_score_leaves_the_entry_alone_and_the_file_is_the_same_bytes_twice(tmp_path):
    f = with_ai(with_baselines(FIVE, FOUR), note=LEFT_OUT)
    before = json.dumps(f)
    sc.score([line("2026-12-04", QQQ, WEEKLY)], f)
    assert json.dumps(f) == before
    dec, fwd, out = files(tmp_path, [line("2026-12-03", QQQ, QQQ)], f)
    assert cli(dec, fwd, out) == 0
    first = out.read_bytes()
    assert cli(dec, fwd, out) == 0 and out.read_bytes() == first
    card = json.loads(first)
    assert list(card)[-1] == "ai_trader" and card["ai_trader"] == ai([line("2026-12-03", QQQ, QQQ)], f)


def test_20_5_the_scorecard_accepts_a_crypto_pair_as_a_rule():
    pair = {"symbol": "BTC/USD", "strategy": "trend_weekly", "weeks": 26}
    f = forward([(QQQ, [2000, 2000, 2100, 2200, 2310]), (pair, [2000, 2000, 2000, 2100, 2100])],
                [2000, 4000, 4000, 4000, 4200])
    out = sc.score([line("2026-12-04", QQQ, pair)], f)
    (c,) = out["changes"]
    assert c["new_rule"]["label"] == "BTC/USD weekly 26" and c["new_rule"]["status"] == "tracked"


# ---- plan/20, chunk 20.7 (A11): a crypto series is not held to the benchmark's adjustment -----------------------

BTC = {"symbol": "BTC/USD", "strategy": "trend_weekly", "weeks": 26}
BTC_SERIES = {"symbol": "BTC/USD", "feed": "unknown", "adjustment": "unknown", "dividends": None,
              "asset_class": "crypto"}


def with_crypto(f):
    f["series"]["BTC/USD"] = dict(BTC_SERIES)
    return f


def crypto_file():
    return with_crypto(forward([(QQQ, [2000, 2000, 2100, 2200, 2310]), (BTC, [2000, 2000, 2000, 2100, 2100])],
                               [2000, 4000, 4000, 4000, 4200]))


def test_20_7_a11_a_crypto_series_raises_no_adjustment_mismatch(tmp_path):
    f = crypto_file()
    assert sc.benchmark_series(f)["adjustment"] == "all"
    dec, fwd, out = files(tmp_path, [line("2026-12-04", QQQ, BTC)], f)
    assert cli(dec, fwd, out) == 0
    got = json.loads(out.read_text(encoding="utf-8"))
    assert got["changes"][0]["new_rule"]["label"] == "BTC/USD weekly 26"
    assert got["forward"]["benchmark_series"]["symbol"] == "SPY"


def test_20_7_an_equity_symbol_with_another_adjustment_is_still_refused():
    f = crypto_file()
    f["series"]["QQQ"] = series("QQQ", "raw")
    with pytest.raises(sc.ScorecardError, match="adjustment"):
        sc.benchmark_series(f)


def test_20_7_a_pair_without_the_crypto_mark_is_still_held_to_the_adjustment():
    f = crypto_file()
    del f["series"]["BTC/USD"]["asset_class"]
    with pytest.raises(sc.ScorecardError, match="adjustment"):
        sc.benchmark_series(f)


def test_20_7_a_bad_asset_class_is_refused():
    f = crypto_file()
    f["series"]["BTC/USD"]["asset_class"] = "stock"
    with pytest.raises(sc.ScorecardError, match="asset_class"):
        sc.benchmark_series(f)


def test_20_7_the_crypto_mark_needs_a_pair_symbol():
    f = crypto_file()
    f["series"]["QQQ"] = {**series("QQQ", "raw"), "asset_class": "crypto"}
    with pytest.raises(sc.ScorecardError, match="asset_class"):
        sc.benchmark_series(f)


# ---- P2-A pins in the scorecard's overfit section (plan/25, chunk 25.10; ports of p2-opus t_dsr_mono.py and
# t_dsr_sweep.py, made-up data). They pin TODAY's numbers, not a statement that they are right. Spec 24's
# S3-A question (24.5) flips the lone-challenger pins under options (a), (b) or (c); the near-copy pin under
# (a) or (b). tests/test_evidence_bar.py pins the same cases through loop_decision.evidence.

import random  # noqa: E402

P2A_CH = {"symbol": "SPY", "strategy": "buyhold"}
P2A_CROWD = [{"symbol": s, "strategy": "buyhold"} for s in ("IWM", "DIA", "VTI", "TLT", "GLD", "EFA", "XLK")]
P2A_COPIES = [{"symbol": s, "strategy": "buyhold"} for s in ("XLE", "XLF", "XLV", "XLY", "XLP", "XLU")]
P2A_N200 = {"n": 200, "distinct": 200, "effective": 200, "cut": 0.7}


def _p2a_equity(rets):
    out, v = [2000.0], 2000.0
    for r in rets:
        v *= 1 + r
        out.append(v)
    return out


def _p2a_scorecard_dsr(items, counted=P2A_N200):
    """{rule symbol: dsr_at_n} of the overfit section for `items` [(rule, equity curve)], the first the rule in use."""
    n = len(items[0][1])
    bench = [2000.0 * 1.0002 ** i for i in range(n)]
    card = sc.score([], forward(items, bench), counted=counted)
    return {r["label"]: r["dsr_at_n"] for r in card["overfit"]["rules"]}


def test_pin_p2a_scorecard_a_stronger_challenger_stays_below_0_6_among_8_rules():
    # P2-A. The scorecard's DSR of the challenger among 7 other rules at N=200, 60 returns: its yearly Sharpe
    # rises from 3 to 61 and the figure goes 0.0075 to 0.5563, never past 0.6. Flips under S3-A (a), (b) or (c).
    crowd = []
    for s in range(7):
        r = random.Random(1000 + s)
        crowd.append(_p2a_equity([r.gauss(0.0004, 0.01) for _ in range(60)]))
    base = random.Random(5)
    z = [base.gauss(0, 0.01) for _ in range(60)]
    m0 = sum(z) / 60
    got = []
    for mu, want in ((0.002, 0.0075), (0.008, 0.2067), (0.04, 0.5563)):
        ch = _p2a_equity([v - m0 + mu for v in z])
        dsr = _p2a_scorecard_dsr([(P2A_CH, ch)] + list(zip(P2A_CROWD, crowd)))
        got.append(dsr["SPY hold"])
        assert dsr["SPY hold"] == pytest.approx(want, abs=2e-3)
    assert got == sorted(got) and max(got) < 0.6


def test_pin_p2a_scorecard_six_near_copies_of_the_challenger_raise_its_value_at_least_50_times():
    # P2-A. 120 curve dates, N=200: 0.0023 beside two ordinary rules, 0.1249 once six noisy copies of the
    # challenger are in the file, 54 times higher. Flips under S3-A (a) or (b).
    def walk(mu, sig, seed, n=120):
        r = random.Random(seed)
        e = [2000.0]
        for _ in range(n - 1):
            e.append(round(e[-1] * (1 + r.gauss(mu, sig)), 2))
        return e

    def near(eq, seed, eps=0.0003):
        r = random.Random(seed)
        out = [eq[0]]
        for i in range(1, len(eq)):
            out.append(round(out[-1] * (eq[i] / eq[i - 1] + r.gauss(0, eps)), 2))
        return out

    a, b, c = walk(0.002, 0.01, 22), walk(0.0003, 0.012, 3), walk(0.0, 0.011, 4)
    small = [(P2A_CH, a), (P2A_CROWD[0], b), (P2A_CROWD[1], c)]
    big = small + [(r, near(a, 100 + k)) for k, r in enumerate(P2A_COPIES)]
    lo, hi = _p2a_scorecard_dsr(small)["SPY hold"], _p2a_scorecard_dsr(big)["SPY hold"]
    assert lo == pytest.approx(0.0023, abs=1e-4) and hi == pytest.approx(0.1249, abs=2e-3)
    assert hi >= 50 * lo


# ---- A21 (plan/25, chunk 25.12; finding P2-E): the scorecard says when its forward file is old ---------
# Port of p2-sonnet t5.py and p2-opus t_luck_tax.py (the stale part): a forward file that stopped on
# 2026-12-10 was scored beside decisions of 2027-01-20 with nothing said.

def test_a21_with_a_date_a_file_older_than_the_last_session_before_it_is_stale():
    # FIVE ends on Wed 2026-12-09. For --date Mon 2026-12-14 the last session before it is Fri 2026-12-11.
    card = sc.score([], FIVE, as_of="2026-12-14")
    assert card["forward"]["stale"] is True
    assert "2026-12-09" in card["forward"]["note"] and "2026-12-11" in card["forward"]["note"]
    assert "2026-12-14" in card["forward"]["note"] and "stale" in card["forward"]["note"]


def test_a21_a_file_ending_on_the_last_session_before_the_date_is_not_stale():
    for day in ("2026-12-10", "2026-12-09"):           # the day's own file (last session before is 12-09 or 12-08)
        card = sc.score([], FIVE, as_of=day)
        assert card["forward"]["stale"] is False and card["forward"]["note"] is None


def test_a21_a_weekday_session_missing_from_the_curve_is_named():
    ds = [d for d in days(6) if d != "2026-12-08"]     # 12-08 is a Tuesday session with no point
    f = forward([(QQQ, [2000, 2000, 2100, 2200, 2310])], [2000, 4000, 4000, 4000, 4200], ds=ds)
    card = sc.score([], f, as_of="2026-12-10")
    assert card["forward"]["stale"] is False
    assert "2026-12-08" in card["forward"]["note"] and "missing" in card["forward"]["note"]


def test_a21_a_forward_start_that_is_not_the_first_curve_date_is_named():
    ds = days(5, start=date(2026, 12, 4))
    f = forward([(QQQ, [2000, 2100, 2200, 2300, 2400])], [2000, 2000, 2000, 2000, 2000], ds=ds)
    assert f["forward_start"] == "2026-12-03"
    card = sc.score([], f, as_of="2026-12-11")
    assert "forward_start 2026-12-03" in card["forward"]["note"] and "2026-12-04" in card["forward"]["note"]


def test_a21_without_a_date_the_card_is_what_it_was(tmp_path):
    decisions = [line("2026-12-04", QQQ, WEEKLY)]
    old = sc.dumps(sc.score(decisions, FIVE))
    assert list(sc.score(decisions, FIVE)["forward"]) == ["forward_start", "last_date", "days", "benchmark",
                                                           "min_days", "benchmark_series", "benchmark_note"]
    assert "stale" not in old
    assert sc.dumps(sc.score(decisions, FIVE, as_of=None)) == old
    dec = tmp_path / "d.jsonl"
    dec.write_text(json.dumps(decisions[0]) + "\n", encoding="utf-8")
    fwd = tmp_path / "f.json"
    fwd.write_text(json.dumps(FIVE), encoding="utf-8")
    out = tmp_path / "card.json"
    assert sc.main(["--decisions", str(dec), "--forward", str(fwd), "--out", str(out)]) == 0
    assert out.read_text(encoding="utf-8") == old


def test_a21_the_command_line_takes_a_date_and_says_stale(tmp_path, capsys):
    dec = tmp_path / "d.jsonl"
    dec.write_text("", encoding="utf-8")
    fwd = tmp_path / "f.json"
    fwd.write_text(json.dumps(FIVE), encoding="utf-8")
    out = tmp_path / "card.json"
    assert sc.main(["--decisions", str(dec), "--forward", str(fwd), "--out", str(out), "--date", "2026-12-14"]) == 0
    assert json.loads(out.read_text(encoding="utf-8"))["forward"]["stale"] is True
    assert "stale" in capsys.readouterr().out
    assert sc.main(["--decisions", str(dec), "--forward", str(fwd), "--out", str(out), "--date", "nope"]) == 2


# ---- plan/20, chunk 20.9 (A14): a crypto entry of the scorecard is marked costs assumed -------------------------

def test_20_9_a14_every_crypto_entry_of_the_scorecard_is_marked_costs_assumed(tmp_path):
    f = crypto_file()
    dec, fwd, out = files(tmp_path, [line("2026-12-04", QQQ, BTC)], f)
    assert cli(dec, fwd, out) == 0
    got = json.loads(out.read_text(encoding="utf-8"))
    assert got["changes"][0]["new_rule"]["costs_assumed"] is True
    assert "costs_assumed" not in got["changes"][0]["old_rule"]            # a stock rule: no mark
    assert got["costs_assumed_note"] == sc.COSTS_ASSUMED_NOTE
    assert "costs_assumed_note" not in sc.score([line("2026-12-04", QQQ, WEEKLY)], FIVE)   # no crypto, no note


def test_20_9_a14_the_luck_panel_of_a_crypto_rule_is_marked():
    f = with_crypto(forward([(BTC, [2000, 2000, 2000, 2100, 2100]), (QQQ, [2000, 2000, 2100, 2200, 2310])],
                            [2000, 4000, 4000, 4000, 4200]))          # the first entry is the one marked in use
    got = sc.score([], f)
    assert got["luck"]["label"] == "BTC/USD weekly 26" and got["luck"]["costs_assumed"] is True
    assert "costs_assumed" not in sc.score([], FIVE)["luck"]


# ---- 25.15 (A24): the overfit section names the rule in use, the luck panel's rule (port of p2-opus t_overfit.py, part 2)

def _a24_card(decisions):
    eqs = [[2000.0 + i * s for i in range(30)] for s in (1.0, 2.0, 0.5)]
    f = forward([(QQQ, eqs[0]), (WEEKLY, eqs[1]), (TREND, eqs[2])], [2000.0 + i for i in range(30)])
    return f, sc.score(decisions, f, counted={"n": 200, "distinct": 40, "effective": 12, "cut": 0.7})


def test_a24_on_a_change_day_the_overfit_section_marks_the_new_rule_as_in_use():
    f = forward([(QQQ, [2000.0] * 30)], [2000.0] * 30)
    last = f["last_date"]
    _, card = _a24_card([line(last, QQQ, WEEKLY)])
    assert card["luck"]["label"] == "QQQ weekly 26" == card["baselines"]["label"]
    assert [r["label"] for r in card["overfit"]["rules"] if r["current"]] == ["QQQ weekly 26"]


def test_a24_without_a_change_the_forward_files_mark_stands_and_the_cli_line_names_the_rule(tmp_path, capsys):
    f, card = _a24_card([])
    assert [r["label"] for r in card["overfit"]["rules"] if r["current"]] == ["QQQ hold"]
    d = tmp_path / "d.jsonl"
    d.write_text(json.dumps(line(f["last_date"], QQQ, WEEKLY)) + "\n", encoding="utf-8")
    (tmp_path / "f.json").write_text(json.dumps(f), encoding="utf-8")
    (tmp_path / "t.jsonl").write_text("", encoding="utf-8")
    assert sc.main(["--decisions", str(d), "--forward", str(tmp_path / "f.json"), "--out", str(tmp_path / "o.json"),
                    "--trials", str(tmp_path / "t.jsonl")]) == 0
    out = capsys.readouterr().out
    assert "rule in use (QQQ weekly 26) Deflated Sharpe" in out


# ---- 25.16 (A26): pbo and pbo_le_median side by side (port of audit proofs x/c04b_pbo_ties.py, x/c04_pbo_sonnet.py)

def _a26_section(n_rules):
    import numpy as np
    rules = [QQQ, WEEKLY, TREND, MOM][:n_rules]
    m = (np.random.default_rng(0).standard_normal((n_rules, 64)) * 0.01).tolist()      # a seeded null series
    items = [(r, _p2a_equity(row)) for r, row in zip(rules, m)]
    bench = [2000.0 * 1.0002 ** i for i in range(65)]
    return sc.score([], forward(items, bench), counted=P2A_N200)["overfit"]


def test_a26_three_rules_show_both_pbos_and_the_note_says_why_they_differ():
    o = _a26_section(3)
    assert list(o).index("pbo_le_median") == list(o).index("pbo") + 1
    assert o["pbo"] == pytest.approx(0.6714, abs=1e-4)                  # today's value, unchanged
    assert o["pbo_le_median"] == pytest.approx(1.0, abs=1e-4) and o["pbo_le_median"] > o["pbo"]
    assert o["pbo_note"].count(".") == 1 and "odd" in o["pbo_note"] and "middle" in o["pbo_note"]


def test_a26_four_rules_give_equal_pbos_and_no_note():
    o = _a26_section(4)
    assert o["pbo"] == o["pbo_le_median"] == pytest.approx(0.8857, abs=1e-4)
    assert o["pbo_note"] is None


def test_a26_a_null_pbo_has_a_null_pbo_le_median():
    o = sc.score([], forward([(QQQ, [2000.0] * 10)], [2000.0] * 10), counted=P2A_N200)["overfit"]
    assert o["pbo"] is None and o["pbo_le_median"] is None


# ---- 25.28 (A46, A47): a 0-day file, a 1-day return, `helped` return only (ports of p2-sonnet t1.py, p2-opus t_basic.py)

def _a46_zero_day_file():
    ai = {"kind": "ai_trader", "rule": None, "curve": [], "current": False}
    return {"forward_start": "2026-12-03", "last_date": None, "days": 0, "benchmark": "SPY",
            "results": [{"rule": QQQ, "curve": [], "current": True}, {"rule": WEEKLY, "curve": [], "current": False}, ai],
            "baselines": [{"id": "b", "label": "B", "status": "ran", "curve": []}]}


def test_a46_a_zero_day_file_marked_with_empty_curves_gives_a_valid_scorecard(tmp_path, capsys):
    dec, fwd, out = files(tmp_path, [line("2026-12-03", QQQ, WEEKLY)], _a46_zero_day_file())
    reg = tmp_path / "trials.jsonl"
    reg.write_text("", encoding="utf-8")
    assert sc.main(["--decisions", str(dec), "--forward", str(fwd), "--out", str(out), "--trials", str(reg)]) == 0
    card = json.loads(out.read_text(encoding="utf-8"))
    assert card["luck"]["forward_return"] is None and card["luck"]["sentence"]
    assert card["totals"]["forward_days"] == 0 and card["luck"]["forward_days"] == 0
    assert card["changes"][0]["status"] == "not scored yet"
    assert card["overfit"]["pbo"] is None and card["overfit"]["note"]
    assert all(e["return"] is None and e["ahead"] is None and e["note"] for e in card["baselines"]["entries"])
    assert "luck:" in capsys.readouterr().out


def test_a46_one_forward_day_gives_a_null_forward_return_not_zero():
    f = forward([(QQQ, [2000]), (WEEKLY, [2000])], [2000])
    luck = sc.score([], f)["luck"]
    assert luck["forward_return"] is None and luck["verdict"] == sc.TOO_EARLY
    two = forward([(QQQ, [2000, 2010])], [2000, 2005])
    assert sc.score([], two)["luck"]["forward_return"] == 0.005


# ---- A47: `helped` is return only

def test_a47_a_scored_change_says_helped_is_return_only():
    out = sc.score([line("2026-12-04", QQQ, WEEKLY)], FIVE)
    c = out["changes"][0]
    assert c["status"] == "scored" and c["helped_note"] == sc.HELPED_NOTE
    assert "return only" in sc.HELPED_NOTE and "cost" in sc.HELPED_NOTE and "tax" in sc.HELPED_NOTE
    assert list(c)[-1] == "helped_note"                                 # appended: the other keys keep their order
    unscored = sc.score([line("2026-12-09", QQQ, WEEKLY)], FIVE)["changes"][0]
    assert unscored["helped"] is None and "helped_note" not in unscored


# ---- 23.3 (A5): the cash basis beside each return; BIL's series is held to the benchmark's adjustment -----------

def _bil(adjustment="all", **kv):
    """FIVE on the BIL cash basis, with BIL's series described as forward_sim.py writes it."""
    f = json.loads(json.dumps(FIVE))
    f["series"] = {**f["series"], "BIL": series("BIL", adjustment)}
    f["cash_basis"] = "bil"
    f.update(kv)
    return f


def test_23_3_a_bil_series_with_the_benchmarks_adjustment_is_accepted_and_the_basis_is_in_the_card():
    out = sc.score([], _bil())
    assert out["forward"]["cash_basis"] == "bil"
    assert "cash_basis_note" not in out["forward"]


def test_23_3_a_bil_series_with_another_adjustment_is_refused_like_any_series():
    for other in ("raw", "split", None):
        with pytest.raises(sc.ScorecardError) as e:
            sc.score([], _bil(other))
        assert str(e.value).startswith("series.BIL") and "benchmark" in str(e.value)


def test_23_3_a_file_without_the_key_is_basis_none_and_its_card_is_as_it_was():
    assert "cash_basis" not in FIVE and "cash_basis" not in sc.score([], FIVE)["forward"]
    assert sc.cash_basis(FIVE) == "none"


def test_23_3_a_fall_back_note_is_carried_word_for_word():
    note = "basis none for every entry: BIL: no bars file"
    out = sc.score([], _series(cash_basis_note=note))
    assert out["forward"]["cash_basis_note"] == note and "cash_basis" not in out["forward"]


@pytest.mark.parametrize("bad", ["", "none", 1, None, True, ["bil"]])
def test_23_3_a_malformed_cash_basis_is_bad_input(bad):
    with pytest.raises(sc.ScorecardError, match="cash_basis"):
        sc.score([], _bil(cash_basis=bad))


def test_23_3_the_screen_names_the_basis_beside_the_returns(tmp_path, capsys):
    for n, (fwd_file, word) in enumerate(((_bil(), "cash basis bil"), (FIVE, "cash basis none"))):
        (tmp_path / str(n)).mkdir()
        dec, fwd, out = files(tmp_path / str(n), [line("2026-12-04", QQQ, WEEKLY)], fwd_file)
        assert cli(dec, fwd, out) == 0
        lines = capsys.readouterr().out.splitlines()
        assert any(word in x and "not comparable" in x for x in lines)
        returns = [x for x in lines if x.startswith(("loop_scorecard: baseline ", "loop_scorecard: never-change"))
                   and "%" in x]
        assert all(f"[{word}]" in x for x in returns)

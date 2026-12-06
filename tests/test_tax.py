"""After-tax returns from a rate in a file (plan/14, chunk 14.5, part of A3; docs/specs/loop-log.md,
"After-tax fields in the forward file" and "After tax in the scorecard"; ADR-0025).

Every rate here is made up and lives in a temporary file. Nothing reads config/tax.yaml. Made-up bars,
decision lines and forward dicts: no network, and nothing is scored before 2026-12-03.
"""
import json
import os
import sys
from datetime import date, datetime, timezone
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import forward_sim as fs  # noqa: E402
import loop_scorecard as sc  # noqa: E402

from engine import loop_log, tax  # noqa: E402
from engine.metrics import after_tax_return  # noqa: E402

from helpers import costs, relaxed_limits  # noqa: E402
from synth import weekdays, write_csv  # noqa: E402

MADE_UP = 0.25                    # a made-up rate, chosen so the hand sums below are round. Nobody's real rate.
EXAMPLE = ROOT / "config" / "tax.example.yaml"
QQQ = {"symbol": "QQQ", "strategy": "buyhold"}
WEEKLY = {"symbol": "QQQ", "strategy": "trend_weekly", "weeks": 26}
SPY_HOLD = {"symbol": "SPY", "strategy": "buyhold"}
CHOPPY = {"symbol": "QQQ", "strategy": "trend_weekly", "weeks": 2}
DAYS = ["2026-12-03", "2026-12-04", "2026-12-07", "2026-12-08", "2026-12-09"]


def rate_file(tmp_path, text, name="tax.yaml"):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return p


# ---- engine/tax.py: load_rate -------------------------------------------------------------------

@pytest.mark.parametrize("text, rate", [("short_term_tax_rate: 0.25\n", 0.25), ("short_term_tax_rate: 0\n", 0.0),
                                        ("short_term_tax_rate: 1\n", 1.0),
                                        ("# a note\nshort_term_tax_rate: 0.5\nother: x\n", 0.5)])
def test_load_rate_reads_a_number_from_0_to_1(tmp_path, text, rate):
    got = tax.load_rate(rate_file(tmp_path, text))
    assert got == (rate, None) and isinstance(got[0], float)


def test_load_rate_takes_a_path_as_text_too(tmp_path):
    assert tax.load_rate(str(rate_file(tmp_path, "short_term_tax_rate: 0.25\n"))) == (MADE_UP, None)


def test_a_missing_file_is_no_rate(tmp_path):
    assert tax.load_rate(tmp_path / "nothing.yaml") == (None, tax.NO_FILE)


WRONG = [
    ("a list", "- 0.25\n", tax.NOT_A_MAPPING),
    ("a bare number", "0.25\n", tax.NOT_A_MAPPING),
    ("empty", "", tax.NOT_A_MAPPING),
    ("no such key", "tax_rate: 0.25\n", tax.NO_KEY),
    ("text", "short_term_tax_rate: a quarter\n", tax.NOT_A_NUMBER),
    ("a number in quotes", "short_term_tax_rate: '0.25'\n", tax.NOT_A_NUMBER),
    ("nothing after the key", "short_term_tax_rate:\n", tax.NOT_A_NUMBER),
    ("true", "short_term_tax_rate: true\n", tax.NOT_A_NUMBER),
    ("a list for the rate", "short_term_tax_rate: [0.25]\n", tax.NOT_A_NUMBER),
    ("above 1", "short_term_tax_rate: 1.01\n", tax.OUT_OF_RANGE),
    ("a percentage", "short_term_tax_rate: 25\n", tax.OUT_OF_RANGE),
    ("below 0", "short_term_tax_rate: -0.1\n", tax.OUT_OF_RANGE),
    ("not finite", "short_term_tax_rate: .inf\n", tax.OUT_OF_RANGE),
    ("not a number at all", "short_term_tax_rate: .nan\n", tax.OUT_OF_RANGE),
    ("not YAML", "short_term_tax_rate: [0.25\n", tax.NOT_READABLE),
]


@pytest.mark.parametrize("name, text, reason", WRONG, ids=[w[0] for w in WRONG])
def test_a_file_that_is_there_but_wrong_is_no_rate_with_the_reason(tmp_path, name, text, reason):
    assert tax.load_rate(rate_file(tmp_path, text)) == (None, reason)


def test_every_reason_is_a_sentence_of_its_own_and_none_repeats_what_the_file_holds(tmp_path):
    reasons = [tax.NO_FILE, tax.NOT_READABLE, tax.NOT_A_MAPPING, tax.NO_KEY, tax.NOT_A_NUMBER, tax.OUT_OF_RANGE]
    assert len(set(reasons)) == 6 and all(isinstance(r, str) and r for r in reasons)
    for text in ("short_term_tax_rate: 7.77\n", "short_term_tax_rate: seven-seven\n"):
        _, why = tax.load_rate(rate_file(tmp_path, text))
        assert "7.77" not in why and "seven" not in why          # a mistyped rate is not echoed either


def test_a_folder_in_place_of_the_file_is_no_rate(tmp_path):
    assert tax.load_rate(tmp_path) == (None, tax.NOT_READABLE)


def test_the_example_file_as_it_ships_is_refused_and_holds_no_number():
    assert EXAMPLE.is_file()
    assert tax.load_rate(EXAMPLE) == (None, tax.NOT_A_NUMBER)
    doc = yaml.safe_load(EXAMPLE.read_text(encoding="utf-8"))
    assert list(doc) == ["short_term_tax_rate"] and isinstance(doc["short_term_tax_rate"], str)
    assert not any(ch.isdigit() for ch in doc["short_term_tax_rate"])


def test_no_chunk_ships_the_owners_file_and_nothing_reads_it_by_default():
    assert not (ROOT / "config" / "tax.yaml").exists()
    for rel in ("engine/tax.py", "scripts/loop_scorecard.py", "scripts/forward_sim.py"):
        code = (ROOT / rel).read_text(encoding="utf-8")
        body = code.split('"""', 2)[2]                            # the code, without the module's docstring
        assert "tax.yaml" not in body.replace("tax.example.yaml", ""), rel
    with pytest.raises(TypeError):
        tax.load_rate()                                           # the path is always given


# ---- scripts/forward_sim.py: realised_pnl, start_equity and end_equity ---------------------------

def bars_dir(tmp_path, forward=60):
    """SPY creeps up; QQQ climbs three weeks and falls one, so the weekly rule sells and buys back."""
    ds = weekdays(date(2025, 6, 2), 500)
    ds = [d for d in ds if d < fs.FORWARD_START][-300:] + [d for d in ds if d >= fs.FORWARD_START][:forward]
    qqq, p, weeks = [], 100.0, {}
    for d in ds:
        w = weeks.setdefault(tuple(d.isocalendar())[:2], len(weeks))
        p *= 1.004 if w % 4 != 3 else 0.996
        qqq.append(round(p, 4))
    write_csv(tmp_path / "SPY.csv", ds, [100 + 0.01 * i for i in range(len(ds))])
    write_csv(tmp_path / "QQQ.csv", ds, qqq)
    for sym in ("SPY", "QQQ"):
        (tmp_path / f"{sym}.meta.json").write_text(json.dumps({"symbol": sym, "feed": "iex", "adjustment": "all"}))
    return ds


NOW = datetime(2027, 6, 1, tzinfo=timezone.utc)
FIELDS = ["realised_pnl", "start_equity", "end_equity"]


def simulate(tmp_path, cands, cost=None, forward=60):
    bars_dir(tmp_path, forward)
    return fs.simulate(cands, tmp_path, relaxed_limits(), costs(**(cost or {})), now=NOW)


def test_each_result_and_the_benchmark_get_the_three_fields(tmp_path):
    r = simulate(tmp_path, [(CHOPPY, True), (SPY_HOLD, False)])
    for x in r["results"]:
        assert list(x)[-3:] == FIELDS                             # the last three keys of an entry
        assert all(isinstance(x[k], float) for k in FIELDS)
        assert x["start_equity"] == fs.CAPITAL                    # no fill before the first forward close
        assert x["end_equity"] / x["start_equity"] - 1 == pytest.approx(x["total_return"], abs=1e-12)
        assert round(x["end_equity"], 2) == x["curve"][-1][1] and round(x["start_equity"], 2) == x["curve"][0][1]
        assert "realised_pnl" not in x["stressed"]                # the doubled run carries none
    assert list(r["benchmark_result"]) == FIELDS
    keys = list(r)
    assert keys.index("benchmark_result") == keys.index("benchmark_curve") + 1 and keys[-2:] == ["baselines", "shadow"]
    assert all("realised_pnl" not in b for b in r["baselines"])   # the baselines are as they were


def test_spy_held_never_sells_so_it_has_no_realised_gain_and_is_the_benchmark(tmp_path):
    r = simulate(tmp_path, [(SPY_HOLD, True)], cost=dict(half_spread_bps=20.0, slippage_bps=10.0))
    (spy,) = r["results"]
    assert spy["realised_pnl"] == 0.0 and spy["fills"] == 1
    assert r["benchmark_result"] == {k: spy[k] for k in FIELDS}
    assert spy["end_equity"] > spy["start_equity"]                # a gain, all of it unrealised


def test_a_rule_that_ends_out_of_the_market_has_realised_all_of_its_gain(tmp_path):
    # With no costs, a rule that holds nothing at the end has turned every dollar of its gain into
    # realised P&L: end - start. Try a few lengths of forward window until the rule ends flat.
    for n in range(40, 70):
        sub = tmp_path / str(n)
        sub.mkdir()
        (x,) = simulate(sub, [(CHOPPY, True)], forward=n)["results"]
        if x["fills"] >= 2 and x["fills"] % 2 == 0:
            assert x["realised_pnl"] == pytest.approx(x["end_equity"] - x["start_equity"], abs=1e-6)
            assert x["realised_pnl"] != 0
            return
    pytest.fail("the made-up rule never ended out of the market")


def test_no_forward_days_gives_no_benchmark_result(tmp_path):
    r = simulate(tmp_path, [(SPY_HOLD, True)], forward=0)
    assert "benchmark_result" not in r and "benchmark_curve" not in r and r["results"] == []


def test_the_three_fields_are_added_and_every_other_byte_is_what_it_was(tmp_path):
    r = simulate(tmp_path, [(CHOPPY, True), (SPY_HOLD, False)], cost=dict(half_spread_bps=20.0, slippage_bps=10.0))
    text = json.dumps(r, indent=1, default=str)
    old = {k: v for k, v in r.items() if k not in ("benchmark_result", "shadow")}     # `shadow` since 18.8
    old["results"] = [{k: v for k, v in x.items() if k not in FIELDS} for x in r["results"]]
    assert list(old) == ["forward_start", "last_date", "days", "benchmark", "benchmark_series", "series", "results",
                         "benchmark_curve", "costs_used", "cost_model", "opens", "baselines"]
    assert list(old["results"][0]) == ["rule", "label", "current", "total_return", "max_drawdown",
                                       "benchmark_return", "benchmark_max_drawdown", "beats_return", "drawdown_ok",
                                       "fills", "refusals", "curve", "stressed", "fragile"]
    # the older fields, pinned against the engine run directly, as the code before this chunk ran it
    from engine import paper_rules as pr
    from engine.data import load_bars_csv
    from engine.metrics import compute
    for x in old["results"]:
        bars = tuple(b for b in load_bars_csv(str(tmp_path / f"{x['rule']['symbol']}.csv"), symbol=x["rule"]["symbol"])
                     if b.known_at <= NOW)
        curve, fills, refusals = fs._run(pr.build({**x["rule"], "set_on": fs.FORWARD_START, "reason": "-"}), bars,
                                         date.fromisoformat(r["last_date"]), relaxed_limits(), r["costs_used"])
        m = compute([(p.date, p.equity) for p in curve])
        assert (x["total_return"], x["max_drawdown"], x["fills"], x["refusals"]) == (
            m["total_return"], m["max_drawdown"], fills, refusals)
        assert x["curve"] == [[p.date.isoformat(), round(p.equity, 2)] for p in curve]
    # and taking the new keys out of the text leaves text that parses to exactly the older fields
    assert json.loads(json.dumps(old, indent=1, default=str)) == old and "realised_pnl" in text


# ---- scripts/loop_scorecard.py --tax -------------------------------------------------------------

def result(rule, eq, pnl=None, current=False, start=None, end=None):
    x = {"rule": rule, "label": "x", "current": current, "total_return": 9.99, "fills": 1,
         "curve": [[d, e] for d, e in zip(DAYS, eq)]}
    if pnl is not None:
        x.update(realised_pnl=pnl, start_equity=float(eq[0] if start is None else start),
                 end_equity=float(eq[-1] if end is None else end))
    return x


def forward(results, bench=(2000, 2010, 2020, 2030, 2100), bench_pnl=0.0):
    s = {"symbol": "SPY", "feed": "iex", "adjustment": "all", "dividends": True}
    f = {"forward_start": DAYS[0], "last_date": DAYS[-1], "days": 5, "benchmark": "SPY", "benchmark_series": s,
         "series": {"QQQ": dict(s, symbol="QQQ"), "SPY": s}, "results": results,
         "benchmark_curve": [[d, e] for d, e in zip(DAYS, bench)]}
    if bench_pnl is not None:
        f["benchmark_result"] = {"realised_pnl": bench_pnl, "start_equity": float(bench[0]),
                                 "end_equity": float(bench[-1])}
    return f


GAIN = result(QQQ, [2000, 2100, 2150, 2200, 2300], pnl=200.0, current=True)       # +15%, $200 of it realised
LOSS = result(WEEKLY, [2000, 1990, 1950, 1920, 1900], pnl=-150.0)                 # -5%, $150 lost and realised
HELD = result(SPY_HOLD, [2000, 2010, 2020, 2030, 2100], pnl=0.0)                  # +5%, nothing sold
THREE = forward([GAIN, LOSS, HELD])
SECTION = ["rate", "reason", "basis", "benchmark", "entries"]
ENTRY = ["rule", "label", "current", "return_before_tax", "return_after_tax", "note"]


def line(day, before, after, n=31):
    return {"date": day, "action": "kept" if loop_log.rule_key(before) == loop_log.rule_key(after) else "changed",
            "rule_before": before, "rule_after": after, "reason": "made up", "forward_days": 1, "attempt_count": n}


def section(f, rate=MADE_UP, reason=None):
    return sc.score([], f, tax=(rate, reason))["after_tax"]


def test_a3_a_rule_with_a_realised_gain_pays_tax_on_that_gain_only():
    s = section(THREE)
    assert list(s) == SECTION and s["rate"] == MADE_UP and s["reason"] is None
    e = s["entries"][0]
    assert list(e) == ENTRY and e["rule"] == QQQ and e["label"] == "QQQ hold" and e["current"] is True
    # by hand: $2,000 grew to $2,300 (+15%). $200 was realised; a quarter of it, $50, is tax.
    # (2300 - 50) / 2000 - 1 = 0.125. The other $100 of gain is still held and is not taxed.
    assert (e["return_before_tax"], e["return_after_tax"], e["note"]) == (0.15, 0.125, None)
    assert e["return_after_tax"] == round(after_tax_return(2000.0, 2300.0, 200.0, MADE_UP), 6)


def test_a3_a_rule_with_a_realised_loss_gets_no_credit():
    e = section(THREE)["entries"][1]
    assert e["rule"] == WEEKLY and e["current"] is False
    assert (e["return_before_tax"], e["return_after_tax"], e["note"]) == (-0.05, -0.05, None)
    assert section(THREE, rate=1.0)["entries"][1]["return_after_tax"] == -0.05    # at any rate


def test_a3_spy_held_is_the_same_before_and_after_tax():
    for rate in (0.0, MADE_UP, 1.0):
        s = section(THREE, rate=rate)
        assert s["benchmark"] == {"symbol": "SPY", "return_before_tax": 0.05, "return_after_tax": 0.05, "note": None}
        held = s["entries"][2]
        assert held["rule"] == SPY_HOLD and held["return_before_tax"] == held["return_after_tax"] == 0.05


def test_a3_a_rate_of_zero_changes_nothing_and_a_higher_rate_takes_more():
    assert section(THREE, rate=0.0)["entries"][0]["return_after_tax"] == 0.15
    assert section(THREE, rate=0.5)["entries"][0]["return_after_tax"] == 0.1      # (2300 - 100) / 2000 - 1
    assert section(THREE, rate=1.0)["entries"][0]["return_after_tax"] == 0.05     # (2300 - 200) / 2000 - 1


def test_a3_figures_come_from_the_three_fields_not_from_the_curve_or_total_return():
    odd = forward([result(QQQ, [2000, 2100, 2150, 2200, 2300], pnl=80.0, current=True, start=1000.0, end=1200.0)])
    e = section(odd)["entries"][0]
    assert (e["return_before_tax"], e["return_after_tax"]) == (0.2, 0.18)         # (1200 - 20) / 1000 - 1
    assert "9.99" not in sc.dumps(section(odd))


@pytest.mark.parametrize("reason", [tax.NO_FILE, tax.NOT_A_NUMBER, tax.OUT_OF_RANGE])
def test_a3_no_rate_gives_a_null_rate_the_reason_and_no_figures(reason):
    s = section(THREE, rate=None, reason=reason)
    assert list(s) == SECTION
    assert (s["rate"], s["reason"], s["benchmark"], s["entries"]) == (None, reason, None, [])
    assert "return" not in sc.dumps({k: v for k, v in s.items() if k != "basis"})


def test_a3_a_forward_file_from_before_the_fields_gives_null_figures_with_a_reason_not_an_error():
    old = forward([result(QQQ, [2000, 2100, 2150, 2200, 2300], current=True), LOSS], bench_pnl=None)
    s = section(old)
    assert s["rate"] == MADE_UP and s["reason"] is None
    before, after = s["entries"]
    assert (before["return_before_tax"], before["return_after_tax"]) == (None, None)
    assert before["note"] == sc.TAX_NO_FIELDS and "before" in before["note"]
    assert (after["return_before_tax"], after["return_after_tax"], after["note"]) == (-0.05, -0.05, None)
    assert s["benchmark"] == {"symbol": "SPY", "return_before_tax": None, "return_after_tax": None,
                              "note": sc.TAX_NO_FIELDS}


@pytest.mark.parametrize("bad", [dict(realised_pnl="200"), dict(realised_pnl=True), dict(start_equity=0.0),
                                 dict(start_equity=-5.0), dict(end_equity=None), dict(end_equity=float("inf")),
                                 dict(realised_pnl=float("nan"))])
def test_a3_a_field_that_is_not_a_usable_number_gives_null_figures_and_says_so(bad):
    s = section(forward([dict(GAIN, **bad), HELD]))
    e = s["entries"][0]
    assert (e["return_before_tax"], e["return_after_tax"], e["note"]) == (None, None, sc.TAX_BAD_FIELDS)
    assert s["entries"][1]["return_after_tax"] == 0.05            # the next rule is still worked out


def test_a3_one_forward_day_gives_no_figures_never_a_zero():
    f = forward([result(QQQ, [2000], pnl=0.0, current=True)], bench=(2000,))
    f.update(last_date=DAYS[0], days=1)
    s = section(f)
    assert s["entries"][0]["return_before_tax"] is None and s["entries"][0]["note"] == sc.TAX_ONE_DAY
    assert s["benchmark"]["return_after_tax"] is None and s["benchmark"]["note"] == sc.TAX_ONE_DAY


def test_a3_the_ai_trader_is_no_rule_and_gets_no_line():
    ai = dict(result(None, [2000, 2100, 2150, 2200, 2300], pnl=200.0), kind="ai_trader", decisions=2)
    s = section(forward([GAIN, ai]))
    assert [e["rule"] for e in s["entries"]] == [QQQ]


def test_a3_the_section_is_the_last_and_every_other_section_is_what_it_is_without_the_flag():
    for lines in ([], [line("2026-12-03", QQQ, QQQ)], [line("2026-12-04", QQQ, WEEKLY, 32)]):
        plain = sc.score(lines, THREE)
        assert list(plain) == ["schema", "forward", "totals", "luck", "changes", "baselines", "ai_trader"]
        assert plain == sc.score(lines, THREE, tax=None) and plain["schema"] == 3
        for t in ((MADE_UP, None), (None, tax.NO_FILE)):
            full = sc.score(lines, THREE, tax=t)
            assert list(full) == [*plain, "after_tax"] and full["schema"] == 3
            before = sc.dumps(plain)
            assert sc.dumps({k: full[k] for k in plain}) == before
            assert sc.dumps(full).startswith(before[:-3] + ',\n "after_tax": {')   # the new section is the tail


def test_a3_score_leaves_its_inputs_alone():
    before = json.dumps(THREE)
    section(THREE)
    assert json.dumps(THREE) == before


# ---- the command line ---------------------------------------------------------------------------

def files(tmp_path, f=THREE, lines=()):
    dec, fwd = tmp_path / "decisions.jsonl", tmp_path / "forward.json"
    for d in lines:
        loop_log.append(str(dec), d)
    fwd.write_text(json.dumps(f), encoding="utf-8")
    return ["--decisions", str(dec), "--forward", str(fwd)]


def test_cli_with_a_rate_writes_the_section_and_never_prints_the_rate(tmp_path, capsys):
    argv, out = files(tmp_path), tmp_path / "card.json"
    made_up = rate_file(tmp_path, "short_term_tax_rate: 0.37\n")                  # made up, and easy to spot
    assert sc.main([*argv, "--out", str(out), "--tax", str(made_up)]) == 0
    card = json.loads(out.read_bytes())
    assert list(card)[-1] == "after_tax" and card["after_tax"]["rate"] == 0.37
    assert card["after_tax"]["entries"][0]["return_after_tax"] == 0.113           # (2300 - 74) / 2000 - 1
    shown = capsys.readouterr()
    assert "0.37" not in shown.out.replace(str(out), "") and shown.err == ""
    assert "loop_scorecard: after tax: a rate was read; 3 rules and the benchmark\n" in shown.out
    first = out.read_bytes()
    assert sc.main([*argv, "--out", str(out), "--tax", str(made_up)]) == 0 and out.read_bytes() == first


def test_cli_without_the_flag_is_byte_for_byte_what_it_was(tmp_path, capsys):
    argv = files(tmp_path, lines=[line("2026-12-04", QQQ, WEEKLY)])
    plain, taxed = tmp_path / "plain.json", tmp_path / "taxed.json"
    assert sc.main([*argv, "--out", str(plain)]) == 0
    shown = capsys.readouterr().out
    assert "after tax" not in shown and b"after_tax" not in plain.read_bytes()
    assert sc.main([*argv, "--out", str(taxed), "--tax", str(rate_file(tmp_path, "short_term_tax_rate: 0.25\n"))]) == 0
    with_flag = capsys.readouterr().out
    assert [t for t in with_flag.replace(str(taxed), str(plain)).splitlines() if "after tax" not in t] \
        == shown.splitlines()
    text = plain.read_bytes().decode("utf-8")
    assert taxed.read_bytes().decode("utf-8").startswith(text[:-3] + ',\n "after_tax": {')
    # the three new fields of the forward file are not read without the flag: taking them out changes no byte
    bare = json.loads(json.dumps(THREE))
    del bare["benchmark_result"]
    for x in bare["results"]:
        for k in FIELDS:
            del x[k]
    sub = tmp_path / "bare"
    sub.mkdir()
    argv2 = files(sub, bare, lines=[line("2026-12-04", QQQ, WEEKLY)])
    assert sc.main([*argv2, "--out", str(sub / "card.json")]) == 0
    assert (sub / "card.json").read_bytes() == plain.read_bytes()


NO_RATE = [
    ("no file", None, tax.NO_FILE),
    ("the example file as it ships", EXAMPLE.read_text(encoding="utf-8") if EXAMPLE.is_file() else "",
     tax.NOT_A_NUMBER),
    ("a rate above 1", "short_term_tax_rate: 1.5\n", tax.OUT_OF_RANGE),
]


@pytest.mark.parametrize("name, text, reason", NO_RATE, ids=[n[0] for n in NO_RATE])
def test_cli_no_rate_gives_a_null_rate_with_a_reason_and_no_figures(tmp_path, capsys, name, text, reason):
    argv, out = files(tmp_path), tmp_path / "card.json"
    path = tmp_path / "missing.yaml" if text is None else rate_file(tmp_path, text)
    assert sc.main([*argv, "--out", str(out), "--tax", str(path)]) == 0           # never an error
    card = json.loads(out.read_bytes())
    assert card["after_tax"] == {"rate": None, "reason": reason, "basis": sc.TAX_BASIS, "benchmark": None,
                                 "entries": []}
    shown = capsys.readouterr()
    assert f"loop_scorecard: after tax: no rate ({reason})\n" in shown.out and shown.err == ""
    assert "1.5" not in shown.out.replace(str(out), "")


def test_cli_a_bad_forward_file_with_the_flag_still_exits_two_and_writes_nothing(tmp_path, capsys):
    argv, out = files(tmp_path, {"days": 1}), tmp_path / "card.json"
    assert sc.main([*argv, "--out", str(out), "--tax", str(rate_file(tmp_path, "short_term_tax_rate: 0.25\n"))]) == 2
    assert not out.exists() and "bad input" in capsys.readouterr().err


def test_forward_sim_then_the_scorecard_with_a_made_up_rate(tmp_path):
    """The real writer's fields, not this file's copy of them."""
    r = simulate(tmp_path, [(CHOPPY, True), (SPY_HOLD, False)])
    (tmp_path / "f.json").write_text(json.dumps(r, indent=1, default=str))
    f = json.loads((tmp_path / "f.json").read_text())
    s = sc.score([], f, tax=(MADE_UP, None))["after_tax"]
    choppy, held = s["entries"]
    x = f["results"][0]
    assert x["realised_pnl"] > 0 and choppy["note"] is None
    assert choppy["return_before_tax"] == round(x["end_equity"] / x["start_equity"] - 1, 6)
    assert choppy["return_after_tax"] == round(
        (x["end_equity"] - MADE_UP * x["realised_pnl"]) / x["start_equity"] - 1, 6)
    assert choppy["return_after_tax"] < choppy["return_before_tax"]
    assert held["return_before_tax"] == held["return_after_tax"] == s["benchmark"]["return_after_tax"]
    assert s["benchmark"]["return_before_tax"] == s["benchmark"]["return_after_tax"] and s["benchmark"]["note"] is None

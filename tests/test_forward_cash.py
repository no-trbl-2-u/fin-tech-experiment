"""Idle cash in a T-bill fund in the forward simulation (plan/23, chunk 23.2; ADR-0043; closes A2, A3, A4).

`--cash-symbol BIL` runs every entry of the forward file (the rule in force, each candidate, each generated rule, the
never-change shadow and the AI trader's replay) with its idle share held in BIL; the benchmark (SPY held) and the fixed
baselines are as they were. Off, the file is byte for byte what it was. Made-up bars only: no network, no data/ file,
nothing in the holdout.

The golden files in tests/fixtures/forward_cash/ were built by the code before this chunk (base 4d664d8,
`scripts/forward_sim.py` and `engine/grid.py` as they were there), from the made-up bars and config files beside them:

    python scripts/forward_sim.py --now 2026-12-17T00:10:00 --bars-dir tests/fixtures/forward_cash/bars \\
        --out tests/fixtures/forward_cash/expected_off.json --candidates tests/fixtures/forward_cash/candidates.yaml \\
        --rules tests/fixtures/forward_cash/rules.yaml --generated tests/fixtures/forward_cash/generated.yaml \\
        --ai-decisions tests/fixtures/forward_cash/ai_trader --limits tests/fixtures/forward_cash/limits.yaml \\
        --costs tests/fixtures/forward_cash/costs.yaml

and `grid_rows()` below for expected_grid_rows.json. A golden file, not a run of the old script from git: it needs no
git history (a shallow clone has none) and keeps the old answer fixed even after the script moves on. The bars, the
limits and the costs are files too, so neither the calendar package nor a change to config/ moves the answer.
"""
import json
import shutil
import sys
from datetime import date
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import forward_sim as fs  # noqa: E402

from engine import grid, loop_log, trials  # noqa: E402
from engine.fetch import Row, write_bars  # noqa: E402
from engine.strategies import floor_qty  # noqa: E402
from helpers import costs, relaxed_limits  # noqa: E402
from synth import weekdays, write_csv  # noqa: E402

pytest.importorskip("exchange_calendars")             # the AI trader's sessions in the fixture need it

FIX = ROOT / "tests" / "fixtures" / "forward_cash"
NOW = "2026-12-17T00:10:00"


def argv(bars, out, *extra, fix=FIX):
    return ["--now", NOW, "--bars-dir", str(bars), "--out", str(out),
            "--candidates", str(fix / "candidates.yaml"), "--rules", str(fix / "rules.yaml"),
            "--generated", str(fix / "generated.yaml"), "--ai-decisions", str(fix / "ai_trader"),
            "--limits", str(fix / "limits.yaml"), "--costs", str(fix / "costs.yaml"), *extra]


def grid_rows():
    """The rows of a grid without `cash_rate` on the made-up bars in the fixture (the text of the golden file)."""
    g = FIX / "grid"
    spec = grid.load_spec({
        "symbols": ["SPY"], "csv": str(g / "spy.csv"), "window": {"start": "2018-03-29", "end": "2021-04-10"},
        "strategies": [{"name": "buyhold"}, {"name": "buyhold", "vol_target": 0.15},
                       {"name": "trend_weekly", "weeks": [4]}],
        "dials": {"cost_multiplier": [1]},
        "limits": str(FIX / "limits.yaml"), "costs": str(FIX / "costs.yaml")})
    assert spec["cash_rate"] is None
    return json.dumps(grid.run_grid(spec)["results"], indent=1, sort_keys=True, default=str) + "\n"


# ---- A2: with the switch off, nothing moves ------------------------------------------------------

def test_a2_forward_file_without_the_switch_is_byte_identical_to_the_one_the_unchanged_code_built(tmp_path):
    assert fs.main(argv(FIX / "bars", tmp_path / "o.json")) == 0
    assert (tmp_path / "o.json").read_bytes() == (FIX / "expected_off.json").read_bytes()
    assert "cash_basis" not in json.loads((tmp_path / "o.json").read_text())


def test_a2_a_grid_without_cash_rate_gives_the_rows_it_gave_before():
    assert grid_rows() == (FIX / "expected_grid_rows.json").read_text()


# ---- A3: with --cash-symbol BIL the idle share is held in BIL ------------------------------------

COST = dict(half_spread_bps=0.5, slippage_bps=1.0)          # the costs file's own numbers (config/costs.yaml)
AT_ZERO = {"symbol": "QQQ", "strategy": "trend_weekly", "weeks": 4}      # QQQ falls: always out
AT_FULL = {"symbol": "QQQ", "strategy": "buyhold"}                       # always in
GENERATED = {"symbol": "QQQ", "strategy": "tsmom", "months": 1}          # QQQ falls: always out


def a3_setup(t, bil_open=None, ai=None):
    """SPY climbs, QQQ falls with a zigzag (so its 15% vol target is partly in), BIL is flat at 100 to the second
    forward day (the first fill's open) and then climbs to 101 on the last. The rule in force is the shadow's rule
    (QQQ hold + vol target 15%), so the shadow and the rule in force are one rule on two paths."""
    ds = weekdays(date(2026, 5, 1), 200)
    pre, fwd = [d for d in ds if d < fs.FORWARD_START][-120:], [d for d in ds if d >= fs.FORWARD_START][:10]
    ds = pre + fwd
    write_csv(t / "SPY.csv", ds, [round(600 + 0.3 * i, 4) for i in range(len(ds))])
    write_csv(t / "QQQ.csv", ds, [round((500 - 2.0 * i) * (1.006 if i % 2 else 0.994), 4) for i in range(len(ds))])
    k = len(pre) + 1                                       # the second forward day: the first fill
    bil = [100.0] * (k + 1) + [round(100 + (i + 1) / (len(ds) - k - 1), 6) for i in range(len(ds) - k - 1)]
    assert bil[k] == 100.0 and bil[-1] == 101.0
    write_csv(t / "BIL.csv", ds, bil)
    (t / "c.yaml").write_text(yaml.safe_dump([AT_FULL, AT_ZERO]))
    (t / "g.yaml").write_text(yaml.safe_dump([GENERATED]))
    (t / "r.yaml").write_text("symbol: QQQ\nstrategy: buyhold\nvol_target: 0.15\nset_on: 2026-12-04\nreason: x\n")
    (t / "lim.yaml").write_text(yaml.safe_dump(relaxed_limits()))
    (t / "cost.yaml").write_text(yaml.safe_dump(costs(**COST)))
    if ai:
        (t / "ai").mkdir()
        for day, targets in ai(fwd):
            (t / "ai" / f"{day.isoformat()}.json").write_text(json.dumps(
                {"session": day.isoformat(), "written_at": f"{day.isoformat()}T14:29:00Z", "targets": targets,
                 "reason": "made up"}), encoding="utf-8")
    return fwd


def a3_run(t, *extra, out="o.json"):
    last = (t / "SPY.csv").read_text().strip().split("\n")[-1].split(",")[0]
    nxt = date.fromisoformat(last).toordinal() + 1
    args = ["--now", f"{date.fromordinal(nxt).isoformat()}T00:10:00", "--bars-dir", str(t), "--out", str(t / out),
            "--candidates", str(t / "c.yaml"), "--rules", str(t / "r.yaml"), "--generated", str(t / "g.yaml"),
            "--limits", str(t / "lim.yaml"), "--costs", str(t / "cost.yaml"), *extra]
    if (t / "ai").is_dir():
        args += ["--ai-decisions", str(t / "ai")]
    assert fs.main(args) == 0
    return json.loads((t / out).read_text())


def by_label(r):
    return {x["label"]: x for x in r["results"]}


def test_a3_a_rule_at_zero_earns_bils_rise_less_the_spread(tmp_path):
    a3_setup(tmp_path)
    off, on = by_label(a3_run(tmp_path, out="off.json")), by_label(a3_run(tmp_path, "--cash-symbol", "BIL"))
    zero_off, zero_on = off["QQQ weekly 4"], on["QQQ weekly 4"]
    assert zero_off["total_return"] == 0.0 and zero_off["fills"] == 0          # basis none: idle cash earns nothing
    assert all(w == {"BIL": 1.0, "QQQ": 0.0} for _, w in zero_on["weights"])
    adj = (COST["half_spread_bps"] + COST["slippage_bps"]) / 10_000
    qty = floor_qty(2000.0 / (100.0 * (1 + 0.005 + adj)))  # sized on the close, with the run's sizing buffer
    gain = qty * (101.0 - 100.0 * (1 + adj))               # bought at the open plus spread and slippage
    assert zero_on["fills"] == 1 and zero_on["curve"][-1][1] == round(2000.0 + gain, 2)
    assert zero_on["total_return"] == pytest.approx(gain / 2000.0, abs=1e-12)
    assert 0.0097 < zero_on["total_return"] < 0.01 - adj * 0.99   # 1%, less the spread (the sizing buffer keeps 0.5% cash)
    assert zero_on["benchmark_return"] == zero_off["benchmark_return"]         # SPY held: the same on both bases


def test_a3_a_rule_at_100_percent_holds_no_bil(tmp_path):
    a3_setup(tmp_path)
    off, on = by_label(a3_run(tmp_path, out="off.json")), by_label(a3_run(tmp_path, "--cash-symbol", "BIL"))
    full_off, full_on = off["QQQ hold"], on["QQQ hold"]
    assert all(w["BIL"] == 0.0 and w["QQQ"] == 1.0 for _, w in full_on["weights"])
    for k in ("curve", "fills", "refusals", "total_return", "realised_pnl", "stressed"):
        assert full_on[k] == full_off[k], k


def test_a3_a_rule_in_and_out_holds_bil_only_on_its_days_out():
    """The fixture's QQQ weekly 4 is at 0 on some forward days and at 100% on others (its weights say so)."""
    import tempfile
    with tempfile.TemporaryDirectory() as t:
        assert fs.main(argv(FIX / "bars", Path(t) / "o.json", "--cash-symbol", "BIL")) == 0
        on = by_label(json.loads((Path(t) / "o.json").read_text()))
    off = by_label(json.loads((FIX / "expected_off.json").read_text()))
    w_on, w_off = on["QQQ weekly 4"]["weights"], off["QQQ weekly 4"]["weights"]
    assert {w["QQQ"] for _, w in w_off} == {0.0, 1.0}
    assert [[d, {"QQQ": w["QQQ"], "BIL": 1.0 - w["QQQ"]}] for d, w in w_off] == w_on
    assert on["QQQ weekly 4"]["fills"] > off["QQQ weekly 4"]["fills"]          # it sells BIL to buy QQQ and back


def test_a3_the_shadow_every_candidate_generated_rule_and_the_ai_trader_use_the_same_path(tmp_path):
    a3_setup(tmp_path, ai=lambda fwd: [(fwd[2], {})])   # the AI trader in cash throughout: all of it in BIL
    off, on = a3_run(tmp_path, out="off.json"), a3_run(tmp_path, "--cash-symbol", "BIL")
    r_on, r_off = by_label(on), by_label(off)
    assert on["cash_basis"] == "bil" and "cash_basis_note" not in on and "cash_basis" not in off
    cur = next(x for x in on["results"] if x["current"])
    assert cur["rule"] == fs.SHADOW_RULE and any(0 < w["QQQ"] < 1 for _, w in cur["weights"])
    assert all(w["BIL"] == pytest.approx(1 - w["QQQ"]) for _, w in cur["weights"])
    # the shadow and the rule in force are one rule: on the same path they agree, on both bases
    assert on["shadow"]["curve"] == cur["curve"] and on["shadow"]["fills"] == cur["fills"]
    assert off["shadow"]["curve"] == next(x for x in off["results"] if x["current"])["curve"]
    assert on["shadow"]["total_return"] > off["shadow"]["total_return"]       # its idle share earned BIL's rise
    gen = r_on["QQQ momentum 1m"]
    assert gen["generated"] is True and all(w == {"BIL": 1.0, "QQQ": 0.0} for _, w in gen["weights"])
    assert gen["curve"] == r_on["QQQ weekly 4"]["curve"]                     # both at 0: the same BIL holding
    ai = by_label(on)[fs.AI_LABEL]
    assert ai["curve"] == r_on["QQQ weekly 4"]["curve"] and r_off[fs.AI_LABEL]["total_return"] == 0.0
    # the benchmark holds no cash: the same on both bases
    assert on["benchmark_curve"] == off["benchmark_curve"] and on["benchmark_result"] == off["benchmark_result"]
    assert on["baselines"] == off["baselines"]                                # fixed references, no flag moves them
    assert on["series"]["BIL"] == {"symbol": "BIL", "feed": "unknown", "adjustment": "unknown", "dividends": None}
    assert "BIL" in on["opens"] and "BIL" not in off["opens"]


def test_a3_the_file_says_cash_basis_bil_just_before_costs_used_and_the_scorecard_reads_it():
    import tempfile
    import loop_scorecard as sc
    with tempfile.TemporaryDirectory() as t:
        assert fs.main(argv(FIX / "bars", Path(t) / "o.json", "--cash-symbol", "BIL")) == 0
        on = json.loads((Path(t) / "o.json").read_text())
    keys = list(on)
    assert on["cash_basis"] == "bil" and keys[keys.index("cash_basis") + 1] == "costs_used" and keys[-1] == "shadow"
    off = json.loads((FIX / "expected_off.json").read_text())
    assert [k for k in keys if k != "cash_basis"] == list(off)
    assert on["series"]["BIL"]["adjustment"] == on["benchmark_series"]["adjustment"] == "all"
    sc.load_forward(on)                                   # the scorecard's reader ignores the key it does not know
    assert sc.benchmark_series(on)["adjustment"] == "all"


# ---- decision 6: the switch never enters a rule ---------------------------------------------------

def test_d6_rules_and_their_keys_are_the_same_on_both_bases_and_n_does_not_grow(tmp_path):
    off = json.loads((FIX / "expected_off.json").read_text())
    reg = tmp_path / "trials.jsonl"
    assert fs.main(argv(FIX / "bars", tmp_path / "a.json", "--trials", str(reg))) == 0
    first = reg.read_text()
    assert fs.main(argv(FIX / "bars", tmp_path / "o.json", "--cash-symbol", "BIL", "--trials", str(reg))) == 0
    on = json.loads((tmp_path / "o.json").read_text())
    assert reg.read_text() == first                       # the same rules on the cash basis are not new trials
    assert [x["rule"] for x in on["results"]] == [x["rule"] for x in off["results"]]
    assert [loop_log.rule_key(x["rule"]) for x in on["results"] if x["rule"]] == \
           [loop_log.rule_key(x["rule"]) for x in off["results"] if x["rule"]]
    assert [x["label"] for x in on["results"]] == [x["label"] for x in off["results"]]
    assert [d["key"] for d in trials.from_forward(on)] == [d["key"] for d in trials.from_forward(off)]


# ---- A4: one basis for the whole file -------------------------------------------------------------

def copy_bars(tmp_path):
    shutil.copytree(FIX / "bars", tmp_path / "bars")
    return tmp_path / "bars"


def drop_rows(csv, *days):
    lines = csv.read_text().split("\n")
    csv.write_text("\n".join(x for x in lines if x.split(",")[0] not in days))


def fallback_is_the_off_file_plus_the_note(tmp_path, bars):
    """The file of a run that fell back: byte for byte the golden file once its one new key is taken out."""
    assert fs.main(argv(bars, tmp_path / "o.json", "--cash-symbol", "BIL")) == 0
    on = json.loads((tmp_path / "o.json").read_text())
    assert "cash_basis" not in on
    keys = list(on)
    assert keys[keys.index("cash_basis_note") + 1] == "costs_used"
    note = on.pop("cash_basis_note")
    assert (json.dumps(on, indent=1, default=str)).encode() == (FIX / "expected_off.json").read_bytes()
    assert all("BIL" not in w for x in on["results"] if "weights" in x for _, w in x["weights"])
    return note


@pytest.mark.parametrize("missing", ["2026-12-16", "2026-12-09"])          # only the last date; one in the middle
def test_a4_bil_missing_a_forward_date_scores_every_entry_on_basis_none_and_says_why(tmp_path, missing, capsys):
    bars = copy_bars(tmp_path)
    drop_rows(bars / "BIL.csv", missing)
    note = fallback_is_the_off_file_plus_the_note(tmp_path, bars)
    assert note == f"basis none for every entry: BIL: no completed bar on {missing}, a forward day of the benchmark's"
    assert f"cash basis: none ({note})" in capsys.readouterr().out


def test_a4_no_bil_file_another_adjustment_or_an_extra_date_fall_back_whole(tmp_path):
    bars = copy_bars(tmp_path)
    (bars / "BIL.csv").unlink()
    assert fallback_is_the_off_file_plus_the_note(tmp_path, bars).endswith("BIL: no bars file")
    shutil.rmtree(bars)
    bars = copy_bars(tmp_path)
    rows = [Row(date.fromisoformat(x.split(",")[0]), *map(float, x.split(",")[1:]))
            for x in (bars / "BIL.csv").read_text().split("\n")[1:] if x]
    write_bars(rows, bars / "BIL.csv", "BIL", "iex", "raw", overwrite=True)
    assert fallback_is_the_off_file_plus_the_note(tmp_path, bars).endswith(
        "BIL: its bars' adjustment is 'raw', the benchmark's is 'all'")
    shutil.rmtree(bars)
    bars = copy_bars(tmp_path)
    lines = (bars / "BIL.csv").read_text().split("\n")
    at = next(i for i, x in enumerate(lines) if x.startswith("2026-12-11"))
    (bars / "BIL.csv").write_text("\n".join(lines[:at + 1] + ["2026-12-12" + lines[at][10:]] + lines[at + 1:]))
    assert fallback_is_the_off_file_plus_the_note(tmp_path, bars).startswith(   # a Saturday: never on the fund basis
        "basis none for every entry: BIL: ")


# ---- crypto, the cash fund as a rule, the command line ---------------------------------------------

def test_a_crypto_entry_holds_no_bil_and_is_not_run_on_the_bil_basis(tmp_path):
    import test_forward_sim as tf
    tf.crypto_setup(tmp_path)
    sessions = [date.fromisoformat(x.split(",")[0]) for x in (tmp_path / "SPY.csv").read_text().split("\n")[1:] if x]
    write_csv(tmp_path / "BIL.csv", sessions, [round(90 + 0.001 * i, 4) for i in range(len(sessions))])
    assert tf.run(tmp_path) == 0
    off = tf.out(tmp_path)
    assert tf.run(tmp_path, "--cash-symbol", "BIL") == 0
    on = tf.out(tmp_path)
    assert [x["label"] for x in off["results"]][-1] == "BTC/USD weekly 4"
    assert [x["label"] for x in on["results"]] == [x["label"] for x in off["results"]][:-1]
    assert on["not_run"] == [{"rule": tf.BTC_WEEKLY, "label": "BTC/USD weekly 4", "current": False,
                              "reason": "BTC/USD: a crypto pair holds no BIL (another asset class and calendar), and "
                                        "this file is on the BIL cash basis; it is scored on basis none, in a run "
                                        "without --cash-symbol"}]
    assert on["cash_basis"] == "bil" and on["baselines"] == off["baselines"]


def test_a_rule_on_the_cash_fund_itself_is_not_run_on_that_basis(tmp_path):
    a3_setup(tmp_path)
    (tmp_path / "c.yaml").write_text(yaml.safe_dump([AT_FULL, {"symbol": "BIL", "strategy": "buyhold"}]))
    on = a3_run(tmp_path, "--cash-symbol", "BIL")
    assert [x["rule"]["symbol"] for x in on["not_run"]] == ["BIL"] and on["cash_basis"] == "bil"
    assert "BIL hold" in by_label(a3_run(tmp_path, out="off.json"))


def test_list_symbols_names_the_cash_fund_and_a_bad_one_is_refused(tmp_path, capsys):
    base = ["--candidates", str(FIX / "candidates.yaml"), "--rules", str(FIX / "rules.yaml"), "--list-symbols"]
    assert fs.main(base) == 0
    assert capsys.readouterr().out.split() == ["QQQ", "SPY"]
    assert fs.main(base + ["--cash-symbol", "BIL"]) == 0
    assert capsys.readouterr().out.split() == ["BIL", "QQQ", "SPY"]
    for bad in ("BTC/USD", "bil", "SPY"):
        with pytest.raises(SystemExit):
            fs.main(base + ["--cash-symbol", bad])

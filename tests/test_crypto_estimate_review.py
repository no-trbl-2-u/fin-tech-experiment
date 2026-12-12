"""Spec 37, chunk 37.15 (A?cpt-estimate-review): the day's crypto analytics carry an `estimates` block read from the day's
estimates file (results/cryptotrade/estimates/<DATE>.jsonl, git-ignored), and the weekly review adds it up from the day
files alone. Record-only: nothing reads these numbers to decide anything. Made-up ledger, made-up bars, no network."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import test_crypto_analytics as ax  # noqa: E402   the analytics fixtures
import crypto_analytics as cli  # noqa: E402

CER_DAY = ax.DAY
CER_NOTE = "an estimate on the latest trade price, after the sell fee: record only"


def cer_held(sym="BTC/USD", usd=10.0, r=0.5, **over):
    row = {"symbol": sym, "qty": 0.02, "entry_fill": 50000.0, "avg_entry": 50100.0, "stop": 49000.0, "target": 52000.0,
           "price": 50600.0, "price_time": f"{CER_DAY}T14:00:00Z", "price_age_seconds": 3.0, "result_usd": usd,
           "result_r": r, "held_minutes": 30.0, "unavailable": None}
    row.update(over)
    return row


def cer_best(sym=None, **over):
    row = {"symbol": sym, "entry": 3000.0 if sym else None, "stop": 2900.0 if sym else None,
           "target": 3200.0 if sym else None, "reason": "why"}
    row.update(over)
    return row


def cer_line(at="14:00", held=(), best=None, **over):
    line = {"kind": "estimate", "estimate": True, "date": CER_DAY, "at_utc": f"{CER_DAY}T{at}:00Z",
            "fee_taker_bps": 25, "held": list(held), "best": best or cer_best(), "notes": [CER_NOTE]}
    line.update(over)
    return line


def cer_put(w, lines, raw=None):
    d = w.out / "estimates"
    d.mkdir(parents=True, exist_ok=True)
    text = "".join(json.dumps(x, sort_keys=True) + "\n" for x in lines) + (raw or "")
    (d / f"{CER_DAY}.jsonl").write_text(text, encoding="utf-8")


def cer_world(tmp_path, lines=None, raw=None):
    Path(tmp_path).mkdir(parents=True, exist_ok=True)
    w = ax.World(tmp_path, candidates=False)
    if lines is not None or raw is not None:
        cer_put(w, lines or [], raw)
    code, res = w.run()
    assert code == 0, res
    return w


def test_cer_a_day_with_no_estimates_file_has_the_block_marked_not_recorded_with_zero_counts_and_no_missing_row(tmp_path):
    w = cer_world(tmp_path)
    e = w.rec()["estimates"]
    assert e["recorded"] is False and e["checks"] == 0 and e["coins"] == 0 and e["best_named"] == 0
    assert e["held"] == [] and "no estimates file" in e["why"]
    assert all("estimates" not in m["where"] for m in w.rec()["missing"])


def test_cer_an_empty_estimates_file_is_recorded_with_zero_checks(tmp_path):
    e = cer_world(tmp_path, raw="").rec()["estimates"]
    assert e["recorded"] is True and e["checks"] == 0 and e["why"] is None


def test_cer_the_block_counts_checks_coins_and_checks_naming_a_best_and_carries_each_coins_last_result(tmp_path):
    lines = [cer_line("13:15", [cer_held("BTC/USD", 4.0, 0.2)], cer_best()),
             cer_line("13:30", [cer_held("BTC/USD", 6.0, 0.3), cer_held("ETH/USD", -2.0, -0.4)], cer_best("SOL/USD")),
             cer_line("13:45", [cer_held("BTC/USD", 10.5, 0.52)], cer_best("SOL/USD")),
             cer_line("14:00", [], cer_best())]
    w = cer_world(tmp_path, lines)
    e = w.rec()["estimates"]
    assert (e["recorded"], e["checks"], e["coins"], e["best_named"], e["why"]) == (True, 4, 2, 2, None)
    assert e["held"] == [
        {"symbol": "BTC/USD", "at_utc": f"{CER_DAY}T13:45:00Z", "result_usd": 10.5, "result_r": 0.52, "unavailable": None},
        {"symbol": "ETH/USD", "at_utc": f"{CER_DAY}T13:30:00Z", "result_usd": -2.0, "result_r": -0.4, "unavailable": None}]
    assert set(e) == {"recorded", "checks", "coins", "best_named", "held", "why", "note"}


def test_cer_a_coin_whose_price_could_not_be_read_keeps_its_nulls_and_the_error_type(tmp_path):
    held = cer_held("BTC/USD", None, None, price=None, price_time=None, price_age_seconds=None, unavailable="OSError")
    e = cer_world(tmp_path, [cer_line("13:15", [cer_held()]), cer_line("13:30", [held])]).rec()["estimates"]
    assert e["held"] == [{"symbol": "BTC/USD", "at_utc": f"{CER_DAY}T13:30:00Z", "result_usd": None, "result_r": None,
                          "unavailable": "OSError"}]


def test_cer_a_bad_line_is_a_missing_row_and_never_an_exception_and_the_good_lines_still_count(tmp_path):
    bad = ["not json at all", json.dumps([1, 2]), json.dumps({"kind": "other"}),
           json.dumps(cer_line(held=[cer_held(result_usd="9")])), json.dumps(cer_line(held=["x"])),
           json.dumps(cer_line(best="x"))]
    w = cer_world(tmp_path, [cer_line("13:15", [cer_held()])], raw="\n".join(bad) + "\n")
    rec = w.rec()
    assert rec["estimates"]["checks"] == 1 and rec["estimates"]["recorded"] is True
    rows = [m for m in rec["missing"] if m["where"].startswith("estimates line")]
    assert [m["where"] for m in rows] == [f"estimates line {n}" for n in range(2, 8)]
    assert all(m["field"] == "estimates" and m["why"] for m in rows)


def test_cer_an_unreadable_estimates_file_is_a_missing_row_and_not_recorded(tmp_path):
    w = ax.World(tmp_path, candidates=False)
    d = w.out / "estimates"
    d.mkdir(parents=True)
    (d / f"{CER_DAY}.jsonl").write_bytes(b"\xff\xfe\x00bad")
    assert w.run()[0] == 0
    rec = w.rec()
    assert rec["estimates"]["recorded"] is False and rec["estimates"]["checks"] == 0
    assert [m["where"] for m in rec["missing"] if "estimates" in m["where"]] == ["estimates"]


def test_cer_the_estimates_dir_option_names_another_folder(tmp_path):
    w = ax.World(tmp_path, candidates=False)
    other = tmp_path / "elsewhere"
    other.mkdir()
    (other / f"{CER_DAY}.jsonl").write_text(json.dumps(cer_line(held=[cer_held()])) + "\n", encoding="utf-8")
    assert w.run("--estimates-dir", str(other))[0] == 0
    assert w.rec()["estimates"]["checks"] == 1


def _cer_other(rec):
    out = {k: v for k, v in rec.items() if k != "estimates"}
    out["missing"] = [m for m in rec["missing"] if not m["where"].startswith("estimates")]
    return json.dumps(out, sort_keys=True)


def test_cer_no_other_byte_of_the_day_file_changes_whatever_the_estimates_hold(tmp_path):
    base = cer_world(tmp_path / "a")
    base_other = _cer_other(base.rec())
    cases = [[cer_line(held=[cer_held()], best=cer_best("SOL/USD"))], [cer_line(held=[cer_held(usd=-9e3, r=-3.0)])],
             None]
    for n, lines in enumerate(cases):
        (tmp_path / f"c{n}").mkdir()
        w = cer_world(tmp_path / f"c{n}", lines, raw="garbage\n" if lines is None else None)
        assert _cer_other(w.rec()) == base_other, n
    # and the file with the block cut out is the file the script wrote before this chunk: same bytes except the key
    text = base.path.read_text(encoding="utf-8")
    assert text.count('"estimates"') == 1


def test_cer_the_same_inputs_give_the_same_bytes(tmp_path):
    w = cer_world(tmp_path, [cer_line(held=[cer_held()])])
    first = w.path.read_bytes()
    assert w.run()[0] == 0
    assert w.path.read_bytes() == first


def test_cer_the_run_summary_names_the_estimate_count(tmp_path):
    w = ax.World(tmp_path, candidates=False)
    cer_put(w, [cer_line(), cer_line("14:15")])
    code, res = w.run()
    assert code == 0 and res["estimates"] == 2


# ---- record-only: the key is named by the readers and the script alone ---------------------------------------------------

CER_KEY = re.compile(r"estimates_block|[\"']estimates[\"']|\.estimates\b|\bestimates\s*:")
CER_ALLOWED = {"scripts/crypto_analytics.py", "scripts/weekly/coin_track.py", "scripts/weekly/analytics_blocks.py",
               "docs/dashboard/weekly-template.html", "scripts/crypto_estimate.py"}


def test_cer_no_module_outside_the_analytics_the_weekly_readers_the_template_and_the_script_names_the_key():
    globs = ("scripts/**/*.py", "scripts/**/*.mjs", "engine/**/*.py", "config/**/*", ".claude/**/*.py",
             ".github/**/*.yml", "docs/**/*.html", "docs/**/*.js", "src/**/*.ts", "src/**/*.tsx")
    offenders, seen = [], set()
    for g in globs:
        for p in ROOT.glob(g):
            if not p.is_file() or "__pycache__" in p.parts or "node_modules" in p.parts:
                continue
            rel = p.relative_to(ROOT).as_posix()
            seen.add(rel)
            try:
                text = p.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            if CER_KEY.search(text) and rel not in CER_ALLOWED:
                offenders.append(rel)
    assert offenders == []
    for name in sorted(CER_ALLOWED - {"scripts/crypto_estimate.py"}):
        assert CER_KEY.search((ROOT / name).read_text(encoding="utf-8")), name       # not vacuous


def test_cer_the_analytics_reads_the_estimates_file_only_and_imports_no_order_path():
    text = (ROOT / "scripts" / "crypto_analytics.py").read_text(encoding="utf-8")
    assert "import crypto_estimate" not in text and "from crypto_estimate" not in text
    assert cli.ESTIMATES_SUB == "estimates"

"""Plan 38, chunks 38.2, 38.3, 38.4 and 38.5 (A2, A3, A4, A5, A6, A7, A8): scripts/weekly_review.py adds up a week of paper results.

Everything runs on the hand-made records in tests/fixtures/weekly/ (hash chains built with the repo's own hashing,
checked by a test). No network, no keys, no git except one throwaway repository made in tmp_path.
"""
import ast
import copy
import hashlib
import io
import json
import re
import shutil
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

import weekly_review as wr  # noqa: E402
from engine.daytrade import config as dtconfig  # noqa: E402
import daytrade_report as report_cli  # noqa: E402
from engine.ledger import GENESIS, _hash  # noqa: E402

FX = Path(__file__).resolve().parent / "fixtures" / "weekly"
UTC = timezone.utc
WEEK = "2026-W50"          # Saturday 2026-12-05 to Saturday 2026-12-12; Monday 2026-12-07


def run(tmp_path, *extra, week=WEEK, out_name="out"):
    out = io.StringIO()
    code = wr.main(["--week", week, "--out-dir", str(tmp_path / out_name), *map(str, extra)], out=out)
    return code, json.loads(out.getvalue()), tmp_path / out_name


def all_inputs():
    return ["--paper-ledger", FX / "paper_ledger.jsonl", "--decisions", FX / "decisions.jsonl",
            "--forward-dir", FX / "forward", "--stock-ledger", FX / "stock_ledger.jsonl",
            "--actions-json", FX / "actions.json"]


def weekly(tmp_path, *extra):
    code, res, out_dir = run(tmp_path, *all_inputs(), *extra)
    assert code == 0, res
    return json.loads((out_dir / f"{WEEK}.json").read_text(encoding="utf-8"))


# ---- the week -----------------------------------------------------------------------------------------------------

def test_the_week_runs_saturday_to_saturday_and_is_named_for_the_monday_inside_it():
    f, t, monday = wr.week_range("2026-W50")
    assert (f.isoformat(), t.isoformat(), monday) == ("2026-12-05T00:00:00+00:00", "2026-12-12T00:00:00+00:00",
                                                      date(2026, 12, 7))
    assert f.weekday() == 5 and t.weekday() == 5 and (t - f).days == 7
    f, t, monday = wr.week_range("2027-W01")                 # across a year end: the Monday is 2027-01-04
    assert monday == date(2027, 1, 4) and f.isoformat().startswith("2027-01-02")
    assert wr.weekdays(*wr.week_range("2026-W50")[:2]) == ["2026-12-07", "2026-12-08", "2026-12-09", "2026-12-10",
                                                          "2026-12-11"]


@pytest.mark.parametrize("bad", ["2026-50", "2026-W54", "W50", "2026-W5", ""])
def test_a_week_that_is_not_an_iso_week_is_a_usage_error(tmp_path, bad):
    code, res, _ = run(tmp_path, week=bad)
    assert code == 2 and "usage" in res["error"]
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("week", ["2026-W49", "2025-W10", "2024-W50"])
def test_a_week_that_touches_the_holdout_is_refused_with_exit_2_and_writes_nothing(tmp_path, week):
    code, res, out_dir = run(tmp_path, *all_inputs(), week=week)
    assert code == 2 and "holdout" in res["error"]
    assert not out_dir.exists()


def test_the_first_week_after_the_holdout_is_allowed(tmp_path):
    # 2026-W50 starts Saturday 2026-12-05; 2026-W49 starts Saturday 2026-11-28 and holds 12-02. Both ends are tested.
    f, t, _m = wr.week_range("2026-W50")
    wr.refuse_holdout(f, t)
    with pytest.raises(wr.UsageError):
        wr.refuse_holdout(*wr.week_range("2026-W49")[:2])


# ---- A2: the buy-and-hold track ---------------------------------------------------------------------------------------

def test_fixture_ledgers_are_whole_chains():
    for name in ("paper_ledger.jsonl", "stock_ledger.jsonl", "coin_ledger.jsonl"):
        recs, err = wr.parse_ledger((FX / name).read_text(encoding="utf-8"))
        assert err is None and recs, name
        assert recs[0]["prev_hash"] == GENESIS and all(r["hash"] == _hash(r) for r in recs)


def test_A2_buy_hold_figures_come_from_the_fixture_records(tmp_path):
    bh = weekly(tmp_path)["tracks"]["buy_hold"]
    assert bh["status"] == "ok"
    assert bh["fills"] == {"count": 2, "buys": 1, "sells": 1}               # 12-03 and 12-12 are outside the week
    assert bh["rule_in_force"]["vol_target"] == 0.2                           # changed on 12-08; the 12-14 line is later
    assert [c["date"] for c in bh["rule_changes"]] == ["2026-12-08"]
    assert bh["rule_changes"][0]["rule_before"]["vol_target"] == 0.15
    assert bh["decisions_in_week"] == 4
    assert bh["missed_runs"]["missed"] == ["2026-12-10"]
    pe = bh["paper_equity"]
    assert pe["start"] is None and pe["end"] is None and pe["pnl_usd"] is None and "starting-cash" in pe["why"]
    fw = bh["forward"]                                                       # base 12-04 (2000), end 12-10 (2040 / 1900)
    assert fw["source_file"] == "forward/2026-12-11.json" and fw["why"] is None
    assert (fw["base_date"], fw["end_date"]) == ("2026-12-04", "2026-12-10")
    assert fw["rule_return"] == pytest.approx(0.02) and fw["spy_return"] == pytest.approx(-0.05)


def test_A2_the_second_run_writes_the_same_bytes_and_the_file_has_no_run_time(tmp_path):
    run(tmp_path, *all_inputs(), out_name="a")
    run(tmp_path, *all_inputs(), out_name="b")
    a = (tmp_path / "a" / f"{WEEK}.json").read_bytes()
    assert a == (tmp_path / "b" / f"{WEEK}.json").read_bytes()
    doc = json.loads(a)
    assert list(doc) == sorted(doc) and a.endswith(b"\n")
    assert {"week", "from_utc", "to_utc", "tracks", "combined", "costs", "sources", "generated_by"} <= set(doc)
    assert doc["week"] == WEEK and doc["from_utc"] == "2026-12-05T00:00:00Z" and doc["to_utc"] == "2026-12-12T00:00:00Z"
    assert set(doc["tracks"]) == {"buy_hold", "stock_daytrader", "crypto_trader", "options_trader"}     # four tracks
    assert not re.search(r"generated_at|run_at|\bnow\b", a.decode()), "no run time in the file"
    assert {s["name"] for s in doc["sources"]} >= {"paper_ledger", "decisions", "stock_ledger", "forward/2026-12-11.json"}
    assert all(len(s["sha256"]) == 64 for s in doc["sources"])


def test_a_forward_curve_with_no_point_in_the_week_gives_null_and_a_why():
    f, t, _ = wr.week_range("2026-W50")
    out = wr.forward_figures("2026-12-04.json", {"last_date": "2026-12-03", "results": [
        {"current": True, "label": "r", "curve": [["2026-12-03", 2000.0], ["2026-12-04", 2000.0]]}],
        "benchmark_curve": [["2026-12-03", 2000.0], ["2026-12-04", 2000.0]]}, f, t)
    assert out["rule_return"] is None and out["spy_return"] is None and "no point inside the week" in out["why"]


# ---- A5: a missing or unreadable record --------------------------------------------------------------------------------

def test_A5_a_missing_ledger_makes_that_track_no_record_and_leaves_the_others_whole(tmp_path):
    args = all_inputs()
    args[args.index("--stock-ledger") + 1] = tmp_path / "nope.jsonl"
    code, res, out_dir = run(tmp_path, *args)
    doc = json.loads((out_dir / f"{WEEK}.json").read_text())
    assert code == 0
    st = doc["tracks"]["stock_daytrader"]
    assert st["status"] == "no_record" and "nope.jsonl" in st["reason"]
    assert doc["tracks"]["buy_hold"]["status"] == "ok" and doc["costs"]["status"] == "ok"
    assert doc["combined"]["tracks_counted"] == []
    assert {a["track"] for a in doc["combined"]["tracks_absent"]} == {"buy_hold", "stock_daytrader", "crypto_trader", "options_trader"}
    assert doc["combined"]["start_usd"] is None and doc["combined"]["difference_usd"] is None


def test_A5_a_ledger_that_fails_its_hash_chain_is_no_record_not_a_guess(tmp_path):
    bad = tmp_path / "bad.jsonl"
    lines = (FX / "stock_ledger.jsonl").read_text().splitlines()
    rec = json.loads(lines[4])
    rec["payload"]["qty"] = 999                                               # the hash no longer matches
    lines[4] = json.dumps(rec)
    bad.write_text("\n".join(lines) + "\n")
    args = all_inputs()
    args[args.index("--stock-ledger") + 1] = bad
    _c, _r, out_dir = run(tmp_path, *args)
    st = json.loads((out_dir / f"{WEEK}.json").read_text())["tracks"]["stock_daytrader"]
    assert st["status"] == "no_record" and "fails its hash chain at seq 5" in st["reason"]


def test_A5_a_decisions_file_that_is_not_json_makes_buy_hold_no_record(tmp_path):
    bad = tmp_path / "d.jsonl"
    bad.write_text('{"date": "2026-12-07"}\nnot json\n')
    args = all_inputs()
    args[args.index("--decisions") + 1] = bad
    _c, _r, out_dir = run(tmp_path, *args)
    doc = json.loads((out_dir / f"{WEEK}.json").read_text())
    assert doc["tracks"]["buy_hold"] == {"status": "no_record", "reason": "line 2 is not JSON"}
    assert doc["tracks"]["stock_daytrader"]["status"] == "ok"


def test_A5_with_no_forward_file_the_forward_figures_are_null_with_a_why(tmp_path):
    empty = tmp_path / "fw"
    empty.mkdir()
    args = all_inputs()
    args[args.index("--forward-dir") + 1] = empty
    _c, _r, out_dir = run(tmp_path, *args)
    bh = json.loads((out_dir / f"{WEEK}.json").read_text())["tracks"]["buy_hold"]
    assert bh["status"] == "ok" and bh["forward"]["rule_return"] is None and bh["forward"]["spy_return"] is None
    assert "no forward file" in bh["forward"]["why"]


def test_A5_with_no_input_option_and_a_repo_that_has_no_such_branches_every_track_is_no_record(tmp_path):
    import subprocess
    subprocess.run(["git", "init", "-q", str(tmp_path / "r")], check=True)
    code, res, out_dir = run(tmp_path, "--repo", tmp_path / "r")
    doc = json.loads((out_dir / f"{WEEK}.json").read_text())
    assert code == 0
    assert [t["status"] for t in doc["tracks"].values()] == ["no_record"] * 4
    assert doc["costs"]["status"] == "no_record"


# ---- A3: the stock day trader ---------------------------------------------------------------------------------------------

def stock(tmp_path):
    return weekly(tmp_path)["tracks"]["stock_daytrader"]


def test_A3_the_stock_trader_figures_from_the_fixture_ledger(tmp_path):
    st = stock(tmp_path)
    assert st["status"] == "ok"
    pot = st["pot"]                                                          # 2000 - 1 (12-04 loss) = 1999 at the start
    assert pot["equity_start_usd"] == 1999.0 and pot["pot_usd"] == 2000.0
    assert pot["realized_usd"] == 2.0                                         # -10 + 10 + 2
    assert pot["equity_end_usd"] == 1998.0 and pot["pnl_usd"] == -1.0         # DDD open, valued at its stop 29 (3 x -1)
    assert pot["pnl_pct"] == pytest.approx(-1 / 1999 * 100, abs=1e-5) and pot["open_positions_end"] == ["DDD"]
    assert st["trades"]["entries"] == 4 and st["trades"]["round_trips"] == 3
    assert (st["trades"]["wins"], st["trades"]["losses"]) == (2, 1)
    assert st["average_r"]["value"] == pytest.approx((-1 + 2 + 0.5) / 3) and st["average_r"]["trades_counted"] == 3
    assert st["refusals_by_code"] == {"adapter:adapter": 1, "price_moved": 1}
    cat = st["trades_by_catalyst"]
    assert {k: v["trades"] for k, v in cat.items()} == {"earnings": 1, "none": 1, "other": 1, "untagged": 1}
    assert cat["other"]["realized_usd"] == 2.0                                # the flatten is joined to its entry
    assert st["days_flat_at_close"]["dates"] == ["2026-12-07", "2026-12-08", "2026-12-09"]
    assert st["sessions"]["run"] == 4 and st["sessions"]["due"] == 5 and st["sessions"]["missed_dates"] == ["2026-12-10"]


def test_A3_a_week_with_no_record_in_it_has_zero_counts_and_a_null_r_with_a_why(tmp_path):
    code, _r, out_dir = run(tmp_path, "--stock-ledger", FX / "stock_ledger.jsonl", week="2026-W52")
    st = json.loads((out_dir / "2026-W52.json").read_text())["tracks"]["stock_daytrader"]
    assert st["status"] == "ok"
    assert st["trades"]["entries"] == 0 and st["trades"]["round_trips"] == 0 and st["sessions"]["run"] == 0
    assert st["average_r"]["value"] is None and st["average_r"]["why"] == "no closed trade in the week"
    assert st["pot"]["pnl_usd"] == 0.0 and st["days_flat_at_close"]["count"] == 0


def test_A3_a_stop_sale_of_the_next_week_is_that_weeks_and_not_this_ones(tmp_path):
    # the 12-14 stop sale of DDD (3 x (25 - 30) = -15) is in 2026-W51: R is (25 - 30) / (30 - 29) = -5
    code, _r, out_dir = run(tmp_path, "--stock-ledger", FX / "stock_ledger.jsonl", week="2026-W51")
    st = json.loads((out_dir / "2026-W51.json").read_text())["tracks"]["stock_daytrader"]
    assert st["trades"]["entries"] == 0 and st["trades"]["round_trips"] == 1 and st["trades"]["losses"] == 1
    assert st["average_r"]["value"] == -5.0
    assert st["pot"]["equity_start_usd"] == 1998.0 and st["pot"]["equity_end_usd"] == 1986.0


def test_A3_the_weekly_totals_match_the_day_trading_report_for_the_same_days(tmp_path):
    """Build the day record of each session day with scripts/daytrade_report.py (its real main, the account read
    stubbed to an empty list) from the same fixture ledger, and compare it with the weekly file."""
    st = stock(tmp_path)
    cfg = dtconfig.load()
    days = st["sessions"]["run_dates"]
    tot = {"realized": 0.0, "entries": 0, "exits": 0, "wins": 0, "losses": 0}
    refusals = {}
    for d in days:
        out_dir = tmp_path / "days"
        end = datetime.fromisoformat(d + "T23:00:00+00:00")
        deps = report_cli.Deps(now=lambda end=end: end, client=NS(get_orders=lambda filter=None: []),
                               filter_builder=lambda **k: None, spy=lambda day: (_ for _ in ()).throw(ValueError()))
        report_cli.main(["--date", d, "--ledger", str(FX / "stock_ledger.jsonl"),
                         "--daily-ledger", str(tmp_path / "none.jsonl"), "--out-dir", str(out_dir)],
                        env={}, out=io.StringIO(), deps=deps)
        rec = json.loads((out_dir / f"{d}.json").read_text())
        assert rec["ledger"]["verified"] is True
        tot["realized"] += rec["pnl"]["realized_today"]
        tot["entries"] += rec["trades"]["entries"]
        tot["exits"] += rec["trades"]["exits"]
        tot["wins"] += rec["trades"]["wins"]
        tot["losses"] += rec["trades"]["losses"]
        for k, v in rec["refusals_by_code"].items():
            refusals[k] = refusals.get(k, 0) + v
    assert tot["realized"] == pytest.approx(st["pot"]["realized_usd"])
    assert tot["entries"] == st["trades"]["entries"] and tot["exits"] == st["trades"]["round_trips"]
    assert (tot["wins"], tot["losses"]) == (st["trades"]["wins"], st["trades"]["losses"])
    assert refusals == st["refusals_by_code"]
    assert cfg.broker == "alpaca_paper_dt"


def test_A3_the_week_start_and_end_equity_follow_the_pot_alone(tmp_path):
    from engine.daytrade import pot
    recs, _ = wr.parse_ledger((FX / "stock_ledger.jsonl").read_text())
    cfg = dtconfig.load()
    s0 = pot.compute(recs, cfg, datetime(2026, 12, 4, 23, 59, tzinfo=UTC))
    s1 = pot.compute(recs, cfg, datetime(2026, 12, 11, 23, 59, tzinfo=UTC))
    st = stock(tmp_path)["pot"]
    assert (st["equity_start_usd"], st["equity_end_usd"]) == (round(s0.equity, 6), round(s1.equity, 6))


# ---- A4: the crypto trader ----------------------------------------------------------------------------------------------------

COIN = ("--coin-ledger", FX / "coin_ledger.jsonl")


def coin(tmp_path, *extra, week=WEEK, out_name="c"):
    code, res, out_dir = run(tmp_path, *COIN, *extra, week=week, out_name=out_name)
    assert code == 0, res
    return json.loads((out_dir / f"{week}.json").read_text(encoding="utf-8"))["tracks"]["crypto_trader"]


def test_the_crypto_track_is_no_record_when_no_ledger_is_given_and_the_others_stay_whole(tmp_path):
    t = weekly(tmp_path)["tracks"]
    assert t["crypto_trader"] == {"status": "no_record", "reason": "no source given for this record"}
    assert t["stock_daytrader"]["status"] == "ok" and t["buy_hold"]["status"] == "ok"


def test_A4_the_crypto_trader_figures_with_fees_from_the_fixture_ledger(tmp_path):
    c = coin(tmp_path)
    assert c["status"] == "ok"
    pot = c["pot"]          # 2000 + 2.9663 realized on 12-04 at the start; BTC held at its stop 49000 at the end
    assert pot["pot_usd"] == 2000.0 and pot["equity_start_usd"] == 2002.9663
    assert pot["realized_usd"] == 129.275 and pot["pnl_usd"] == 106.825 and pot["equity_end_usd"] == 2109.7913
    assert pot["pnl_pct"] == pytest.approx(106.825 / 2002.9663 * 100, abs=1e-5)
    assert pot["open_positions_end"] == ["BTC/USD"] and pot["equity_basis_end"] == "conservative"
    # fees: ETH buy 7.5 and sell 7.98 (0.25% each), SOL's own fee_usd 2.5 and 2.37, BTC buy 2.5
    assert c["fees_paid_usd"] == 22.85 and c["fees"]["usd"] == 22.85 and c["fees"]["fills"] == 5
    assert c["trades"]["entries"] == 3 and c["trades"]["round_trips"] == 2
    assert (c["trades"]["wins"], c["trades"]["losses"], c["trades"]["flat"]) == (1, 1, 0)
    assert c["average_r"]["trades_counted"] == 2 and c["average_r"]["value"] == pytest.approx(0.3725, abs=1e-4)
    assert c["refusals_by_code"] == {"daily_loss_stop": 2, "quote_stale": 1}
    # 12-09 holds only a dry-run note: a dry run is not a session, so the day is neither run nor flat
    assert c["days_flat_at_close"] == {"count": 2, "of_sessions_run": 3, "dates": ["2026-12-07", "2026-12-08"]}
    s = c["sessions"]
    assert s["run"] == 3 and s["due"] == 7 and s["run_dates"] == ["2026-12-07", "2026-12-08", "2026-12-11"]
    assert s["missed_dates"] == ["2026-12-05", "2026-12-06", "2026-12-09", "2026-12-10"]    # the stock pot's 12-10 record is not its


def test_A4_the_weekly_figures_match_the_pots_own_state_and_day_reports(tmp_path):
    """The figures are the pot's and the day report's, not a second calculation: compare them with those modules run
    on the same ledger (the account read is left out: broker_orders=None)."""
    from datetime import timedelta
    from engine.cryptotrade import config as cc, pot as cpot, report as creport
    c = coin(tmp_path)
    recs, err = wr.parse_ledger((FX / "coin_ledger.jsonl").read_text(encoding="utf-8"))
    assert err is None
    cfg = cc.load()
    f, t, _ = wr.week_range(WEEK)
    s0 = cpot.compute(recs, cfg, f - timedelta(microseconds=1))
    s1 = cpot.compute(recs, cfg, t - timedelta(microseconds=1))
    assert (c["pot"]["equity_start_usd"], c["pot"]["equity_end_usd"]) == (round(float(s0.equity), 6),
                                                                         round(float(s1.equity), 6))
    reps = [creport.build_report(recs, cfg, f.date() + timedelta(days=k), {}, {}, {}, None) for k in range(7)]
    assert round(sum(r["fees"]["usd"] for r in reps), 4) == c["fees_paid_usd"]
    assert sum(r["fills"] for r in reps) == c["fees"]["fills"]
    closed = [x for r in reps for x in r["trades"] if x["outcome"] != "open" and x["exit_time"] >= f.isoformat()
              and x["exit_time"] < t.isoformat()]
    assert len({(x["client_order_id"], x["entry_time"]) for x in closed}) == c["trades"]["round_trips"]
    assert round(sum(r["pot"]["realized_today"] for r in reps), 4) == pytest.approx(c["pot"]["realized_usd"], abs=1e-3)
    for r in reps:
        for k, v in r["refusals"].items():
            assert c["refusals_by_code"][k] >= v


def test_A4_the_next_week_holds_the_trade_sent_after_midnight_and_this_week_does_not(tmp_path):
    nxt = coin(tmp_path, week="2026-W51", out_name="n")
    assert nxt["trades"]["entries"] == 1 and nxt["trades"]["round_trips"] == 0
    assert nxt["average_r"]["value"] is None and nxt["average_r"]["why"] == "no closed trade in the week"
    assert nxt["sessions"]["run_dates"] == ["2026-12-12"]
    assert nxt["pot"]["equity_start_usd"] == 2109.7913


def test_A4_a_week_with_nothing_in_it_is_ok_with_zero_counts_and_a_null_r_with_a_why(tmp_path):
    c = coin(tmp_path, week="2026-W52", out_name="e")
    assert c["status"] == "ok" and c["fees_paid_usd"] == 0.0 and c["fees"]["fills"] == 0
    assert c["trades"]["entries"] == 0 and c["sessions"]["run"] == 0 and c["refusals_by_code"] == {}
    assert c["average_r"] == {"value": None, "trades_counted": 0, "why": "no closed trade in the week"}
    assert c["pot"]["pnl_usd"] == 0.0 and c["days_flat_at_close"]["count"] == 0


def test_A4_a_ledger_that_holds_only_a_dry_run_is_ok_with_the_pot_unchanged(tmp_path):
    only = [r for r in (FX / "coin_ledger.jsonl").read_text(encoding="utf-8").splitlines()
            if '"dry_run"' in r]
    assert len(only) == 1
    one = json.loads(only[0])
    one.update(seq=1, prev_hash=GENESIS)
    one["hash"] = _hash(one)
    p = tmp_path / "dry.jsonl"
    p.write_text(json.dumps(one, sort_keys=True, separators=(",", ":")) + "\n", encoding="utf-8")
    c = coin(tmp_path)
    code, res, out_dir = run(tmp_path, "--coin-ledger", p, out_name="d")
    d = json.loads((out_dir / f"{WEEK}.json").read_text(encoding="utf-8"))["tracks"]["crypto_trader"]
    assert code == 0 and d["status"] == "ok"
    assert d["pot"]["equity_start_usd"] == d["pot"]["equity_end_usd"] == 2000.0 and d["fees_paid_usd"] == 0.0
    assert d["trades"]["entries"] == 0 and d["sessions"]["run"] == 0 and d["days_flat_at_close"]["count"] == 0   # a dry run is no session


def test_A5_a_missing_or_unreadable_crypto_record_is_no_record_with_a_reason_and_leaves_the_rest(tmp_path):
    code, res, out_dir = run(tmp_path, *all_inputs(), "--coin-ledger", tmp_path / "missing.jsonl")
    doc = json.loads((out_dir / f"{WEEK}.json").read_text(encoding="utf-8"))
    c = doc["tracks"]["crypto_trader"]
    assert code == 0 and c["status"] == "no_record" and "missing.jsonl" in c["reason"]
    assert doc["tracks"]["stock_daytrader"]["status"] == "ok" and doc["tracks"]["buy_hold"]["status"] == "ok"
    bad = tmp_path / "bad.jsonl"                                  # a chain that does not hold
    lines = (FX / "coin_ledger.jsonl").read_text(encoding="utf-8").splitlines()
    assert '"price":"50000"' in lines[1]
    lines[1] = lines[1].replace('"price":"50000"', '"price":"40000"')
    bad.write_text("\n".join(lines) + "\n", encoding="utf-8")
    code, res, out_dir = run(tmp_path, *all_inputs(), "--coin-ledger", bad, out_name="o2")
    doc = json.loads((out_dir / f"{WEEK}.json").read_text(encoding="utf-8"))
    assert doc["tracks"]["crypto_trader"]["status"] == "no_record" and "hash chain" in doc["tracks"]["crypto_trader"]["reason"]
    assert doc["tracks"]["stock_daytrader"]["status"] == "ok"


def test_A5_a_ledger_the_pot_cannot_work_is_no_record(tmp_path):
    # a sell of coins never bought: the pot fails closed, so the week gives no figures rather than a guess
    p = tmp_path / "oversold.jsonl"
    r = {"seq": 1, "ts_utc": "2026-12-08T15:00:00+00:00", "kind": "fill", "prev_hash": GENESIS,
         "payload": {"broker": "alpaca_paper_cdt", "client_order_id": "cdt-x", "symbol": "BTC/USD", "side": "sell",
                     "qty": "1", "price": "50000"}}
    r["hash"] = _hash(r)
    p.write_text(json.dumps(r, sort_keys=True, separators=(",", ":")) + "\n", encoding="utf-8")
    code, res, out_dir = run(tmp_path, "--coin-ledger", p)
    c = json.loads((out_dir / f"{WEEK}.json").read_text(encoding="utf-8"))["tracks"]["crypto_trader"]
    assert code == 0 and c["status"] == "no_record" and "pot cannot be worked" in c["reason"]
    assert set(c) == {"status", "reason"}


def test_A4_two_runs_on_the_same_crypto_ledger_write_the_same_bytes(tmp_path):
    code1, _r, d1 = run(tmp_path, *all_inputs(), *COIN, out_name="r1")
    code2, _r, d2 = run(tmp_path, *all_inputs(), *COIN, out_name="r2")
    assert code1 == code2 == 0
    assert (d1 / f"{WEEK}.json").read_bytes() == (d2 / f"{WEEK}.json").read_bytes()
    doc = json.loads((d1 / f"{WEEK}.json").read_text(encoding="utf-8"))
    assert [s["name"] for s in doc["sources"]].count("coin_ledger") == 1


def test_the_weekly_script_itself_names_nothing_of_the_crypto_pot():
    src = (ROOT / "scripts/weekly_review.py").read_text(encoding="utf-8")
    assert not re.search(r"alpaca_paper_cdt|crypto-ledger|engine\.cryptotrade|crypto_daytrade|[\"']cdt-|cryptotrade", src)
    assert "coin_track" in src


# ---- A6: the combined view ----------------------------------------------------------------------------------------------------

def test_A6_combined_holds_start_end_difference_beside_spy_and_names_what_was_left_out(tmp_path):
    c = weekly(tmp_path)["combined"]
    assert (c["start_usd"], c["end_usd"], c["difference_usd"]) == (1999.0, 1998.0, -1.0)
    assert c["tracks_counted"] == ["stock_daytrader"]
    assert {a["track"]: a["why"] for a in c["tracks_absent"]}["crypto_trader"] == "no source given for this record"
    assert "starting-cash" in {a["track"]: a["why"] for a in c["tracks_absent"]}["buy_hold"]
    assert c["spy_return"] == pytest.approx(-0.05) and c["spy_why"] is None
    assert c["note"] == "A week of paper results is not evidence of an edge (ADR-0037)."


def test_A6_combined_counts_the_crypto_pot_when_it_has_a_record(tmp_path):
    doc = weekly(tmp_path, *COIN)
    c = doc["combined"]
    assert c["tracks_counted"] == ["stock_daytrader", "crypto_trader"]
    assert c["start_usd"] == round(1999.0 + 2002.9663, 6) and c["end_usd"] == round(1998.0 + 2109.7913, 6)
    assert c["difference_usd"] == round(c["end_usd"] - c["start_usd"], 6) == 105.825
    assert [a["track"] for a in c["tracks_absent"]] == ["buy_hold", "options_trader"]
    # the pot's own record is not touched by the sum
    assert doc["tracks"]["crypto_trader"]["pot"]["equity_end_usd"] == 2109.7913


def test_A6_a_crypto_track_with_no_record_is_absent_from_the_combined_view(tmp_path):
    code, res, out_dir = run(tmp_path, *all_inputs(), "--coin-ledger", tmp_path / "missing.jsonl")
    c = json.loads((out_dir / f"{WEEK}.json").read_text(encoding="utf-8"))["combined"]
    assert c["tracks_counted"] == ["stock_daytrader"] and (c["start_usd"], c["end_usd"]) == (1999.0, 1998.0)
    assert "missing.jsonl" in {a["track"]: a["why"] for a in c["tracks_absent"]}["crypto_trader"]


def test_A6_combined_sums_every_track_that_has_an_equity_figure():
    tracks = {"buy_hold": {"status": "ok", "paper_equity": {"start": 100.0, "end": 110.0, "why": None},
                           "forward": {"spy_return": 0.01}},
              "stock_daytrader": {"status": "ok", "pot": {"equity_start_usd": 2000.0, "equity_end_usd": 1990.0}},
              "crypto_trader": {"status": "no_record", "reason": "r"},
              "options_trader": {"status": "ok", "pot": {"equity_start_usd": 2000.0, "equity_end_usd": 2010.0}}}
    c = wr.combined(tracks)
    assert (c["start_usd"], c["end_usd"], c["difference_usd"]) == (4100.0, 4110.0, 10.0)
    assert c["tracks_counted"] == ["buy_hold", "stock_daytrader", "options_trader"] and c["tracks_absent"] == [
        {"track": "crypto_trader", "why": "r"}]
    assert c["tracks_expected"] == ["buy_hold", "stock_daytrader", "crypto_trader", "options_trader"]


# paths that may name the weekly file or the script: the script, its helper folder and its page builder
ALLOWED = ("scripts/weekly_review.py", "scripts/build_weekly_dashboard.py", "scripts/weekly/")


def _files(*globs):
    out = []
    for g in globs:
        out += [p for p in ROOT.glob(g) if p.is_file() and "__pycache__" not in p.parts]
    return sorted(set(out))


def _rel(p):
    return p.relative_to(ROOT).as_posix()


def test_A6_nothing_in_engine_scripts_or_workflows_reads_the_weekly_file_or_imports_the_script():
    files = _files("engine/**/*.py", "scripts/**/*.py", "scripts/**/*.mjs", ".github/workflows/*.yml")
    assert len(files) > 80
    pat = re.compile(r"results[/\\]weekly|weekly_review|scripts\.weekly|build_weekly_dashboard|\bweekly[/\\]\d{4}-W")
    offenders = {}
    for p in files:
        r = _rel(p)
        if r in ALLOWED or r.startswith("scripts/weekly/"):
            continue
        hit = sorted({m.group(0) for m in pat.finditer(p.read_text(encoding="utf-8", errors="replace"))})
        if hit:
            offenders[r] = hit
    assert offenders == {}


def test_A6_the_ledger_and_the_evidence_bar_modules_never_name_the_weekly_file():
    for name in ("engine/ledger.py", "engine/ledger_branch.py", "engine/paper_rules.py", "engine/trials.py",
                 "engine/governor.py", "engine/safety.py", "scripts/loop_decision.py", "scripts/daily_paper_run.py"):
        text = (ROOT / name).read_text(encoding="utf-8")
        assert not re.search(r"results[/\\]weekly|weekly_review|\bweekly[/\\]\d{4}-W", text), name


# ---- A7: the costs ----------------------------------------------------------------------------------------------------------------

def test_A7_minutes_by_workflow_and_the_tests_runs_from_a_recorded_answer(tmp_path):
    c = weekly(tmp_path)["costs"]
    assert c["status"] == "ok" and c["runs"] == 6
    assert c["minutes_by_workflow"] == {"daily-sim.yml": 5.0, "paper-run.yml": 2.0, "tests.yml": 15.0}
    assert c["total_minutes"] == 22.0
    assert c["tests_runs"] == {"count": 3, "average_minutes": 5.0, "why": None}
    assert c["failed_runs"] == 2                                              # one failure, one timed_out
    assert c["unmeasured_runs"] == 0
    assert c["claude_usage"] == {"value": None, "why": "no source the script can read (plan 38 open question 3)"}


def test_A7_runs_with_a_missing_time_are_counted_not_guessed_and_pages_are_added_up():
    page1 = {"workflow_runs": [{"name": "tests", "run_started_at": "2026-12-07T10:00:00Z",
                                "updated_at": "2026-12-07T10:03:00Z", "conclusion": "success"}]}
    page2 = {"workflow_runs": [{"name": "tests", "run_started_at": None, "updated_at": "2026-12-07T10:03:00Z",
                                "conclusion": "failure"}]}
    c = wr.costs_from_runs([page1, page2], "x")
    assert c["tests_runs"]["count"] == 2 and c["tests_runs"]["average_minutes"] == 3.0
    assert c["unmeasured_runs"] == 1 and c["failed_runs"] == 1 and c["minutes_by_workflow"] == {"tests": 3.0}   # no path: the name is the key
    none = wr.costs_from_runs({"workflow_runs": []}, "x")
    assert none["tests_runs"]["average_minutes"] is None and "no `tests` run" in none["tests_runs"]["why"]
    assert wr.costs_from_runs({"message": "Not Found"}, "x")["status"] == "no_record"


def test_A7_without_the_option_and_without_a_repo_the_costs_are_null_with_a_why(tmp_path):
    code, _r, out_dir = run(tmp_path, "--paper-ledger", FX / "paper_ledger.jsonl", "--decisions",
                            FX / "decisions.jsonl")
    c = json.loads((out_dir / f"{WEEK}.json").read_text())["costs"]
    assert c["status"] == "no_record" and c["reason"] and c["claude_usage"]["value"] is None


def test_A7_in_repo_mode_the_costs_are_asked_of_gh_with_a_get_and_pages_of_100(tmp_path, monkeypatch):
    calls = []

    def fake(cmd, cwd=None):
        calls.append(cmd)
        if cmd[0] == "gh":
            n = int(re.search(r"&page=(\d+)", cmd[-1]).group(1))
            runs = [{"name": "tests", "run_started_at": "2026-12-07T10:00:00Z", "updated_at": "2026-12-07T10:05:00Z",
                     "conclusion": "success"}] * (100 if n == 1 else 3)
            return 0, json.dumps({"total_count": 103, "workflow_runs": runs}), ""
        return 1, "", "not found"
    monkeypatch.setattr(wr, "_run", fake)
    code, _r, out_dir = run(tmp_path, "--repo", tmp_path)
    c = json.loads((out_dir / f"{WEEK}.json").read_text())["costs"]
    gh = [x for x in calls if x[0] == "gh"]
    assert c["status"] == "ok" and c["runs"] == 103 and c["tests_runs"]["count"] == 103 and len(gh) == 2
    assert all(x[:4] == ["gh", "api", "--method", "GET"] for x in gh)
    assert "created=2026-12-05T00:00:00Z..2026-12-12T00:00:00Z&per_page=100&page=1" in gh[0][-1]
    assert not any(x[0] == "git" and x[3] in ("fetch", "checkout", "push") for x in calls if len(x) > 3)


def test_A7_a_gh_failure_gives_null_and_a_why(tmp_path, monkeypatch):
    monkeypatch.setattr(wr, "_run", lambda cmd, cwd=None: (1, "", "HTTP 401"))
    _c, _r, out_dir = run(tmp_path, "--repo", tmp_path)
    c = json.loads((out_dir / f"{WEEK}.json").read_text())["costs"]
    assert c["status"] == "no_record" and "gh api failed" in c["reason"]


# ---- repo mode: git show on remote branches of a throwaway repository -------------------------------------------------------------

def test_repo_mode_reads_the_branches_with_git_show_and_never_fetches_or_checks_out(tmp_path, monkeypatch):
    import subprocess
    repo = tmp_path / "repo"
    repo.mkdir()

    def git(*a):
        subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True,
                       capture_output=True)
    git("init", "-q", "-b", "scratch")
    branches = {"paper-ledger": {"ledger.jsonl": FX / "paper_ledger.jsonl"},
                "paper-config": {"log/decisions.jsonl": FX / "decisions.jsonl"},
                "daily-sim": {f"forward/{p.name}": p for p in (FX / "forward").iterdir()},
                dtconfig.load().ledger_branch: {"ledger.jsonl": FX / "stock_ledger.jsonl"}}
    for b, files in branches.items():
        git("checkout", "-q", "--orphan", b)
        git("rm", "-rfq", "--ignore-unmatch", ".")
        for rel, src in files.items():
            dst = repo / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(src, dst)
        git("add", "-A")
        git("commit", "-qm", b)
        git("update-ref", f"refs/remotes/origin/{b}", "HEAD")
    git("checkout", "-q", "scratch") if False else None
    seen = []
    real = wr._run
    monkeypatch.setattr(wr, "_run", lambda cmd, cwd=None: (seen.append(cmd), real(cmd, cwd))[1]
                        if cmd[0] != "gh" else (1, "", "no gh in tests"))
    code, _r, out_dir = run(tmp_path, "--repo", repo)
    doc = json.loads((out_dir / f"{WEEK}.json").read_text())
    assert code == 0
    assert [doc["tracks"][k]["status"] for k in ("buy_hold", "stock_daytrader")] == ["ok", "ok"]
    assert doc["tracks"]["stock_daytrader"]["pot"]["equity_end_usd"] == 1998.0
    assert doc["tracks"]["buy_hold"]["fills"]["count"] == 2
    srcs = {s["name"]: s for s in doc["sources"]}
    assert srcs["paper_ledger"]["branch"] == "paper-ledger" and len(srcs["paper_ledger"]["last_commit"]) == 40
    verbs = {c[3] for c in seen if c[0] == "git"}
    assert verbs <= {"show", "log", "ls-tree"}, verbs                    # no fetch (not asked), checkout or push


# ---- A8: nothing written outside the out dir, no ledger writer imported, imported by nothing ---------------------------------------------

def snapshot(root):
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(Path(root).rglob("*")) if p.is_file()}


def test_A8_the_script_writes_only_inside_its_out_dir(tmp_path):
    tree = tmp_path / "tree"
    shutil.copytree(FX, tree / "fixtures")
    (tree / "results").mkdir()
    (tree / "results" / "keep.txt").write_text("keep")
    before = snapshot(tree)
    repo_before = snapshot(ROOT / "results") if (ROOT / "results").exists() else {}
    args = ["--paper-ledger", tree / "fixtures/paper_ledger.jsonl", "--decisions", tree / "fixtures/decisions.jsonl",
            "--forward-dir", tree / "fixtures/forward", "--stock-ledger", tree / "fixtures/stock_ledger.jsonl",
            "--coin-ledger", tree / "fixtures/coin_ledger.jsonl", "--actions-json", tree / "fixtures/actions.json"]
    out = io.StringIO()
    assert wr.main(["--week", WEEK, "--out-dir", str(tree / "results" / "weekly"), *map(str, args)], out=out) == 0
    after = snapshot(tree)
    new = sorted(set(after) - set(before))
    assert new == [f"results/weekly/{WEEK}.json"]
    assert {k: v for k, v in after.items() if k in before} == before          # nothing existing was touched
    assert not list(tree.rglob("*.tmp")) and not list(tree.rglob("*.head"))
    assert (snapshot(ROOT / "results") if (ROOT / "results").exists() else {}) == repo_before


def _imports(path):
    names = set()
    for n in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(n, ast.Import):
            names |= {a.name for a in n.names}
        elif isinstance(n, ast.ImportFrom):
            base = n.module or ""
            names |= {base} | {f"{base}.{a.name}" for a in n.names}
    return names


LEDGER_WRITERS = ("engine.ledger", "engine.ledger_branch", "engine.safety", "engine.alpaca_adapter", "engine.broker",
                  "engine.reconcile", "engine.loop_log", "engine.trials", "daytrade_order", "daytrade_flatten",
                  "daytrade_ledger", "daily_paper_run", "scripts.daily_paper_run", "scripts.daytrade_order",
                  "scripts.daytrade_ledger", "scripts.daytrade_flatten", "ledger_branch")


def test_A8_the_script_and_its_helpers_import_no_ledger_writing_module():
    files = [ROOT / "scripts/weekly_review.py", *sorted((ROOT / "scripts/weekly").glob("*.py"))]
    builder = ROOT / "scripts/build_weekly_dashboard.py"
    if builder.exists():
        files.append(builder)
    assert len(files) >= 3
    bad = {}
    for p in files:
        hit = sorted(m for m in _imports(p) for w in LEDGER_WRITERS if m == w or m.startswith(w + "."))
        if hit:
            bad[_rel(p)] = hit
    assert bad == {}
    # the crypto pot's modules it uses are the read-only ones (config, the pot's state, the day report)
    crypto_used = {m for p in files for m in _imports(p) if m.startswith("engine.cryptotrade")}
    assert crypto_used and all(m.split(".")[2] in ("config", "pot", "report", "departures") for m in crypto_used if m.count(".") >= 2)
    # the day-trading modules it does use are the read-only ones
    used = {m for p in files for m in _imports(p) if m.startswith("engine.daytrade")}
    assert used <= {"engine.daytrade", "engine.daytrade.config", "engine.daytrade.pot", "engine.daytrade.report",
                    "engine.daytrade.departures", "engine.daytrade.departures.check_line",   # 35.22: a pure record check
                    "engine.daytrade.config.load", "engine.daytrade.pot.compute", "engine.daytrade.report.build"} | \
        {m for m in used if m.startswith(("engine.daytrade.config.", "engine.daytrade.pot.", "engine.daytrade.report."))}


def test_A8_the_script_starts_only_read_only_git_and_gh_commands():
    tree = ast.parse((ROOT / "scripts/weekly_review.py").read_text(encoding="utf-8"))
    cmds = [[e.value for e in n.args[0].elts if isinstance(e, ast.Constant)]
            for n in ast.walk(tree) if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "_run"
            and n.args and isinstance(n.args[0], ast.List)]
    assert cmds
    git_verbs = {c[i] for c in cmds if c[0] == "git" for i in (1, 2) if c[i] in ("fetch", "show", "log", "ls-tree")}
    assert git_verbs == {"fetch", "show", "log", "ls-tree"}
    assert all(c[:4] == ["gh", "api", "--method", "GET"] for c in cmds if c[0] == "gh")
    # fetch only when --fetch is given
    src = (ROOT / "scripts/weekly_review.py").read_text(encoding="utf-8")
    assert "if self.repo and self.a.fetch" in src
    # the only file writes: the weekly file (write_text, os.replace) and its out dir (mkdir)
    calls = {n.func.attr for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)}
    assert not calls & {"write_bytes", "unlink", "rmtree", "rename", "touch", "symlink_to"}


def test_A8_no_engine_trading_or_loop_file_imports_the_script_or_its_helpers():
    pat = re.compile(r"^\s*(?:from|import)\s+(?:scripts\.)?(?:weekly_review|weekly|build_weekly_dashboard)\b", re.M)
    files = _files("engine/**/*.py", "scripts/*.py", ".claude/**/*.py")
    offenders = [_rel(p) for p in files if _rel(p) not in ALLOWED and pat.search(p.read_text(encoding="utf-8"))]
    assert offenders == []
    for p in files:
        if _rel(p) in ALLOWED:
            continue
        assert not ({m for m in _imports(p) if m.split(".")[-1] in ("weekly_review", "build_weekly_dashboard")
                     or m.startswith("scripts.weekly")}), _rel(p)


def test_A7_runs_of_one_workflow_file_with_different_display_names_land_in_one_key():
    def r(name, path):
        return {"name": name, "path": path, "run_started_at": "2026-12-07T10:00:00Z",
                "updated_at": "2026-12-07T10:02:00Z", "conclusion": "success"}
    c = wr.costs_from_runs({"workflow_runs": [r("pr-flow closed PR 1", ".github/workflows/pr-flow.yml"),
                                              r("pr-flow closed PR 2", ".github/workflows/pr-flow.yml"),
                                              r("whatever", ".github/workflows/tests.yml")]}, "x")
    assert c["minutes_by_workflow"] == {"pr-flow.yml": 4.0, "tests.yml": 2.0}
    assert c["tests_runs"]["count"] == 1


# ---- plan 40, chunk 40.9 (A13, A14, A15): the agent, decisions, trades and what-changed blocks -------------------------------

from engine import analytics_shapes as shapes  # noqa: E402
from scripts.weekly import analytics_blocks, stock_track  # noqa: E402

FXS = shapes.FIXTURES


def _w(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _jl(rows):
    return "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows)


def _trade(i, **kw):
    return {**FXS["trade"], "client_order_id": f"id-{i}", **kw}


def _cand(**kw):
    return {"kind": "candidate", "record": {**FXS["candidate"], **kw}}


def records(tmp_path, passed=True, many=0):
    """A results folder, a stamps folder and a trace folder made from engine.analytics_shapes.FIXTURES."""
    res, stamps, traces = tmp_path / "res", tmp_path / "stamps", tmp_path / "traces"
    po = [FXS["passed_over"], {**FXS["passed_over"], "symbol": "CCC", "exit_kind": "target", "result_r": 2.0,
                               "result_pct": 1.0}]
    t1 = [_trade(1), _trade(2, exit_kind="stop", mfe_r=0.2, mae_r=-1.0, quote_age_seconds=None, seconds_in_trade=600.0)]
    t1 += [_trade(100 + i) for i in range(many)]
    env1 = {"schema": 1, "date": "2026-12-08", "paper_only": True, "trades": t1,
            "day": {**FXS["day"], "date": "2026-12-08"}, "missing": []}
    if passed:
        env1["passed_over"] = po
    env2 = {"schema": 1, "date": "2026-12-09", "paper_only": True,
            "trades": [_trade(3, exit_kind="open", seconds_in_trade=None, mfe_r=None, mae_r=None)],
            "day": {**FXS["day"], "date": "2026-12-09", "benchmark_return_pct": None}, "missing": []}
    _w(res / "analytics" / "2026-12-08.json", json.dumps(env1))
    _w(res / "analytics" / "2026-12-09.json", json.dumps(env2))
    _w(res / "calls" / "2026-12-08.jsonl", _jl([FXS["call"], {**FXS["call"], "exit": 1, "outcome": "refused", "ms": 500}]))
    _w(res / "candidates" / "2026-12-08.jsonl", _jl([
        _cand(), _cand(symbol="BBB", outcome="taken", reason=None),
        _cand(symbol="CCC", outcome="refused", reason=None, refusal_code="cap_exceeded"),
        {"kind": "helper", "record": FXS["helper"]},
        {"kind": "helper", "record": {**FXS["helper"], "verdict": "go", "reread_agreed": False, "seconds": 10.0}}]))
    _w(stamps / "2026-12-08.json", json.dumps(FXS["stamp"]))
    _w(stamps / "2026-12-09.json", json.dumps({"stamp": {**FXS["stamp"], "skill_sha256": "c" * 64, "model": "model-z",
                                                         "commit": "f" * 40}}))
    _w(traces / "2026-12-08.json", json.dumps(FXS["trace"]))
    _w(traces / "2026-12-09.json", json.dumps({"status": "no_record", "reason": "no transcript found",
                                               **{k: v for k, v in FXS["trace"].items() if k not in ("status", "reason")}}))
    return ["--stock-results-dir", res, "--stock-stamps-dir", stamps, "--stock-trace-dir", traces]


def stock_ana(tmp_path, *extra):
    return weekly(tmp_path, *extra)["tracks"]["stock_daytrader"]["analytics"]


def test_A13_the_agent_block_holds_the_call_log_and_the_trace_totals(tmp_path):
    a = stock_ana(tmp_path, *records(tmp_path))["agent"]
    c = a["calls"]
    assert (c["count"], c["failed"], c["total_ms"], c["days"]) == (2, 1, 2500, 1)
    assert c["by_command"]["order"] == {"count": 2, "failed": 1, "total_ms": 2500, "longest_ms": 2000}
    assert c["outcomes"] == {"refused": 1, "sent": 1}
    t = a["trace"]
    assert (t["sessions"], t["traced"], t["no_record"]) == (2, 1, 1) and t["no_record_reasons"] == ["no transcript found"]
    assert t["tool_calls"] == {"Bash": 12, "Read": 4} and t["tool_calls_total"] == 16
    assert t["tokens"]["model-x"] == FXS["trace"]["tokens"]["model-x"] and t["tokens_total"]["out"] == 500
    assert t["helpers"] == {"count": 1, "by_model": {"model-y": {"count": 1, "in": 200, "out": 100}}}
    assert (t["failed_calls"], t["compactions"], t["wall_seconds"]) == (1, 0, 3600.0)
    assert t["model_wait"]["longest_seconds"] == 20.0 and t["longest_idle_seconds"] == 120.0
    assert t["tool_times"]["Bash"] == {"count": 12, "total_seconds": 30.0, "longest_seconds": 9.0}


def test_the_flatten_tasks_own_call_log_is_added_to_the_days_calls(tmp_path):
    # the flatten task writes calls/flatten/<DATE>.jsonl so its pull request never conflicts with the session's
    extra = records(tmp_path)
    res = tmp_path / "res"
    _w(res / "calls" / "flatten" / "2026-12-08.jsonl", _jl([{**FXS["call"], "ms": 300}]))
    _w(res / "calls" / "flatten" / "2026-12-09.jsonl", _jl([{**FXS["call"], "exit": 1, "outcome": "error", "ms": 100}]))
    c = stock_ana(tmp_path, *extra)["agent"]["calls"]
    assert (c["count"], c["failed"], c["total_ms"], c["days"]) == (4, 2, 2900, 2)


def test_A13_the_decisions_block_counts_candidates_by_outcome_and_reason_and_the_helper_answers(tmp_path):
    d = stock_ana(tmp_path, *records(tmp_path))["decisions"]
    assert d["candidates"] == {"seen": 3, "symbols": 3, "taken": 1, "skipped": 1, "refused": 1,
                               "skipped_by_reason": {"spread": 1}, "refused_by_code": {"cap_exceeded": 1}, "days": 1}
    assert d["helpers"]["answers"] == 2 and d["helpers"]["by_verdict"] == {"go": 1, "no_go": 1}
    assert (d["helpers"]["reread_agreed"], d["helpers"]["reread_disagreed"], d["helpers"]["reread_unknown"]) == (1, 1, 0)
    assert d["helpers"]["seconds_total"] == 51.5 and d["helpers"]["seconds_longest"] == 41.5


def test_A13_the_trades_block_holds_exits_the_figures_with_their_counts_and_the_days_pair(tmp_path):
    t = stock_ana(tmp_path, *records(tmp_path))["trades"]
    assert (t["count"], t["closed"]) == (3, 2) and t["exit_kinds"] == {"stop": 1, "target": 1, "flatten": 0,
                                                                        "other": 0, "open": 1}
    f = t["figures"]
    assert f["mfe_r"]["mean"] == 0.9 and f["mfe_r"]["max"] == 1.6 and f["mfe_r"]["count"] == 2
    assert f["mae_r"]["mean"] == -0.7 and f["quote_age_seconds"]["count"] == 2 and f["quote_age_seconds"]["mean"] == 1.2
    assert f["seconds_in_trade"]["mean"] == 1200.0 and f["order_to_fill_seconds"]["count"] == 3
    assert [d["date"] for d in t["days"]] == ["2026-12-08", "2026-12-09"]
    assert t["days"][0]["benchmark_return_pct"] == 0.3 and t["days"][0]["pot_return_pct"] == 0.1
    assert t["days"][1]["benchmark_return_pct"] is None


def test_A13_the_what_changed_block_compares_stamped_days_and_copies_no_hash(tmp_path):
    ana = stock_ana(tmp_path, *records(tmp_path))
    w = ana["what_changed"]
    assert w["days_stamped"] == 2 and w["compared"] == 1
    assert [(c["what"], c.get("before"), c.get("after")) for c in w["changes"]] == [
        ("skill", None, None), ("model", "model-x", "model-z"), ("commit", None, None)]
    assert (w["skill_changes"], w["config_changes"], w["model_changes"], w["commit_changes"]) == (1, 0, 1, 1)
    text = json.dumps(w)
    assert "c" * 12 not in text and "a" * 12 not in text and "f" * 12 not in text


def test_A13_a_track_with_no_such_records_gets_each_block_as_null_with_a_why(tmp_path):
    ana = stock_ana(tmp_path)           # no folder named, and the run is not reading a repo
    for b in ("agent", "decisions", "trades", "what_changed"):
        assert ana[b] is None and ana["why"][b]
    assert "--stock-stamps-dir" in ana["why"]["what_changed"] and "--stock-trace-dir" in ana["why"]["agent"]
    assert ana["sources"]["analytics"] == {"dates": [], "sha256": None, "unreadable": 0}


def test_A13_buy_hold_has_no_such_records_yet_and_says_so(tmp_path):
    w = weekly(tmp_path, "--coin-ledger", FX / "coin_ledger.jsonl")
    a = w["tracks"]["buy_hold"]["analytics"]
    assert [a[b] for b in ("agent", "decisions", "trades", "what_changed")] == [None] * 4
    assert all("40.8" in why for why in a["why"].values())


def test_A13_a_track_with_no_record_has_no_analytics_to_show(tmp_path):
    w = weekly(tmp_path)                # the crypto ledger is not given: that track is no_record
    assert w["tracks"]["crypto_trader"]["status"] == "no_record" and "analytics" not in w["tracks"]["crypto_trader"]


def test_A13_a_missing_key_or_one_bad_file_is_absent_not_fatal(tmp_path):
    opts = records(tmp_path, passed=False)
    res = Path(opts[1])
    _w(res / "calls" / "2026-12-10.jsonl", "not json\n" + json.dumps({**FXS["call"], "stray": 1}) + "\n")
    _w(res / "analytics" / "2026-12-10.json", "{broken")
    ana = stock_ana(tmp_path, *opts)
    d = ana["decisions"]
    assert d["passed_over"] is None and "plan 40 chunk 40.6" in d["passed_over_why"]
    assert ana["agent"]["calls"]["count"] == 2           # the bad lines are skipped
    assert ana["sources"]["calls"]["unreadable"] == 2 and ana["sources"]["analytics"]["unreadable"] == 1
    assert ana["sources"]["calls"]["dates"] == ["2026-12-08", "2026-12-10"]


def test_A13_a_record_outside_the_shape_is_skipped_and_counted(tmp_path):
    opts = records(tmp_path)
    res = Path(opts[1])
    env = json.loads((res / "analytics" / "2026-12-09.json").read_text())
    env["trades"] += [{"symbol": "ZZZ", "extra": 1}]
    _w(res / "analytics" / "2026-12-09.json", json.dumps(env))
    ana = stock_ana(tmp_path, *opts)
    assert ana["trades"]["count"] == 3 and ana["sources"]["analytics"]["unreadable"] == 1


def test_A13_hypothetical_passed_over_results_are_shown_apart_and_never_added_to_anything(tmp_path):
    with_po = weekly(tmp_path, *records(tmp_path / "a"))
    without = weekly(tmp_path / "b", *records(tmp_path / "b", passed=False))
    po = with_po["tracks"]["stock_daytrader"]["analytics"]["decisions"]["passed_over"]
    assert po["hypothetical"] is True and "hypothetical" in po["label"] and po["count"] == 2
    assert po["mean_result_r"]["mean"] == 0.5 and po["mean_result_r"]["count"] == 2
    assert po["by_exit_kind"] == {"stop": 1, "target": 1} and po["symbols"] == ["BBB", "CCC"]
    # the trades block, the agent block, the pot and the combined view are the same with and without them
    for key in ("trades", "agent", "what_changed"):
        assert (with_po["tracks"]["stock_daytrader"]["analytics"][key]
                == without["tracks"]["stock_daytrader"]["analytics"][key])
    a, b = with_po["tracks"]["stock_daytrader"], without["tracks"]["stock_daytrader"]
    for key in ("pot", "trades", "average_r", "trades_by_catalyst", "sessions"):
        assert a[key] == b[key]
    assert with_po["combined"] == without["combined"]
    assert with_po["tracks"]["buy_hold"] == without["tracks"]["buy_hold"]

    def where(node, path=()):
        if isinstance(node, dict):
            for k, v in node.items():
                if k == "hypothetical":
                    yield path
                yield from where(v, path + (k,))
        elif isinstance(node, list):
            for x in node:
                yield from where(x, path)
    assert set(where(with_po)) == {("tracks", "stock_daytrader", "analytics", "decisions", "passed_over"),
                                   ("tracks", "stock_daytrader", "analytics", "sold_early")}      # 35.25: its own marked block


def test_A14_every_average_carries_its_count_and_too_few_below_the_stated_count(tmp_path):
    w = weekly(tmp_path, *records(tmp_path))
    assert w["small_sample"]["min_trades"] == 30 and w["small_sample"]["line"] == "too few trades to say"
    t = w["tracks"]["stock_daytrader"]["analytics"]["trades"]
    assert t["too_few"] is True
    for f in t["figures"].values():
        assert f["too_few"] is (f["count"] < 30) and isinstance(f["count"], int)
    assert w["tracks"]["stock_daytrader"]["average_r"]["trades_counted"] >= 0
    assert w["tracks"]["stock_daytrader"]["analytics"]["decisions"]["passed_over"]["mean_result_r"]["too_few"] is True


def test_A14_at_the_stated_count_the_too_few_flag_goes_down(tmp_path):
    t = stock_ana(tmp_path, *records(tmp_path, many=30))["trades"]
    assert t["count"] == 33 and t["closed"] == 32 and t["too_few"] is False
    assert t["figures"]["mfe_r"]["count"] == 32 and t["figures"]["mfe_r"]["too_few"] is False
    assert t["figures"]["quote_age_seconds"]["count"] == 32 and t["figures"]["quote_age_seconds"]["too_few"] is False
    assert t["figures"]["spread_at_entry"]["count"] == 33


def test_A13_two_runs_on_the_same_records_write_the_same_bytes_and_no_run_time(tmp_path):
    opts = records(tmp_path)
    c1, _, d1 = run(tmp_path, *all_inputs(), *opts, out_name="o1")
    c2, _, d2 = run(tmp_path, *all_inputs(), *opts, out_name="o2")
    assert c1 == c2 == 0
    b1, b2 = (d1 / f"{WEEK}.json").read_bytes(), (d2 / f"{WEEK}.json").read_bytes()
    assert b1 == b2
    text = b1.decode()
    assert str(tmp_path) not in text            # no folder of the run is written into the file
    assert not re.search(r"generated_at|run_at|now_utc", text)


def test_A13_the_default_folder_is_the_tracks_own_results_folder_of_the_repo_read():
    assert stock_track.results_dir(None, None) is None
    assert stock_track.results_dir(None, "/some/repo") == Path("/some/repo/results/daytrade")
    assert stock_track.results_dir("/x", "/some/repo") == Path("/x")


def test_A16_stamps_and_traces_default_to_stamps_and_traces_inside_the_results_folder(tmp_path):
    import shutil
    opts = records(tmp_path)                                    # results, stamps and traces folders, each named
    named = stock_ana(tmp_path, *opts)
    res = tmp_path / "res"
    shutil.copytree(tmp_path / "stamps", res / "stamps")
    shutil.copytree(tmp_path / "traces", res / "traces")
    shutil.rmtree(tmp_path / "stamps")
    shutil.rmtree(tmp_path / "traces")
    default = stock_ana(tmp_path, "--stock-results-dir", res)   # no stamps or traces option: the defaults are read
    assert default["what_changed"] is not None and default["agent"] is not None
    assert default["what_changed"] == named["what_changed"] and default["agent"] == named["agent"]
    assert default["sources"]["stamps"]["dates"] == ["2026-12-08", "2026-12-09"]
    assert default["sources"]["trace"]["dates"] == ["2026-12-08", "2026-12-09"]


def test_A13_the_blocks_module_reads_and_writes_no_file_and_takes_the_records_it_is_handed():
    src = (ROOT / "scripts" / "weekly" / "analytics_blocks.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    called = {n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", "")
              for n in ast.walk(tree) if isinstance(n, ast.Call)}
    assert not called & {"open", "read_text", "write_text", "mkdir", "unlink", "iterdir", "glob", "run"}
    imported = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    imported |= {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    assert imported <= {"statistics", "engine"}


def test_A15_the_stock_reader_is_the_only_file_that_names_the_tracks_analytics_folders():
    folders = re.compile(r"""sub\(["'](?:analytics|calls|candidates)["']\)""")
    users = {p.relative_to(ROOT).as_posix() for p in (ROOT / "scripts").rglob("*.py")
             if folders.search(p.read_text(encoding="utf-8"))}
    assert users == {"scripts/weekly/stock_track.py", "scripts/weekly/coin_track.py",
                     "scripts/weekly/options_track.py"}      # one reader for each track
    text = (ROOT / "scripts" / "weekly_review.py").read_text(encoding="utf-8")
    assert "results/daytrade" not in text and not re.search(r"""["'](?:calls|candidates)["']""", text)


def test_A15_the_stock_reader_opens_nothing_for_writing(tmp_path):
    src = (ROOT / "scripts" / "weekly" / "stock_track.py").read_text(encoding="utf-8")
    called = {n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", "")
              for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Call)}
    assert not called & {"open", "write_text", "write_bytes", "mkdir", "unlink", "rename", "append"}
    # and reading leaves the folder as it was
    opts = records(tmp_path)
    before = sorted((p.as_posix(), p.stat().st_mtime_ns) for p in tmp_path.rglob("*") if p.is_file())
    run(tmp_path, *all_inputs(), *opts)
    after = sorted((p.as_posix(), p.stat().st_mtime_ns) for p in tmp_path.rglob("*")
                   if p.is_file() and "out" not in p.relative_to(tmp_path).parts[:1])
    assert after == before


# ---- plan 40, chunk 40.7 (A11, A13): the crypto trader's analytics, read from its own folders ----------------------------------

from scripts.weekly import coin_track  # noqa: E402


def coin_records(tmp_path, **kw):
    """The same fixture folders, named for the crypto track's options."""
    return [o.replace("--stock-", "--coin-") if isinstance(o, str) else o for o in records(tmp_path, **kw)]


def coin_ana(tmp_path, *extra):
    w = weekly(tmp_path, "--coin-ledger", FX / "coin_ledger.jsonl", *extra)
    assert w["tracks"]["crypto_trader"]["status"] == "ok"
    return w["tracks"]["crypto_trader"]["analytics"]


def test_the_crypto_flatten_tasks_own_call_log_is_added_to_the_days_calls(tmp_path):
    extra = coin_records(tmp_path)
    _w(tmp_path / "res" / "calls" / "flatten" / "2026-12-08.jsonl", _jl([{**FXS["call"], "ms": 300}]))
    c = coin_ana(tmp_path, *extra)["agent"]["calls"]
    assert (c["count"], c["days"]) == (3, 1)


def test_A11_the_crypto_trader_blocks_are_filled_from_its_own_records(tmp_path):
    a = coin_ana(tmp_path, *coin_records(tmp_path))
    assert a["agent"]["calls"]["count"] == 2 and a["agent"]["trace"]["traced"] == 1
    assert a["decisions"]["candidates"]["seen"] == 3 and a["decisions"]["helpers"]["answers"] == 2
    assert a["trades"]["count"] == 3 and a["trades"]["closed"] == 2
    assert a["what_changed"]["days_stamped"] == 2 and a["what_changed"]["model_changes"] == 1
    assert a["why"] == {} and a["sources"]["analytics"]["dates"] == ["2026-12-08", "2026-12-09"]
    assert a["min_trades"] == 30 and a["trades"]["too_few"] is True


def test_A11_the_crypto_trader_without_records_is_null_with_a_why_and_its_money_figures_stay(tmp_path):
    w = weekly(tmp_path, "--coin-ledger", FX / "coin_ledger.jsonl")
    t = w["tracks"]["crypto_trader"]
    for b in ("agent", "decisions", "trades", "what_changed"):
        assert t["analytics"][b] is None and t["analytics"]["why"][b]
    assert "--coin-stamps-dir" in t["analytics"]["why"]["what_changed"] and "--coin-trace-dir" in t["analytics"]["why"]["agent"]
    assert t["analytics"]["sources"]["analytics"] == {"dates": [], "sha256": None, "unreadable": 0}
    assert t["pot"]["pot_usd"] and "sessions" in t


def test_A11_a_folder_with_no_file_for_the_week_says_so(tmp_path):
    for sub in ("calls", "analytics", "traces"):
        (tmp_path / "res" / sub).mkdir(parents=True)
    a = coin_ana(tmp_path, "--coin-results-dir", tmp_path / "res")
    assert a["agent"] is None and "no call log file for a day of the week" in a["why"]["agent"]
    assert a["trades"] is None and "no trade analytics file" in a["why"]["trades"]


def test_A11_the_default_folder_is_the_crypto_tracks_own_results_folder_of_the_repo_read():
    assert coin_track.results_dir(None, None) is None
    assert coin_track.results_dir(None, "/some/repo") == Path("/some/repo/results/cryptotrade")
    assert coin_track.results_dir("/x", "/some/repo") == Path("/x")
    assert coin_track.RESULTS_DIR == "results/cryptotrade" and (coin_track.STAMPS_SUB, coin_track.TRACES_SUB) == ("stamps", "traces")


def test_A11_stamps_and_traces_default_to_stamps_and_traces_inside_the_results_folder(tmp_path):
    opts = coin_records(tmp_path)
    named = coin_ana(tmp_path, *opts)
    res = tmp_path / "res"
    shutil.copytree(tmp_path / "stamps", res / "stamps")
    shutil.copytree(tmp_path / "traces", res / "traces")
    shutil.rmtree(tmp_path / "stamps")
    shutil.rmtree(tmp_path / "traces")
    default = coin_ana(tmp_path, "--coin-results-dir", res)
    assert default["what_changed"] == named["what_changed"] and default["agent"] == named["agent"]


def test_A11_the_two_tracks_read_only_their_own_folders(tmp_path):
    for n in ("s", "c", "s2"):
        (tmp_path / n).mkdir()
    s_opts = records(tmp_path / "s")
    both = weekly(tmp_path, "--coin-ledger", FX / "coin_ledger.jsonl", *s_opts, *coin_records(tmp_path / "c", passed=False))
    s, c = both["tracks"]["stock_daytrader"]["analytics"], both["tracks"]["crypto_trader"]["analytics"]
    assert s["decisions"]["passed_over"] is not None and c["decisions"]["passed_over"] is None
    alone = weekly(tmp_path / "s2", "--coin-ledger", FX / "coin_ledger.jsonl", *s_opts)
    assert alone["tracks"]["stock_daytrader"]["analytics"] == s           # a crypto folder changes nothing of the stock blocks


def test_A11_hypothetical_passed_over_results_of_the_crypto_trader_are_apart_and_add_to_nothing(tmp_path):
    for n in ("a", "b"):
        (tmp_path / n).mkdir()
    ledger = ("--coin-ledger", FX / "coin_ledger.jsonl")
    with_po = weekly(tmp_path / "a", *ledger, *coin_records(tmp_path / "a"))
    without = weekly(tmp_path / "b", *ledger, *coin_records(tmp_path / "b", passed=False))
    a, b = with_po["tracks"]["crypto_trader"], without["tracks"]["crypto_trader"]
    assert a["analytics"]["decisions"]["passed_over"]["hypothetical"] is True
    for key in ("trades", "agent", "what_changed"):
        assert a["analytics"][key] == b["analytics"][key]
    for key in ("pot", "trades", "average_r", "sessions", "fees"):
        assert a[key] == b[key]
    assert with_po["combined"] == without["combined"]


def test_A11_a_record_outside_the_shape_is_skipped_and_counted(tmp_path):
    opts = coin_records(tmp_path)
    res = Path(opts[1])
    env = json.loads((res / "analytics" / "2026-12-09.json").read_text())
    env["trades"] += [{"symbol": "ZZZ", "extra": 1}]
    _w(res / "analytics" / "2026-12-09.json", json.dumps(env))
    a = coin_ana(tmp_path, *opts)
    assert a["trades"]["count"] == 3 and a["sources"]["analytics"]["unreadable"] == 1


def test_A11_the_crypto_reader_opens_nothing_for_writing_and_reading_leaves_the_folder_as_it_was(tmp_path):
    src = (ROOT / "scripts" / "weekly" / "coin_track.py").read_text(encoding="utf-8")
    called = {n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", "")
              for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Call)}
    assert not called & {"open", "write_text", "write_bytes", "mkdir", "unlink", "rename", "append"}
    opts = coin_records(tmp_path)
    before = sorted((p.as_posix(), p.stat().st_mtime_ns) for p in tmp_path.rglob("*") if p.is_file())
    run(tmp_path, *all_inputs(), "--coin-ledger", FX / "coin_ledger.jsonl", *opts)
    after = sorted((p.as_posix(), p.stat().st_mtime_ns) for p in tmp_path.rglob("*")
                   if p.is_file() and "out" not in p.relative_to(tmp_path).parts[:1])
    assert after == before


def test_A11_the_weekly_script_names_nothing_of_the_pot_and_two_runs_give_the_same_bytes(tmp_path):
    text = (ROOT / "scripts" / "weekly_review.py").read_text(encoding="utf-8")
    assert "results/cryptotrade" not in text and "engine.cryptotrade" not in text
    opts = coin_records(tmp_path)
    extra = ("--coin-ledger", FX / "coin_ledger.jsonl", *opts)
    c1, _, d1 = run(tmp_path, *all_inputs(), *extra, out_name="o1")
    c2, _, d2 = run(tmp_path, *all_inputs(), *extra, out_name="o2")
    assert c1 == c2 == 0
    assert (d1 / f"{WEEK}.json").read_bytes() == (d2 / f"{WEEK}.json").read_bytes()
    assert str(tmp_path) not in (d1 / f"{WEEK}.json").read_text()


# ---- plan 35, chunk 35.22 (A?dt-departure-log): the week's departures, their count and their text -------------------------------

DEP1 = {"time": "2026-12-08T14:50:00Z", "step": "6 Exit plan", "did": "stop at the range low", "why": "midpoint too tight"}
DEP2 = {"time": "2026-12-09T15:05:00Z", "step": "5 Entry", "did": "entered at 09:50", "why": "level setup"}


def _with_departures(opts, **by_day):
    res = Path(opts[opts.index("--stock-results-dir") + 1])
    for day, lines in by_day.items():
        p = res / "analytics" / f"2026-12-{day}.json"
        env = json.loads(p.read_text(encoding="utf-8"))
        env["departures"] = lines
        p.write_text(json.dumps(env), encoding="utf-8")


def test_35_22_the_week_shows_the_departures_count_and_text_in_day_order(tmp_path):
    opts = records(tmp_path)
    _with_departures(opts, **{"09": [DEP2], "08": [DEP1, {**DEP1, "why": "second\nline"}]})
    d = stock_ana(tmp_path, *opts)["departures"]
    assert d["count"] == 3 and d["unreadable"] == 0 and d["days"] == 2
    assert d["items"][0] == {"date": "2026-12-08", **DEP1} and d["items"][2] == {"date": "2026-12-09", **DEP2}
    assert d["items"][1]["why"] == "second\nline"
    assert d["why"] is None


def test_35_22_analytics_with_no_departure_is_a_count_of_zero_and_old_files_without_the_key_are_not_recorded(tmp_path):
    opts = records(tmp_path)
    d = stock_ana(tmp_path, *opts)["departures"]                  # the fixture files carry no `departures` key
    assert d["count"] is None and d["items"] == [] and "no departures key" in d["why"]
    _with_departures(opts, **{"08": [], "09": []})
    d = stock_ana(tmp_path, *opts)["departures"]
    assert d["count"] == 0 and d["items"] == [] and d["why"] is None


def test_35_22_a_line_that_is_not_a_departure_record_is_counted_unreadable_and_not_shown(tmp_path):
    opts = records(tmp_path)
    _with_departures(opts, **{"08": [DEP1, {**DEP1, "why": ""}, "text", {**DEP1, "extra": 1}]})
    d = stock_ana(tmp_path, *opts)["departures"]
    assert d["count"] == 1 and d["unreadable"] == 3 and [i["why"] for i in d["items"]] == ["midpoint too tight"]


def test_35_22_departures_move_no_other_figure_of_the_week(tmp_path):
    opts = records(tmp_path)
    before = stock_ana(tmp_path, *opts)
    _with_departures(opts, **{"08": [DEP1]})
    after = stock_ana(tmp_path, *opts)
    for k in ("agent", "decisions", "trades", "what_changed", "min_trades"):
        assert after[k] == before[k], k


def test_35_22_the_weekly_page_draws_the_departures():
    html = (ROOT / "docs" / "dashboard" / "weekly-template.html").read_text(encoding="utf-8")
    assert "function departuresView(" in html and "an.departures" in html
    assert "Departures from the skill" in html


# ---- plan 35, chunk 35.25 (A?dt-sell-analytics): the week's sells, both columns and the replacements -----------------------------

def _sold(sym="AAA", real=-2.0, real_r=-0.2, hyp=20.0, hyp_r=2.0, rep=10.0, rep_r=2.0, **over):
    row = {"symbol": sym, "client_order_id": "dt-2026-12-08-s-1-x", "quantity": 20, "sell_time_utc": "2026-12-08T15:10:00Z",
           "sell_price": 19.9, "realized_usd": real, "realized_r": real_r, "stop": 19.5, "target": 21.0, "avg_entry": 20.0,
           "hypothetical": True, "hypothetical_exit_kind": "target", "hypothetical_exit_price": 21.0,
           "hypothetical_usd": hyp, "hypothetical_r": hyp_r,
           "replacement": {"paired": "by time", "cash_for": "BBB", "symbol": "BBB", "client_order_id": "b1",
                           "result_usd": rep, "result_r": rep_r, "why": None}}
    row.update(over)
    return row


def _with_sold(opts, **by_day):
    res = Path(opts[opts.index("--stock-results-dir") + 1])
    for day, rows in by_day.items():
        p = res / "analytics" / f"2026-12-{day}.json"
        env = json.loads(p.read_text(encoding="utf-8"))
        env["sold_early"] = rows
        p.write_text(json.dumps(env), encoding="utf-8")


def test_35_25_the_week_shows_the_count_of_sells_and_the_sum_of_each_column_marked_hypothetical(tmp_path):
    opts = records(tmp_path)
    _with_sold(opts, **{"08": [_sold(), _sold("CCC", real=-1.0, real_r=-0.1, hyp=-5.0, hyp_r=-0.5, rep=4.0, rep_r=1.0)],
                        "09": [_sold("DDD", real=3.0, real_r=0.3, hyp=1.5, hyp_r=0.15, rep=0.5, rep_r=0.05)]})
    d = stock_ana(tmp_path, *opts)["sold_early"]
    assert d["count"] == 3 and d["days"] == 2 and d["unreadable"] == 0 and d["why"] is None
    assert d["hypothetical"] is True
    assert (d["realized_usd"], d["realized_r"]) == (0.0, 0.0)
    assert (d["hypothetical_usd"], d["hypothetical_r"]) == (16.5, 1.65)
    assert (d["replacement_usd"], d["replacement_r"]) == (14.5, 3.05)
    assert [i["date"] for i in d["items"]] == ["2026-12-08", "2026-12-08", "2026-12-09"]


def test_35_25_a_null_figure_is_left_out_of_its_sum_and_counted(tmp_path):
    opts = records(tmp_path)
    nulled = _sold(hyp=None, hyp_r=None)
    nulled["replacement"] = {**nulled["replacement"], "symbol": None, "result_usd": None, "result_r": None,
                             "why": "no buy of the pot was filled after the sell that day"}
    _with_sold(opts, **{"08": [_sold(), nulled]})
    d = stock_ana(tmp_path, *opts)["sold_early"]
    assert d["count"] == 2 and d["hypothetical_usd"] == 20.0 and d["replacement_usd"] == 10.0
    assert (d["n_realized"], d["n_hypothetical"], d["n_replacement"]) == (2, 1, 1)


def test_35_25_day_files_without_the_key_are_null_with_a_reason_and_an_empty_list_is_a_count_of_zero(tmp_path):
    opts = records(tmp_path)
    d = stock_ana(tmp_path, *opts)["sold_early"]
    assert d["count"] is None and d["realized_usd"] is None and d["items"] == [] and "no sold_early key" in d["why"]
    _with_sold(opts, **{"08": [], "09": []})
    d = stock_ana(tmp_path, *opts)["sold_early"]
    assert d["count"] == 0 and d["why"] is None and d["realized_usd"] is None


def test_35_25_a_row_that_is_not_a_sold_record_is_counted_unreadable_and_left_out(tmp_path):
    opts = records(tmp_path)
    _with_sold(opts, **{"08": [_sold(), "text", {"symbol": "X"}, _sold(hypothetical=False), _sold(realized_usd="9")]})
    d = stock_ana(tmp_path, *opts)["sold_early"]
    assert d["count"] == 1 and d["unreadable"] == 4


def test_35_25_sells_move_no_other_figure_of_the_week(tmp_path):
    opts = records(tmp_path)
    before = stock_ana(tmp_path, *opts)
    _with_sold(opts, **{"08": [_sold()]})
    after = stock_ana(tmp_path, *opts)
    for k in ("agent", "decisions", "trades", "what_changed", "min_trades", "departures"):
        assert after[k] == before[k], k


def test_35_25_the_weekly_page_draws_the_sells_and_says_hypothetical():
    html = (ROOT / "docs" / "dashboard" / "weekly-template.html").read_text(encoding="utf-8")
    assert "function soldEarlyView(" in html and "an.sold_early" in html
    assert "Sold early" in html and "hypothetical" in html.split("function soldEarlyView(")[1][:1500].lower()


# ---- plan 37, chunk 37.13 (A?cpt-sold-early): the crypto week's early sales, both columns and the paired buys ------------------------

def _coin_sold(sym="BTC/USD", real=-2.0, real_r=-0.2, hyp=20.0, hyp_r=2.0, rep=10.0, rep_r=2.0, **over):
    row = _sold(sym, real, real_r, hyp, hyp_r, rep, rep_r, client_order_id="cdt-2026-12-08-sell-x", stop=49000.0,
                target=52000.0, avg_entry=50000.0)
    row["replacement"].pop("cash_for")
    row.update(over)
    return row


def _coin_with_sold(opts, **by_day):
    res = Path(opts[opts.index("--coin-results-dir") + 1])
    for day, rows in by_day.items():
        p = res / "analytics" / f"2026-12-{day}.json"
        env = json.loads(p.read_text(encoding="utf-8"))
        env["sold_early"] = rows
        p.write_text(json.dumps(env), encoding="utf-8")


def test_37_13_the_crypto_week_shows_the_count_of_early_sales_and_the_sum_of_each_column_marked_hypothetical(tmp_path):
    opts = coin_records(tmp_path)
    _coin_with_sold(opts, **{"08": [_coin_sold(), _coin_sold("ETH/USD", real=-1.0, real_r=-0.1, hyp=-5.0, hyp_r=-0.5,
                                                             rep=4.0, rep_r=1.0)],
                             "09": [_coin_sold("SOL/USD", real=3.0, real_r=0.3, hyp=1.5, hyp_r=0.15, rep=0.5, rep_r=0.05)]})
    d = coin_ana(tmp_path, *opts)["sold_early"]
    assert d["count"] == 3 and d["days"] == 2 and d["unreadable"] == 0 and d["why"] is None and d["hypothetical"] is True
    assert (d["realized_usd"], d["realized_r"]) == (0.0, 0.0)
    assert (d["hypothetical_usd"], d["hypothetical_r"]) == (16.5, 1.65)
    assert (d["replacement_usd"], d["replacement_r"]) == (14.5, 3.05)
    assert (d["n_realized"], d["n_hypothetical"], d["n_replacement"]) == (3, 3, 3)
    assert [i["date"] for i in d["items"]] == ["2026-12-08", "2026-12-08", "2026-12-09"]


def test_37_13_a_null_figure_is_left_out_of_its_sum_and_counted(tmp_path):
    opts = coin_records(tmp_path)
    nulled = _coin_sold(hyp=None, hyp_r=None)
    nulled["replacement"] = {**nulled["replacement"], "symbol": None, "result_usd": None, "result_r": None,
                             "why": "no buy of the pot was filled after the sale that day"}
    _coin_with_sold(opts, **{"08": [_coin_sold(), nulled]})
    d = coin_ana(tmp_path, *opts)["sold_early"]
    assert d["count"] == 2 and d["hypothetical_usd"] == 20.0 and d["replacement_usd"] == 10.0
    assert (d["n_realized"], d["n_hypothetical"], d["n_replacement"]) == (2, 1, 1)


def test_37_13_day_files_without_the_key_are_null_with_a_reason_and_an_empty_list_is_a_count_of_zero(tmp_path):
    opts = coin_records(tmp_path)
    d = coin_ana(tmp_path, *opts)["sold_early"]
    assert d["count"] is None and d["realized_usd"] is None and d["items"] == [] and "no sold_early key" in d["why"]
    _coin_with_sold(opts, **{"08": [], "09": []})
    d = coin_ana(tmp_path, *opts)["sold_early"]
    assert d["count"] == 0 and d["why"] is None and d["realized_usd"] is None


def test_37_13_no_results_folder_is_null_with_a_reason_not_zero(tmp_path):
    w = weekly(tmp_path, "--coin-ledger", FX / "coin_ledger.jsonl")
    d = w["tracks"]["crypto_trader"]["analytics"]["sold_early"]
    assert d["count"] is None and d["why"]


def test_37_13_a_row_that_is_not_a_sale_record_is_counted_unreadable_and_left_out(tmp_path):
    opts = coin_records(tmp_path)
    _coin_with_sold(opts, **{"08": [_coin_sold(), "text", {"symbol": "X"}, _coin_sold(hypothetical=False),
                                    _coin_sold(realized_usd="9")]})
    d = coin_ana(tmp_path, *opts)["sold_early"]
    assert d["count"] == 1 and d["unreadable"] == 4


def test_37_13_early_sales_move_no_other_figure_of_the_crypto_week(tmp_path):
    opts = coin_records(tmp_path)
    w0 = weekly(tmp_path, "--coin-ledger", FX / "coin_ledger.jsonl", *opts)
    before = w0["tracks"]["crypto_trader"]
    _coin_with_sold(opts, **{"08": [_coin_sold()]})
    w1 = weekly(tmp_path, "--coin-ledger", FX / "coin_ledger.jsonl", *opts)
    after = w1["tracks"]["crypto_trader"]
    for k in ("agent", "decisions", "trades", "what_changed", "min_trades"):
        assert after["analytics"][k] == before["analytics"][k], k
    for k in ("pot", "trades", "average_r", "sessions", "fees"):
        assert after[k] == before[k], k
    assert w1["combined"] == w0["combined"]


# ---- plan 37, chunk 37.15 (A?cpt-estimate-review): the crypto week's estimates, from the day files alone ------------------------------

def _cer_day(checks=3, coins=2, best=1, held=None, recorded=True, **over):
    held = held if held is not None else [
        {"symbol": "BTC/USD", "at_utc": "2026-12-08T14:00:00Z", "result_usd": 10.0, "result_r": 0.5, "unavailable": None},
        {"symbol": "ETH/USD", "at_utc": "2026-12-08T13:30:00Z", "result_usd": -4.0, "result_r": -0.2, "unavailable": None}]
    blk = {"recorded": recorded, "checks": checks, "coins": coins, "best_named": best, "held": held,
           "why": None if recorded else "no estimates file for the day", "note": "record only"}
    blk.update(over)
    return blk


def _cer_with(opts, **by_day):
    res = Path(opts[opts.index("--coin-results-dir") + 1])
    for day, blk in by_day.items():
        p = res / "analytics" / f"2026-12-{day}.json"
        env = json.loads(p.read_text(encoding="utf-8"))
        env["estimates"] = blk
        p.write_text(json.dumps(env), encoding="utf-8")


def test_37_15_the_crypto_week_adds_up_the_day_files_estimates_with_the_count_each_rests_on(tmp_path):
    opts = coin_records(tmp_path)
    _cer_with(opts, **{"08": _cer_day(), "09": _cer_day(checks=2, coins=1, best=2, held=[
        {"symbol": "SOL/USD", "at_utc": "2026-12-09T15:00:00Z", "result_usd": 1.5, "result_r": 0.15, "unavailable": None}])})
    d = coin_ana(tmp_path, *opts)["estimates"]
    assert (d["checks"], d["coins"], d["best_named"], d["days"]) == (5, 3, 3, 2)
    assert (d["sum_usd"], d["n_usd"], d["sum_r"], d["n_r"]) == (7.5, 3, 0.45, 3)
    assert d["why"] is None and d["unreadable"] == 0 and d["record_only"] is True
    assert [(i["date"], i["symbol"]) for i in d["items"]] == [("2026-12-08", "BTC/USD"), ("2026-12-08", "ETH/USD"),
                                                              ("2026-12-09", "SOL/USD")]


def test_37_15_a_null_result_is_left_out_of_its_sum_and_counted(tmp_path):
    opts = coin_records(tmp_path)
    held = [{"symbol": "BTC/USD", "at_utc": "2026-12-08T14:00:00Z", "result_usd": 10.0, "result_r": None, "unavailable": None},
            {"symbol": "ETH/USD", "at_utc": "2026-12-08T14:00:00Z", "result_usd": None, "result_r": None,
             "unavailable": "OSError"}]
    _cer_with(opts, **{"08": _cer_day(held=held)})
    d = coin_ana(tmp_path, *opts)["estimates"]
    assert (d["sum_usd"], d["n_usd"], d["sum_r"], d["n_r"], d["coins"]) == (10.0, 1, None, 0, 2)


def test_37_15_a_week_with_no_estimates_is_not_recorded_never_zero(tmp_path):
    opts = coin_records(tmp_path)
    d = coin_ana(tmp_path, *opts)["estimates"]           # day files without the key
    assert d["checks"] is None and d["sum_usd"] is None and d["items"] == [] and "no estimates key" in d["why"]
    _cer_with(opts, **{"08": _cer_day(0, 0, 0, held=[], recorded=False), "09": _cer_day(0, 0, 0, held=[], recorded=False)})
    d = coin_ana(tmp_path, *opts)["estimates"]           # the key, but no day had an estimates file
    assert d["checks"] is None and d["coins"] is None and d["best_named"] is None and d["sum_usd"] is None
    assert d["days"] == 0 and "not recorded" in d["why"]
    _cer_with(opts, **{"08": _cer_day(0, 0, 0, held=[])})  # a file with no check in it is a recorded zero
    d = coin_ana(tmp_path, *opts)["estimates"]
    assert d["checks"] == 0 and d["why"] is None and d["days"] == 1


def test_37_15_no_results_folder_is_null_with_a_reason_not_zero(tmp_path):
    w = weekly(tmp_path, "--coin-ledger", FX / "coin_ledger.jsonl")
    d = w["tracks"]["crypto_trader"]["analytics"]["estimates"]
    assert d["checks"] is None and d["why"]


def test_37_15_a_malformed_estimates_block_is_counted_unreadable_and_left_out(tmp_path):
    opts = coin_records(tmp_path)
    _cer_with(opts, **{"08": _cer_day(), "09": "text"})
    d = coin_ana(tmp_path, *opts)["estimates"]
    assert d["checks"] == 3 and d["unreadable"] == 1
    _cer_with(opts, **{"09": _cer_day(held=[{"symbol": "X", "result_usd": "9", "result_r": None}])})
    assert coin_ana(tmp_path, *opts)["estimates"]["unreadable"] == 1
    _cer_with(opts, **{"09": _cer_day(checks=True)})
    assert coin_ana(tmp_path, *opts)["estimates"]["unreadable"] == 1


def test_37_15_estimates_move_no_other_figure_of_the_crypto_week(tmp_path):
    opts = coin_records(tmp_path)
    w0 = weekly(tmp_path, "--coin-ledger", FX / "coin_ledger.jsonl", *opts)
    before = w0["tracks"]["crypto_trader"]
    _cer_with(opts, **{"08": _cer_day()})
    w1 = weekly(tmp_path, "--coin-ledger", FX / "coin_ledger.jsonl", *opts)
    after = w1["tracks"]["crypto_trader"]
    for k in ("agent", "decisions", "trades", "what_changed", "min_trades", "sold_early"):
        assert after["analytics"][k] == before["analytics"][k], k
    for k in ("pot", "trades", "average_r", "sessions", "fees"):
        assert after[k] == before[k], k
    assert w1["combined"] == w0["combined"]


def test_37_15_the_weekly_reader_does_not_open_the_raw_estimates_folder():
    text = (ROOT / "scripts" / "weekly" / "coin_track.py").read_text(encoding="utf-8")
    assert not re.search(r"""sub\(["']estimates["']\)|ESTIMATES_SUB|estimates/""", text)
    assert "estimates_block" in text


def test_37_15_the_weekly_page_draws_the_estimates_and_says_record_only():
    html = (ROOT / "docs" / "dashboard" / "weekly-template.html").read_text(encoding="utf-8")
    assert "function estimatesView(" in html and "an.estimates" in html and "Estimates" in html
    body = html.split("function estimatesView(")[1][:1800].lower()
    assert "record only" in body and "not recorded" in body


# ---- plan 37.17: the crypto week's shadow book (hypothetical), from the day files alone -------------------------------------

def _csw_day(shadow=10.0, actual=4.0, diff=6.0, **over):
    blk = {"recorded": True, "hypothetical": True, "shadow_result_usd": shadow, "actual_result_usd": actual,
           "difference_usd": diff, "note": "paper-on-paper"}
    blk.update(over)
    return blk


def _csw_with(opts, **by_day):
    res = Path(opts[opts.index("--coin-results-dir") + 1])
    for day, blk in by_day.items():
        p = res / "analytics" / f"2026-12-{day}.json"
        env = json.loads(p.read_text(encoding="utf-8"))
        env["shadow"] = blk
        p.write_text(json.dumps(env), encoding="utf-8")


def test_37_17_the_crypto_week_adds_up_the_day_files_shadow_results_beside_the_actual_ones(tmp_path):
    opts = coin_records(tmp_path)
    _csw_with(opts, **{"08": _csw_day(), "09": _csw_day(-3.5, 1.0, -4.5)})
    d = coin_ana(tmp_path, *opts)["shadow"]
    assert d["days"] == 2 and d["hypothetical"] is True and d["record_only"] is True and d["why"] is None
    assert (d["sum_shadow_usd"], d["sum_actual_usd"], d["sum_difference_usd"]) == (6.5, 5.0, 1.5)
    assert (d["n_shadow"], d["n_actual"], d["n_difference"]) == (2, 2, 2)
    assert [(i["date"], i["shadow_result_usd"], i["actual_result_usd"], i["difference_usd"]) for i in d["items"]] == [
        ("2026-12-08", 10.0, 4.0, 6.0), ("2026-12-09", -3.5, 1.0, -4.5)]
    assert "no spread or slippage" in d["note"]


def test_37_17_a_day_with_no_shadow_file_is_left_out_and_a_null_figure_is_counted_not_summed(tmp_path):
    opts = coin_records(tmp_path)
    _csw_with(opts, **{"08": _csw_day(), "09": None})
    d = coin_ana(tmp_path, *opts)["shadow"]
    assert d["days"] == 1 and d["sum_shadow_usd"] == 10.0
    _csw_with(opts, **{"09": _csw_day(2.0, None, None)})
    d = coin_ana(tmp_path, *opts)["shadow"]
    assert (d["days"], d["sum_shadow_usd"], d["n_shadow"], d["sum_actual_usd"], d["n_actual"], d["n_difference"]) == (2, 12.0, 2, 4.0, 1, 1)


def test_37_17_a_week_with_no_shadow_book_is_not_recorded_never_zero(tmp_path):
    opts = coin_records(tmp_path)
    d = coin_ana(tmp_path, *opts)["shadow"]              # day files without the key
    assert d["sum_shadow_usd"] is None and d["items"] == [] and "no shadow key" in d["why"]
    _csw_with(opts, **{"08": None, "09": None})
    d = coin_ana(tmp_path, *opts)["shadow"]              # the key, but no day had a shadow file
    assert d["sum_shadow_usd"] is None and d["days"] == 0 and "not recorded" in d["why"]


def test_37_17_a_malformed_shadow_block_is_counted_unreadable_and_left_out(tmp_path):
    opts = coin_records(tmp_path)
    _csw_with(opts, **{"08": _csw_day(), "09": "text"})
    d = coin_ana(tmp_path, *opts)["shadow"]
    assert d["days"] == 1 and d["unreadable"] == 1
    _csw_with(opts, **{"09": _csw_day(shadow="9")})
    assert coin_ana(tmp_path, *opts)["shadow"]["unreadable"] == 1
    _csw_with(opts, **{"09": _csw_day(hypothetical=False)})
    assert coin_ana(tmp_path, *opts)["shadow"]["unreadable"] == 1


def test_37_17_the_shadow_week_moves_no_other_figure_of_the_crypto_week(tmp_path):
    opts = coin_records(tmp_path)
    before = weekly(tmp_path, "--coin-ledger", FX / "coin_ledger.jsonl", *opts)["tracks"]["crypto_trader"]
    _csw_with(opts, **{"08": _csw_day()})
    after = weekly(tmp_path, "--coin-ledger", FX / "coin_ledger.jsonl", *opts)["tracks"]["crypto_trader"]
    for k in ("agent", "decisions", "trades", "what_changed", "min_trades", "sold_early", "estimates"):
        assert after["analytics"][k] == before["analytics"][k], k
    for k in ("pot", "trades", "average_r", "sessions", "fees"):
        assert after[k] == before[k], k


def test_37_17_the_weekly_reader_does_not_open_the_raw_shadow_folder():
    text = (ROOT / "scripts" / "weekly" / "coin_track.py").read_text(encoding="utf-8")
    assert not re.search(r"""sub\(["']shadow["']\)|SHADOW_SUB|shadow/""", text)
    assert "shadow_block" in text


def test_37_17_the_weekly_page_draws_the_shadow_book_as_hypothetical():
    html = (ROOT / "docs" / "dashboard" / "weekly-template.html").read_text(encoding="utf-8")
    assert "function shadowView(" in html and "an.shadow" in html and "Shadow book (hypothetical)" in html
    body = html.split("function shadowView(")[1][:2200].lower()
    assert "hypothetical" in body and "not recorded" in body and "difference" in body and "actual" in body


def test_skipfields_the_weekly_reader_reads_passed_over_records_with_and_without_the_four_fields():
    old = [FXS["passed_over"], {**FXS["passed_over"], "symbol": "CCC", "exit_kind": "target", "result_r": 2.0,
                                "result_pct": 1.0}]
    said = {"outcome": "skipped", "reason": "spread", "refusal_code": None, "seen_utc": "2026-12-08T15:00:00Z"}
    new = [{**old[0], **said}, {**old[1], **said, "outcome": "refused", "reason": None, "refusal_code": "quote_stale"}]
    for rec in new:
        assert shapes.validate("passed_over", rec) == rec
    mixed = [new[0], old[1]]
    want, _ = analytics_blocks._passed_over(old, "why")
    assert want["count"] == 2
    for po in (new, mixed):
        got, why = analytics_blocks._passed_over(po, "why")
        assert why is None and got == want


# ---- the options trader, the fourth track (plan 38, the options chunk; ADR-0069) -------------------------------------------------
OPT = ("--options-ledger", FX / "options_ledger.jsonl")
OPT_CALL, OPT_PUT = "SPY|2027-01-15|call|717|722", "SPY|2027-01-15|put|700|705"


def options(tmp_path, *extra, week=WEEK, out_name="op"):
    code, res, out_dir = run(tmp_path, *OPT, *extra, week=week, out_name=out_name)
    assert code == 0, res
    return json.loads((out_dir / f"{week}.json").read_text(encoding="utf-8"))["tracks"]["options_trader"]


def test_the_options_fixture_is_a_whole_chain_of_made_up_records():
    recs, err = wr.parse_ledger((FX / "options_ledger.jsonl").read_text(encoding="utf-8"))
    assert err is None and len(recs) > 10
    assert {r["payload"]["broker"] for r in recs} == {"alpaca_paper_osp", "alpaca_paper_dt"}


def test_the_options_track_is_no_record_when_no_ledger_is_given_and_the_others_stay_whole(tmp_path):
    t = weekly(tmp_path)["tracks"]
    assert t["options_trader"] == {"status": "no_record", "reason": "no source given for this record"}
    assert t["stock_daytrader"]["status"] == "ok" and t["buy_hold"]["status"] == "ok"


def test_the_options_week_spreads_opened_closed_result_after_fees_open_units_and_latches(tmp_path):
    o = options(tmp_path)
    assert o["status"] == "ok"
    # one spread opened (the put credit spread), one closed (the call debit spread, opened the week before)
    assert (o["spreads"]["opened"], o["spreads"]["closed"]) == (1, 1)
    assert (o["spreads"]["contracts_opened"], o["spreads"]["contracts_closed"]) == (1, 2)
    assert (o["spreads"]["orders_sent"], o["spreads"]["fills"]) == (2, 2)
    # equity: start 1598.70 cash + 2 x 100 x 2.10 = 2018.70; end cash 2316.75 less the put credit's 140 = 2176.75
    p = o["pot"]
    assert (p["equity_start_usd"], p["equity_end_usd"], p["pnl_usd"]) == (2018.7, 2176.75, 158.05)
    assert p["pnl_pct"] == pytest.approx(158.05 / 2018.7 * 100, abs=1e-5) and p["pot_usd"] == 2000.0
    assert o["fees_paid_usd"] == 1.95                                  # 0.65 + 1.30; the closing fill of the next week is not in
    assert p["realized_usd"] == 118.05                                 # (2.60 - 2.00) x 2 x 100 less the week's 1.95
    assert p["equity_basis_end"] == "stale" and o["marks_stale_end"] is True
    # the open unit at its last mark (the stale one of 12-11), not at its entry
    (u,) = o["open_units_end"]
    assert (u["unit"], u["kind"], u["qty"], u["entry_net"], u["mark"], u["mark_basis"]) == (OPT_PUT, "credit", 1, 2.0, 1.4, "stale")
    assert (u["value_usd"], u["max_loss_usd"], u["exit_by"]) == (140.0, 300.0, "2027-01-14")
    assert p["open_positions_end"] == [OPT_PUT] and o["open_risk_usd_end"] == 300.0
    # the latches at both ends, and the refusals (the dry one is not counted)
    assert o["latches"]["start"]["halt"] is False and o["latches"]["end"]["derisk"] is False
    assert o["latches"]["end"]["peak_equity_usd"] == 2176.75 and o["latches"]["end"]["drawdown_pct"] == 0.0
    assert o["refusals_total"] == 1 and o["refusals_by_code"] == {"spread_open_risk_room": 1}
    assert o["sessions"]["run_dates"] == ["2026-12-07", "2026-12-08", "2026-12-10"] and o["sessions"]["due"] == 5
    assert o["sessions"]["missed_dates"] == ["2026-12-09", "2026-12-11"]


def test_the_options_week_matches_the_pots_own_state_at_both_ends(tmp_path):
    from datetime import timedelta
    from engine.spreadtrade import config as sconfig, pot as spot
    recs, _ = wr.parse_ledger((FX / "options_ledger.jsonl").read_text(encoding="utf-8"))
    cfg, f, t = sconfig.load(), datetime(2026, 12, 5, tzinfo=UTC), datetime(2026, 12, 12, tzinfo=UTC)
    s0, s1 = spot.compute(recs, cfg, f - timedelta(microseconds=1)), spot.compute(recs, cfg, t - timedelta(microseconds=1))
    p = options(tmp_path)["pot"]
    assert p["equity_start_usd"] == float(s0.equity) and p["equity_end_usd"] == float(s1.equity)
    assert p["pnl_usd"] == float(s1.equity - s0.equity)


def test_the_next_week_holds_the_closing_of_the_put_and_nothing_of_this_week(tmp_path):
    o = options(tmp_path, week="2026-W51", out_name="next")
    assert (o["spreads"]["opened"], o["spreads"]["closed"], o["spreads"]["contracts_closed"]) == (0, 1, 1)
    assert o["open_units_end"] == [] and o["pot"]["open_positions_end"] == [] and o["pot"]["equity_basis_end"] == "flat"
    assert o["fees_paid_usd"] == 0.65 and o["pot"]["realized_usd"] == 79.35        # (2.00 - 1.20) x 100 less 0.65
    assert o["pot"]["equity_start_usd"] == 2176.75


def test_a_week_with_nothing_in_it_is_ok_with_zero_counts_and_the_pot_unchanged(tmp_path):
    o = options(tmp_path, week="2026-W52", out_name="quiet")
    assert o["status"] == "ok" and (o["spreads"]["opened"], o["spreads"]["closed"], o["spreads"]["fills"]) == (0, 0, 0)
    assert o["pot"]["pnl_usd"] == 0.0 and o["fees_paid_usd"] == 0.0 and o["refusals_total"] == 0
    assert o["sessions"]["run"] == 0 and o["open_units_end"] == []


def test_the_options_two_runs_write_the_same_bytes_and_no_run_time(tmp_path):
    run(tmp_path, *all_inputs(), *OPT, out_name="o1")
    run(tmp_path, *all_inputs(), *OPT, out_name="o2")
    a = (tmp_path / "o1" / f"{WEEK}.json").read_bytes()
    assert a == (tmp_path / "o2" / f"{WEEK}.json").read_bytes()
    doc = json.loads(a)
    assert [s["name"] for s in doc["sources"]].count("options_ledger") == 1
    assert not re.search(r"generated_at|run_at|\bnow\b", a.decode()) and str(tmp_path) not in a.decode()


def test_a_missing_or_broken_options_record_is_no_record_with_a_reason_and_leaves_the_rest(tmp_path):
    code, _r, out_dir = run(tmp_path, *all_inputs(), "--options-ledger", tmp_path / "missing.jsonl")
    t = json.loads((out_dir / f"{WEEK}.json").read_text(encoding="utf-8"))["tracks"]
    assert code == 0 and t["options_trader"]["status"] == "no_record" and "missing.jsonl" in t["options_trader"]["reason"]
    assert t["stock_daytrader"]["status"] == "ok" and t["buy_hold"]["status"] == "ok"
    # a ledger that fails its hash chain is not worked from
    lines = (FX / "options_ledger.jsonl").read_text(encoding="utf-8").splitlines()
    assert '"2.10"' in lines[2]
    bad = tmp_path / "bad.jsonl"
    bad.write_text("\n".join(lines[:2] + [lines[2].replace('"2.10"', '"9.99"')] + lines[3:]) + "\n", encoding="utf-8")
    code, _r, out_dir = run(tmp_path, "--options-ledger", bad, out_name="b2")
    r = json.loads((out_dir / f"{WEEK}.json").read_text(encoding="utf-8"))["tracks"]["options_trader"]
    assert r["status"] == "no_record" and "hash chain" in r["reason"]


def _chained(rows):
    prev, out = GENESIS, []
    for i, (ts, kind, p) in enumerate(rows, 1):
        r = {"seq": i, "ts_utc": ts, "kind": kind, "payload": {"broker": "alpaca_paper_osp", **p}, "prev_hash": prev}
        r["hash"] = _hash(r)
        prev = r["hash"]
        out.append(json.dumps(r, sort_keys=True, separators=(",", ":")))
    return "\n".join(out) + "\n"


def test_a_ledger_the_pot_cannot_work_is_no_record(tmp_path):
    # a close of a unit never opened: the pot refuses it, so there is no week to add up
    rows = [("2026-12-08T15:00:00+00:00", "order", dict(client_order_id="osp-x", intent="close", unit=OPT_CALL, qty=1,
                                                         net_side="debit", max_loss_usd="0")),
            ("2026-12-08T15:05:00+00:00", "fill", dict(client_order_id="osp-x", intent="close", unit=OPT_CALL, qty=1,
                                                        net_side="debit", net_price="1.00", fees_usd="0",
                                                        filled_at="2026-12-08T15:05:00+00:00"))]
    f = tmp_path / "l.jsonl"
    f.write_text(_chained(rows), encoding="utf-8")
    code, _r, out_dir = run(tmp_path, "--options-ledger", f)
    r = json.loads((out_dir / f"{WEEK}.json").read_text(encoding="utf-8"))["tracks"]["options_trader"]
    assert code == 0 and r["status"] == "no_record" and "the pot cannot be worked from its ledger" in r["reason"]


def test_an_empty_options_ledger_is_a_fresh_pot_not_a_gap(tmp_path):
    f = tmp_path / "l.jsonl"
    f.write_text("", encoding="utf-8")
    code, _r, out_dir = run(tmp_path, "--options-ledger", f)
    o = json.loads((out_dir / f"{WEEK}.json").read_text(encoding="utf-8"))["tracks"]["options_trader"]
    assert code == 0 and o["status"] == "ok" and o["pot"]["pnl_usd"] == 0.0 and o["spreads"]["opened"] == 0


def test_the_combined_total_counts_four_tracks_and_names_the_absent_ones(tmp_path):
    c = weekly(tmp_path)["combined"]
    assert c["tracks_expected"] == ["buy_hold", "stock_daytrader", "crypto_trader", "options_trader"]
    assert {a["track"] for a in c["tracks_absent"]} | set(c["tracks_counted"]) == set(c["tracks_expected"])
    doc = weekly(tmp_path, *COIN, *OPT)
    c = doc["combined"]
    assert c["tracks_counted"] == ["stock_daytrader", "crypto_trader", "options_trader"]
    assert [a["track"] for a in c["tracks_absent"]] == ["buy_hold"]
    assert c["start_usd"] == round(1999.0 + 2002.9663 + 2018.7, 6) and c["end_usd"] == round(1998.0 + 2109.7913 + 2176.75, 6)
    assert c["difference_usd"] == round(c["end_usd"] - c["start_usd"], 6)
    assert doc["tracks"]["options_trader"]["pot"]["equity_end_usd"] == 2176.75          # the sum does not touch the record


def test_an_options_track_with_no_record_is_absent_from_the_combined_view(tmp_path):
    code, res, out_dir = run(tmp_path, *all_inputs(), "--options-ledger", tmp_path / "gone.jsonl")
    c = json.loads((out_dir / f"{WEEK}.json").read_text(encoding="utf-8"))["combined"]
    assert c["tracks_counted"] == ["stock_daytrader"]
    assert "gone.jsonl" in {a["track"]: a["why"] for a in c["tracks_absent"]}["options_trader"]


def test_the_options_day_files_say_whether_each_days_ledger_and_account_agreed(tmp_path):
    d = tmp_path / "days"
    d.mkdir()
    (d / "2026-12-07.json").write_text(json.dumps({"day": "2026-12-07", "reconciled": True}), encoding="utf-8")
    (d / "2026-12-08.json").write_text(json.dumps({"day": "2026-12-08", "reconciled": False}), encoding="utf-8")
    (d / "2026-12-09.json").write_text(json.dumps({"day": "2026-12-09", "reconciled": None}), encoding="utf-8")
    (d / "2026-12-10.json").write_text("not json", encoding="utf-8")
    (d / "2026-12-20.json").write_text(json.dumps({"reconciled": False}), encoding="utf-8")        # outside the week
    df = options(tmp_path, "--options-results-dir", d)["day_files"]
    assert df["dates"] == ["2026-12-07", "2026-12-08", "2026-12-09"] and df["unreadable"] == 1
    assert df["not_reconciled"] == ["2026-12-08"] and df["unconfirmed"] == ["2026-12-09"] and len(df["sha256"]) == 64
    # no folder, a folder that is not there, a folder with no file for the week: null or empty with a reason, money untouched
    assert options(tmp_path, out_name="n1")["day_files"]["dates"] is None
    assert "not there" in options(tmp_path, "--options-results-dir", tmp_path / "x", out_name="n2")["day_files"]["why"]
    empty = tmp_path / "e"
    empty.mkdir()
    o = options(tmp_path, "--options-results-dir", empty, out_name="n3")
    assert o["day_files"]["dates"] == [] and o["day_files"]["why"] and o["pot"]["pnl_usd"] == 158.05


def test_the_options_day_files_move_no_money_figure(tmp_path):
    d = tmp_path / "days"
    d.mkdir()
    (d / "2026-12-07.json").write_text(json.dumps({"reconciled": False, "pot": {"equity": "99999"}}), encoding="utf-8")
    a, b = options(tmp_path, out_name="a"), options(tmp_path, "--options-results-dir", d, out_name="b")
    # the analytics block says why it has no record in words that name the folder given, so it is left out here (40.?osp-weekly)
    assert {k: v for k, v in a.items() if k not in ("day_files", "analytics")} == \
        {k: v for k, v in b.items() if k not in ("day_files", "analytics")}


def test_the_weekly_script_itself_names_nothing_of_the_options_pot():
    src = (ROOT / "scripts/weekly_review.py").read_text(encoding="utf-8")
    assert not re.search(r"alpaca_paper_osp|spread-ledger|engine\.spreadtrade|\bspreadtrade\b|options_spread|[\"']osp-|spread_ledger|"
                         r"spread_report|spread_order", src)
    assert "options_track" in src


def test_the_options_reader_imports_only_the_pots_config_and_state_and_no_order_path():
    files = [ROOT / "scripts/weekly_review.py", *sorted((ROOT / "scripts/weekly").glob("*.py")),
             ROOT / "scripts/build_weekly_dashboard.py"]
    used = {m for p in files for m in _imports(p) if m.startswith("engine.spreadtrade")}
    assert used and {m.split(".")[2] for m in used if m.count(".") >= 2} <= {"config", "pot", "departures"}
    for p in files:
        for m in _imports(p):
            assert not re.match(r"(?:scripts\.)?spread_\w+$|engine\.alpaca_adapter|engine\.broker|engine\.spreadtrade\.(?:decision|quotes)", m), (_rel(p), m)


def test_the_options_reader_opens_nothing_for_writing_and_reading_leaves_the_folder_as_it_was(tmp_path):
    src = (ROOT / "scripts" / "weekly" / "options_track.py").read_text(encoding="utf-8")
    called = {n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", "")
              for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Call)}
    assert not called & {"open", "write_text", "write_bytes", "mkdir", "unlink", "rename", "system", "run", "Popen", "urlopen"}
    d = tmp_path / "days"
    d.mkdir()
    (d / "2026-12-07.json").write_text(json.dumps({"reconciled": True}), encoding="utf-8")
    before = sorted((p.as_posix(), p.stat().st_mtime_ns) for p in tmp_path.rglob("*") if p.is_file())
    run(tmp_path, *all_inputs(), *OPT, "--options-results-dir", d)
    after = sorted((p.as_posix(), p.stat().st_mtime_ns) for p in tmp_path.rglob("*")
                   if p.is_file() and "out" not in p.relative_to(tmp_path).parts[:1])
    assert after == before


def test_each_tracks_reader_reads_only_its_own_record(tmp_path):
    """Handing the options reader another pot's ledger gives it a fresh pot, and the other readers the options ledger
    gives them nothing of theirs: the records never mix."""
    code, _r, out_dir = run(tmp_path, "--options-ledger", FX / "coin_ledger.jsonl", "--coin-ledger", FX / "coin_ledger.jsonl",
                            "--stock-ledger", FX / "stock_ledger.jsonl")
    t = json.loads((out_dir / f"{WEEK}.json").read_text(encoding="utf-8"))["tracks"]
    assert t["options_trader"]["status"] == "ok" and t["options_trader"]["pot"]["pnl_usd"] == 0.0
    assert t["options_trader"]["spreads"]["fills"] == 0 and t["crypto_trader"]["pot"]["equity_end_usd"] == 2109.7913
    code, _r, out_dir = run(tmp_path, "--coin-ledger", FX / "options_ledger.jsonl", "--stock-ledger", FX / "options_ledger.jsonl",
                            out_name="rev")
    t = json.loads((out_dir / f"{WEEK}.json").read_text(encoding="utf-8"))["tracks"]
    for k in ("stock_daytrader", "crypto_trader"):
        assert t[k]["status"] != "ok" or (t[k]["trades"]["entries"] == 0 and t[k]["pot"]["pnl_usd"] == 0.0), k


def test_repo_mode_reads_the_options_ledger_from_its_branch_with_git_show_and_fetches_it_apart(tmp_path, monkeypatch):
    import subprocess
    from engine.spreadtrade import config as sconfig
    repo = tmp_path / "repo"
    repo.mkdir()

    def git(*a):
        subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True,
                       capture_output=True)
    git("init", "-q", "-b", "scratch")
    branch = sconfig.load().ledger_branch
    git("checkout", "-q", "--orphan", branch)
    git("rm", "-rfq", "--ignore-unmatch", ".")
    shutil.copy(FX / "options_ledger.jsonl", repo / "ledger.jsonl")
    git("add", "-A")
    git("commit", "-qm", "b")
    git("update-ref", f"refs/remotes/origin/{branch}", "HEAD")
    seen = []
    real = wr._run
    monkeypatch.setattr(wr, "_run", lambda cmd, cwd=None: (seen.append(cmd), real(cmd, cwd))[1]
                        if cmd[0] != "gh" else (1, "", "no gh in tests"))
    code, _r, out_dir = run(tmp_path, "--repo", repo)
    doc = json.loads((out_dir / f"{WEEK}.json").read_text(encoding="utf-8"))
    assert code == 0 and doc["tracks"]["options_trader"]["status"] == "ok"
    assert doc["tracks"]["options_trader"]["pot"]["equity_end_usd"] == 2176.75
    assert any("show" in c and f"origin/{branch}:ledger.jsonl" in c for c in seen)
    assert not [c for c in seen if "fetch" in c or "checkout" in c or "push" in c]
    # with --fetch the pot's branch is fetched on its own, so a branch not on the remote yet stops no other fetch
    seen.clear()
    run(tmp_path, "--repo", repo, "--fetch", out_name="f")
    fetches = [c for c in seen if "fetch" in c]
    assert len(fetches) == 2 and fetches[1][-1] == branch and branch not in fetches[0]


# ---- plan 40, chunk 40.?osp-weekly (A11, A13): the options pot's analytics, read from its own folders -----------------------------

from scripts.weekly import options_track  # noqa: E402


def opt_records(tmp_path, **kw):
    """The same fixture folders, named for the options pot's options."""
    return [o.replace("--stock-", "--options-") if isinstance(o, str) else o for o in records(tmp_path, **kw)]


def opt_ana(tmp_path, *extra):
    t = options(tmp_path, *extra, out_name="oa")
    assert t["status"] == "ok"
    return t["analytics"]


def test_osp_weekly_the_blocks_are_filled_from_the_pots_own_records(tmp_path):
    a = opt_ana(tmp_path, *opt_records(tmp_path))
    assert a["agent"]["calls"]["count"] == 2 and a["agent"]["trace"]["traced"] == 1
    assert a["decisions"]["candidates"]["seen"] == 3 and a["decisions"]["helpers"]["answers"] == 2
    assert a["trades"]["count"] == 3 and a["trades"]["closed"] == 2
    assert a["what_changed"]["days_stamped"] == 2 and a["what_changed"]["model_changes"] == 1
    assert a["why"] == {} and a["sources"]["analytics"]["dates"] == ["2026-12-08", "2026-12-09"]


def test_osp_weekly_without_records_each_block_is_null_with_a_why_and_the_money_stays(tmp_path):
    t = options(tmp_path)
    a = t["analytics"]
    for b in ("agent", "decisions", "trades", "what_changed"):
        assert a[b] is None and a["why"][b]
    assert "--options-stamps-dir" in a["why"]["what_changed"] and "--options-trace-dir" in a["why"]["agent"]
    assert a["sources"]["analytics"] == {"dates": [], "sha256": None, "unreadable": 0}
    assert t["pot"]["pnl_usd"] == 158.05 and "spreads" in t


def test_osp_weekly_the_guards_own_call_log_is_added_to_the_days_calls(tmp_path):
    extra = opt_records(tmp_path)
    _w(tmp_path / "res" / "calls" / "guard" / "2026-12-08.jsonl", _jl([{**FXS["call"], "ms": 300}]))
    c = opt_ana(tmp_path, *extra)["agent"]["calls"]
    assert (c["count"], c["days"]) == (3, 1)


def test_osp_weekly_a_unit_held_for_days_counts_once_as_its_latest_record(tmp_path):
    res = tmp_path / "res"
    open_ = {**FXS["trade"], "client_order_id": "osp-1", "exit_kind": "open", "seconds_in_trade": 100.0}
    shut = {**FXS["trade"], "client_order_id": "osp-1", "exit_kind": "target", "seconds_in_trade": 900.0}
    for day, tr in (("2026-12-08", open_), ("2026-12-09", {**open_, "seconds_in_trade": 500.0}), ("2026-12-10", shut)):
        _w(res / "analytics" / f"{day}.json", json.dumps({"schema": 1, "date": day, "paper_only": True, "trades": [tr],
                                                         "day": {**FXS["day"], "date": day}, "missing": []}))
    a = opt_ana(tmp_path, "--options-results-dir", res)
    assert a["trades"]["count"] == 1 and a["trades"]["closed"] == 1 and a["trades"]["exit_kinds"]["target"] == 1
    assert a["trades"]["exit_kinds"]["open"] == 0 and len(a["trades"]["days"]) == 3


def test_osp_weekly_a_file_that_does_not_fit_its_shape_is_counted_and_left_out(tmp_path):
    opts = opt_records(tmp_path)
    res = tmp_path / "res"
    env = json.loads((res / "analytics" / "2026-12-09.json").read_text())
    env["trades"][0]["extra"] = 1
    _w(res / "analytics" / "2026-12-09.json", json.dumps(env))
    a = opt_ana(tmp_path, *opts)
    assert a["trades"]["count"] == 2 and a["sources"]["analytics"]["unreadable"] == 1


def test_osp_weekly_the_default_folder_is_the_pots_own_results_folder_of_the_repo_read():
    assert options_track.results_dir(None, None) is None
    assert options_track.results_dir(None, "/some/repo") == Path("/some/repo/results/spreadtrade")
    assert (options_track.STAMPS_SUB, options_track.TRACES_SUB) == ("stamps", "traces")


def test_osp_weekly_stamps_and_traces_default_to_stamps_and_traces_inside_the_results_folder(tmp_path):
    opts = opt_records(tmp_path)
    named = opt_ana(tmp_path, *opts)
    res = tmp_path / "res"
    shutil.copytree(tmp_path / "stamps", res / "stamps")
    shutil.copytree(tmp_path / "traces", res / "traces")
    shutil.rmtree(tmp_path / "stamps")
    shutil.rmtree(tmp_path / "traces")
    assert opt_ana(tmp_path, "--options-results-dir", res)["what_changed"] == named["what_changed"]


def test_osp_weekly_other_tracks_are_unchanged_by_an_options_folder(tmp_path):
    alone = weekly(tmp_path, "--coin-ledger", FX / "coin_ledger.jsonl", "--stock-ledger", FX / "stock_ledger.jsonl")
    both = weekly(tmp_path, "--coin-ledger", FX / "coin_ledger.jsonl", "--stock-ledger", FX / "stock_ledger.jsonl",
                  *OPT, *opt_records(tmp_path))
    for k in ("stock_daytrader", "crypto_trader"):
        assert alone["tracks"][k] == both["tracks"][k]


def test_osp_weekly_the_reader_opens_nothing_for_writing(tmp_path):
    src = (ROOT / "scripts" / "weekly" / "options_track.py").read_text(encoding="utf-8")
    called = {n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", "")
              for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Call)}
    assert not called & {"open", "write_text", "write_bytes", "mkdir", "unlink", "rename"}


# ---- plan 40, chunk 40.?model-from-trace (A?model-from-trace): an unknown model is read from the day's trace ----------------------

def _stamp(**kw):
    return {**FXS["stamp"], **kw}


def _trace_with(tokens, status="ok"):
    return {**FXS["trace"], "status": status, "reason": None if status == "ok" else "no transcript", "tokens": tokens}


def _tok(out):
    return {"in": 1, "out": out, "cache_read": 0, "cache_written": 0}


def test_model_from_trace_takes_the_model_with_the_most_output_tokens():
    f = analytics_blocks.model_from_trace
    assert f(_trace_with({"m-a": _tok(10), "m-b": _tok(500), "m-c": _tok(499)})) == "m-b"
    assert f(_trace_with({"m-b": _tok(7), "m-a": _tok(7)})) == "m-a"                       # a tie: the name that sorts first
    assert f(_trace_with({"m-a": _tok(0)})) is None and f(_trace_with({})) is None
    assert f(_trace_with({"m-a": _tok(9)}, status="no_record")) is None and f(None) is None


def test_what_changed_uses_the_trace_model_for_an_unknown_stamp_and_says_so():
    stamps = {"2026-12-08": _stamp(model="unknown"), "2026-12-09": _stamp(model="unknown")}
    traces = {"2026-12-08": _trace_with({"m-a": _tok(900), "m-b": _tok(5)}),
              "2026-12-09": _trace_with({"m-a": _tok(1), "m-b": _tok(80)})}
    w, _ = analytics_blocks.what_changed_block(stamps, "why", traces)
    assert w["models"] == ["m-a", "m-b"] and w["model_from_trace"] == ["2026-12-08", "2026-12-09"]
    (c,) = w["changes"]
    assert (c["what"], c["before"], c["after"], c["model_from_trace"]) == ("model", "m-a", "m-b", ["2026-12-08", "2026-12-09"])
    assert w["model_changes"] == 1 and "model from the trace" in w["note"].lower()


def test_what_changed_keeps_unknown_when_the_day_has_no_usable_trace_and_a_named_model_is_never_replaced():
    stamps = {"2026-12-08": _stamp(model="unknown"), "2026-12-09": _stamp(model="model-x")}
    traces = {"2026-12-08": _trace_with({"m-a": _tok(9)}, status="no_record"),
              "2026-12-09": _trace_with({"m-z": _tok(9)})}
    w, _ = analytics_blocks.what_changed_block(stamps, "why", traces)
    assert w["models"] == ["model-x", "unknown"] and w["model_from_trace"] == []
    assert "from the trace" not in w["note"].lower()
    w2, _ = analytics_blocks.what_changed_block(stamps, "why")
    assert w2 == w


def test_the_weekly_file_says_model_from_the_trace_for_the_stock_week(tmp_path):
    opts = records(tmp_path)
    for d in ("2026-12-08", "2026-12-09"):
        _w(tmp_path / "stamps" / f"{d}.json", json.dumps(_stamp(model="unknown")))
    _w(tmp_path / "traces" / "2026-12-08.json", json.dumps(_trace_with({"m-a": _tok(30), "m-b": _tok(3)})))
    w = stock_ana(tmp_path, *opts)["what_changed"]
    assert w["models"] == ["m-a", "unknown"] and w["model_from_trace"] == ["2026-12-08"]
    assert w["model_changes"] == 1

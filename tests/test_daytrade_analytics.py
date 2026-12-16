"""Spec 40, chunk 40.5 (A8, A10): each trade's analytics after the close, from a fixture ledger and fixture bars.

Fakes only: no network, no keys, no broker. The ledger is the day-trading report's own fixture day (hand-chained, in
the adapter's record shapes; tests/test_daytrade_ledger_contract.py guards those against the real adapter), with the
quote the order script records at the decision added to each decision.
"""
import ast
import builtins
import io
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from engine import analytics_shapes as shapes  # noqa: E402
from engine.daytrade import config as dtconfig  # noqa: E402
from engine.daytrade import report  # noqa: E402
from engine.ledger import Ledger  # noqa: E402
import daytrade_analytics as cli  # noqa: E402
import test_daytrade_report as fx  # noqa: E402   the report's own fixture helpers

UTC = timezone.utc
DAY = fx.DAY                                       # 2026-12-10, after the sealed holdout
NOW = datetime(2026, 12, 10, 21, 30, tzinfo=UTC)
CFG = dtconfig.load()
C1, C2, C3, FLAT3 = fx.C1, fx.C2, fx.C3, fx.FLAT3


def decision_q(ts, coid, sym, qty, entry, stop, target, written_secs_before=10, bid=None, ask=None, age=1.5):
    """The report fixture's decision, with the order script's quote block and a written_at a few seconds earlier."""
    rec = fx.decision(ts, coid, sym, qty, entry, stop, target)
    t = datetime.fromisoformat(ts)
    rec[2]["decision"]["written_at"] = (t.astimezone(UTC) - timedelta(
        seconds=written_secs_before)).strftime("%Y-%m-%dT%H:%M:%SZ")
    rec[2]["quote"] = {"bid": bid if bid is not None else entry - 0.02, "ask": ask if ask is not None else entry,
                       "quote_time": ts, "quote_age_seconds": age}
    return rec


def day_records():
    recs = []
    for r in fx.good_day():
        recs.append(r)
    out = []
    for ts, kind, p in recs:
        if kind == "decision":
            d = p["decision"]
            out.append(decision_q(ts, p["client_order_id"], d["symbol"], p["qty"], d["entry"], d["stop"], d["target"]))
        else:
            out.append((ts, kind, p))
    return out


def bar(hhmm, o, h, l, c, day=DAY):
    return {"time": f"{day}T{hhmm}:00Z", "open": o, "high": h, "low": l, "close": c}


def fake_bars_table():
    return {
        "AAA": [bar("14:39", 20.0, 25.0, 15.0, 20.0),                      # before the fill: must not count
                bar("14:40", 20.0, 20.4, 19.8, 20.2), bar("15:00", 20.2, 21.0, 20.1, 20.9),
                bar("15:30", 20.9, 21.0, 20.8, 21.0), bar("15:31", 21.0, 30.0, 10.0, 21.0)],   # after the exit
        "BBB": [bar("16:00", 19.8, 19.9, 19.7, 19.8), bar("16:15", 19.8, 19.85, 19.55, 19.6),
                bar("16:30", 19.6, 19.62, 19.58, 19.6)],
        "CCC": [bar("18:00", 50.0, 50.5, 49.9, 50.2), bar("19:00", 50.2, 50.3, 49.7, 50.0),
                bar("20:40", 50.0, 50.4, 50.0, 50.3)],
        "SPY": [bar("14:34", 590.0, 591.0, 589.0, 590.0),                  # before the window (09:34 New York)
                bar("14:35", 600.0, 601.0, 599.0, 600.5), bar("17:00", 601.0, 602.0, 600.0, 601.5),
                bar("20:49", 602.0, 603.5, 601.5, 603.0),                  # 15:49 New York: the last in the window
                bar("20:50", 603.0, 650.0, 603.0, 650.0)],                 # at the flat-by time: outside
    }


class Bars:
    """The injected market data: records every request, answers from a table, raises for a symbol listed in `boom`."""

    def __init__(self, table=None, boom=()):
        self.table = fake_bars_table() if table is None else table
        self.boom, self.calls = set(boom), []

    def __call__(self, symbol, start, end):
        self.calls.append((symbol, start, end))
        if symbol in self.boom:
            raise ConnectionError("secret-looking text that must not reach the file")
        return list(self.table.get(symbol, []))


class World:
    def __init__(self, tmp_path, records=None, bars=None):
        self.tmp = tmp_path
        self.ledger = fx.write_ledger(tmp_path / "dt.jsonl", records if records is not None else day_records())
        self.out = tmp_path / "res"
        self.bars = bars or Bars()

    def run(self, *extra, now=NOW, date=DAY):
        deps = cli.Deps(now=lambda: now, bars=self.bars)
        buf = io.StringIO()
        code = cli.main(["--ledger", self.ledger, "--out-dir", str(self.out), "--date", date, *extra], env={},
                        out=buf, deps=deps)
        return code, json.loads(buf.getvalue())

    @property
    def path(self):
        return self.out / "analytics" / f"{DAY}.json"

    def rec(self):
        return json.loads(self.path.read_text(encoding="utf-8"))


@pytest.fixture
def world(tmp_path):
    return World(tmp_path)


def by_symbol(rec):
    return {t["symbol"]: t for t in rec["trades"]}


# ---- A8: each trade's figures ----------------------------------------------------------------------------------------

def test_a8_one_validated_trade_record_per_round_trip(world):
    code, res = world.run()
    assert code == 0 and res["outcome"] == "written" and res["trades"] == 3
    rec = world.rec()
    assert [t["symbol"] for t in rec["trades"]] == ["AAA", "BBB", "CCC"]
    for t in rec["trades"]:
        assert shapes.validate("trade", t) == t
    shapes.validate("day", rec["day"])
    assert set(rec) == {"schema", "date", "paper_only", "trades", "day", "passed_over", "departures", "sold_early", "missing"} and rec["paper_only"] is True


def test_a8_time_in_trade_exit_kind_and_the_two_delays(world):
    world.run()
    t = by_symbol(world.rec())
    assert t["AAA"]["seconds_in_trade"] == 3000.0 and t["AAA"]["exit_kind"] == "target"      # 14:40 to 15:30
    assert t["BBB"]["seconds_in_trade"] == 1800.0 and t["BBB"]["exit_kind"] == "stop"        # 16:00 to 16:30
    assert t["CCC"]["seconds_in_trade"] == 9600.0 and t["CCC"]["exit_kind"] == "flatten"     # 18:00 to 20:40
    assert t["AAA"]["decision_to_order_seconds"] == 10.0                                     # written_at 10 s earlier
    assert t["AAA"]["order_to_fill_seconds"] == 0.0                                          # the fixture writes both at once


def test_a8_quote_age_and_spread_come_from_the_recorded_quote(world):
    world.run()
    a = by_symbol(world.rec())["AAA"]
    assert a["quote_age_seconds"] == 1.5 and a["spread_at_entry"] == 0.02


def test_a8_excursions_in_r_use_only_the_bars_between_entry_and_exit(world):
    world.run()
    t = by_symbol(world.rec())
    # AAA: entry 20.00, stop 19.50 (R = 0.50); high 21.00, low 19.80 between 14:40 and 15:30 (the 14:39 and 15:31 bars are out)
    assert t["AAA"]["mfe_r"] == 2.0 and t["AAA"]["mae_r"] == -0.4
    # BBB: entry 19.80, stop 19.60 (R = 0.20); high 19.90, low 19.55
    assert t["BBB"]["mfe_r"] == 0.5 and t["BBB"]["mae_r"] == -1.25
    # CCC: entry 50.00, stop 49.00 (R = 1.00); high 50.50, low 49.70
    assert t["CCC"]["mfe_r"] == 0.5 and t["CCC"]["mae_r"] == -0.3




def open_day_records():
    """AAA bought and never sold."""
    recs = [r for r in day_records() if r[2].get("client_order_id") in (C1, None) or r[2].get("symbol") == "AAA"]
    return [r for r in recs if not (r[1] == "fill" and r[2].get("side") == "sell")]


def test_a8_an_open_trade_is_marked_open_and_its_time_is_null_with_a_why(tmp_path):
    w = World(tmp_path, records=open_day_records())
    code, _ = w.run()
    assert code == 0
    rec = w.rec()
    (t,) = rec["trades"]
    assert t["exit_kind"] == "open" and t["seconds_in_trade"] is None
    assert {"where": f"trade {C1}", "field": "seconds_in_trade",
            "why": "the position is not closed in the ledger"} in rec["missing"]
    assert t["mfe_r"] == 20.0 and t["mae_r"] == -20.0     # still measured, to the end of the session window (the late 15:31 bar counts)


def test_a8_an_unfilled_entry_is_a_trade_with_nulls_and_a_why_for_each(tmp_path):
    recs = [r for r in open_day_records() if r[1] != "fill"]
    w = World(tmp_path, records=recs)
    assert w.run()[0] == 0
    rec = w.rec()
    (t,) = rec["trades"]
    assert t["order_to_fill_seconds"] is None and t["mfe_r"] is None and t["mae_r"] is None
    fields = {m["field"] for m in rec["missing"] if m["where"] == f"trade {C1}"}
    assert {"seconds_in_trade", "order_to_fill_seconds", "mfe_r", "mae_r"} <= fields


def test_a_figure_with_no_source_is_null_with_a_why_never_a_guess(tmp_path):
    recs = [(ts, k, {x: y for x, y in p.items() if x != "quote"}) for ts, k, p in day_records()]
    w = World(tmp_path, records=recs, bars=Bars(boom=("BBB",)))
    assert w.run()[0] == 0
    rec = w.rec()
    t = by_symbol(rec)
    assert t["AAA"]["quote_age_seconds"] is None and t["AAA"]["spread_at_entry"] is None
    assert t["BBB"]["mfe_r"] is None and t["BBB"]["mae_r"] is None and t["AAA"]["mfe_r"] == 2.0
    why = {(m["where"], m["field"]): m["why"] for m in rec["missing"]}
    assert why[(f"trade {C2}", "mfe_r")] == "the bars could not be read (ConnectionError)"
    assert why[(f"trade {C1}", "quote_age_seconds")]
    assert "secret-looking" not in w.path.read_text(encoding="utf-8")        # a client's text never reaches the file


# ---- A10: SPY beside the pot -------------------------------------------------------------------------------------------

def test_a10_spy_over_the_session_window_beside_the_pots_figure(world):
    world.run()
    day = world.rec()["day"]
    # window 09:35 to 15:50 New York (winter, UTC-5) = 14:35Z to 20:50Z; SPY 600.00 open of the 14:35 bar, 603.00 close
    # of the 20:49 bar: the bars at 14:34 and 20:50 are outside it.
    assert day["window_start_utc"] == "2026-12-10T14:35:00Z" and day["window_end_utc"] == "2026-12-10T20:50:00Z"
    assert day["benchmark_symbol"] == "SPY" and day["benchmark_return_pct"] == 0.5
    assert day["pot_return_pct"] == 0.9 and day["trades"] == 3         # +$18 on the $2,000 pot
    assert day["date"] == DAY


def test_a10_spy_missing_is_null_with_a_why_and_the_pot_figure_stays(tmp_path):
    w = World(tmp_path, bars=Bars(table={}))
    assert w.run()[0] == 0
    rec = w.rec()
    assert rec["day"]["benchmark_return_pct"] is None and rec["day"]["pot_return_pct"] == 0.9
    assert any(m["where"] == "day" and m["field"] == "benchmark_return_pct" and m["why"] for m in rec["missing"])


def test_an_early_close_day_ends_the_window_at_its_flat_by_time(tmp_path):
    table = fake_bars_table()
    table["SPY"] = [bar("14:35", 600.0, 601.0, 599.0, 600.5), bar("17:30", 601.0, 602.0, 600.0, 601.0)]  # last bar 12:30 NY
    w = World(tmp_path, bars=Bars(table))
    w.run()
    assert w.rec()["day"]["window_end_utc"] == "2026-12-10T17:50:00Z"           # 12:50 New York


# ---- agreement with the day-trading report -------------------------------------------------------------------------------

def report_for(w):
    recs = list(Ledger(w.ledger))
    return report.build(recs, CFG, datetime.fromisoformat(DAY).date(), now=report.day_end(
        datetime.fromisoformat(DAY).date()), ledger_info={"verified": True, "records": len(recs), "path": None})


def test_the_figures_agree_with_the_day_trading_report_for_the_same_day(world):
    world.run()
    mine, theirs = world.rec(), report_for(world)
    assert len(mine["trades"]) == theirs["trades"]["entries"]
    assert mine["day"]["pot_return_pct"] == theirs["pnl"]["realized_today_pct_of_pot"]
    legs = {c["client_order_id"]: c["leg"] for c in theirs["trades"]["closed"]}
    kind_by_coid = {t["client_order_id"]: t["exit_kind"] for t in mine["trades"]}
    assert kind_by_coid[C1] == legs[C1] == "target" and kind_by_coid[C2] == legs[C2] == "stop"
    assert legs[FLAT3] == "flatten" and kind_by_coid[C3] == "flatten"          # a flatten carries its own order id
    assert sorted(kind_by_coid.values()) == sorted(c["leg"] for c in theirs["trades"]["closed"])


def test_a_refused_entry_is_not_a_trade(tmp_path):
    recs = day_records() + [fx.refusal(fx.at("19:00"), ["quote_stale"], client_order_id=C2)]
    w = World(tmp_path, records=recs)
    w.run()
    assert [t["symbol"] for t in w.rec()["trades"]] == ["AAA", "CCC"]


# ---- read only, own folder, same bytes ---------------------------------------------------------------------------------------

def test_a_second_run_gives_the_same_bytes_and_the_clock_is_not_in_the_file(world):
    world.run(now=NOW)
    first = world.path.read_bytes()
    world.run(now=datetime(2026, 12, 12, 3, 0, tzinfo=UTC))
    assert world.path.read_bytes() == first
    assert b"generated" not in first and b"2026-12-12" not in first
    assert first.endswith(b"\n") and json.loads(first)["schema"] == 1


def test_the_ledger_is_byte_for_byte_as_it_was(world):
    files = [Path(world.ledger), Path(world.ledger + ".head")]
    before = [p.read_bytes() for p in files]
    mtimes = [p.stat().st_mtime_ns for p in files]
    world.run()
    assert [p.read_bytes() for p in files] == before and [p.stat().st_mtime_ns for p in files] == mtimes


class Recorder:
    """Every path a write, create, move or delete goes through (open, os and pathlib)."""

    def __init__(self, monkeypatch):
        self.paths = []
        real_open = builtins.open

        def rec(p):
            if isinstance(p, (str, bytes, os.PathLike)):
                self.paths.append(Path(os.fsdecode(os.path.abspath(p))))

        def open_(file, mode="r", *a, **k):
            if any(c in str(mode) for c in "wax+"):
                rec(file)
            return real_open(file, mode, *a, **k)
        monkeypatch.setattr(builtins, "open", open_)
        for mod, names in ((os, ("replace", "rename", "remove", "unlink", "mkdir", "makedirs", "rmdir")),
                           (Path, ("write_text", "write_bytes", "mkdir", "touch", "unlink", "rename", "replace"))):
            for name in names:
                monkeypatch.setattr(mod, name, self._wrap(getattr(mod, name), rec))

    @staticmethod
    def _wrap(fn, rec):
        def wrapped(*a, **k):
            if a:
                rec(a[0])
            if fn.__name__ in ("replace", "rename") and len(a) > 1:
                rec(a[1])
            return fn(*a, **k)
        return wrapped


def test_it_writes_only_inside_the_results_folders_analytics_subfolder(world, monkeypatch):
    from engine.daytrade import calllog
    monkeypatch.setattr(calllog, "CALLS_DIR", world.tmp / "calls")
    rec = Recorder(monkeypatch)
    code, _ = world.run()
    monkeypatch.undo()
    assert code == 0 and rec.paths
    allowed = (world.out / "analytics", world.tmp / "calls")
    outside = [str(p) for p in rec.paths if p != world.out and not any(p == a or p.is_relative_to(a) for a in allowed)]   # world.out: made, nothing in it
    assert outside == []
    assert not [p for p in rec.paths if p.is_relative_to(ROOT)]
    assert sorted(x.name for x in world.out.rglob("*") if x.is_file()) == [f"{DAY}.json"]


def test_the_default_folder_is_the_tracks_own_results_folder():
    assert cli.DEFAULT_OUT_DIR == ROOT / "results" / "daytrade" and cli.SUBFOLDER == "analytics"
    assert cli.DEFAULT_LEDGER == ROOT / "data" / "daytrade" / "ledger.jsonl"


# ---- no order path ---------------------------------------------------------------------------------------------------------

def test_the_script_imports_no_order_path_and_names_no_order_call():
    tree = ast.parse((ROOT / "scripts" / "daytrade_analytics.py").read_text(encoding="utf-8"))
    imported = set()
    used = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            imported |= {a.name for a in n.names}
        elif isinstance(n, ast.ImportFrom):
            base = n.module or ""
            imported |= {base} | {f"{base}.{a.name}" for a in n.names}
        elif isinstance(n, ast.Attribute):
            used.add(n.attr)
        elif isinstance(n, ast.Name):
            used.add(n.id)
        elif isinstance(n, ast.alias):
            used.add(n.name)
    forbidden_imports = ("engine.alpaca_adapter", "engine.broker", "engine.ledger_branch", "daytrade_order",
                         "daytrade_flatten", "daytrade_ledger", "alpaca.trading")
    assert [m for m in imported if any(m == f or m.startswith(f + ".") for f in forbidden_imports)] == []
    order_names = {"submit", "submit_bracket", "submit_order", "sell_by_prefix", "cancel_by_id", "cancel_stale",
                   "cancel_order_by_id", "cancel_orders", "close_position", "close_all_positions",
                   "replace_order_by_id", "refresh_pending", "AlpacaPaperBroker", "BracketOrder", "TradingClient",
                   "MarketOrderRequest", "LimitOrderRequest", "StopOrderRequest", "OrderRequest", "place_order",
                   "write_head", "_write_head"}
    assert used & order_names == set()
    ledger_writes = [n.lineno for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                     and n.func.attr == "append" and "led" in ast.unparse(n.func.value).lower()]
    assert ledger_writes == []                            # no record is appended to anything ledger-like
    assert "paper=" not in (ROOT / "scripts" / "daytrade_analytics.py").read_text(encoding="utf-8")


def test_importing_and_running_it_never_puts_alpaca_py_in_sys_modules(world):
    code = ("import sys; sys.path.insert(0, 'scripts'); import daytrade_analytics; "
            "assert 'alpaca' not in sys.modules")
    r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    world.run()
    assert not [m for m in sys.modules if m == "alpaca" or m.startswith("alpaca.")]


def test_the_injected_bars_are_the_only_market_data_asked_for(world):
    world.run()
    assert {c[0] for c in world.bars.calls} == {"SPY", "AAA", "BBB", "CCC"}
    assert len(world.bars.calls) == 4                                      # one request a symbol


# ---- errors never stop a session or touch the ledger --------------------------------------------------------------------------

def test_an_unverified_ledger_gives_an_error_line_and_exit_one_and_no_file(tmp_path):
    w = World(tmp_path)
    lines = Path(w.ledger).read_text().splitlines()
    lines[1] = lines[1].replace("AAA", "ZZZ")
    Path(w.ledger).write_text("\n".join(lines) + "\n")
    before = Path(w.ledger).read_bytes()
    code, res = w.run()
    assert code == 1 and res["error"] == "ledger_unverified" and res["ok"] is False
    assert not w.out.exists() and Path(w.ledger).read_bytes() == before


def test_a_missing_ledger_is_a_day_with_no_trades(tmp_path):
    w = World(tmp_path, records=[])
    Path(w.ledger).unlink()
    Path(w.ledger + ".head").unlink(missing_ok=True)
    code, res = w.run()
    assert code == 0 and res["trades"] == 0 and w.rec()["trades"] == []


def test_a_usage_error_a_future_date_and_a_sealed_date_exit_two_with_one_json_line(world):
    for extra in (["--bogus"], ):
        buf = io.StringIO()
        assert cli.main(["--ledger", world.ledger, *extra], env={}, out=buf, deps=cli.Deps(now=lambda: NOW,
                                                                                      bars=world.bars)) == 2
        assert "error" in json.loads(buf.getvalue())
    assert world.run(date="not-a-date")[0] == 2
    assert world.run(date="2026-12-11")[0] == 2                              # after NOW
    for sealed in ("2024-12-03", "2025-06-15", "2026-12-02"):
        code, res = world.run(date=sealed)
        assert code == 2 and "sealed" in res["error"]
    assert world.bars.calls == [] and not world.out.exists()                # nothing read, nothing written


def test_an_unexpected_error_is_named_by_type_only(world):
    deps = cli.Deps(now=lambda: NOW, bars=world.bars, config_path=world.tmp / "nope.yaml")
    buf = io.StringIO()
    code = cli.main(["--ledger", world.ledger, "--out-dir", str(world.out), "--date", DAY], env={}, out=buf, deps=deps)
    assert code == 1 and json.loads(buf.getvalue())["error"] == "config_unreadable"


def test_main_is_wrapped_by_the_call_log_and_logs_one_line(world, monkeypatch):
    from engine.daytrade import calllog
    monkeypatch.setattr(calllog, "CALLS_DIR", world.tmp / "calls")
    assert cli.main.__calllog__ == "daytrade_analytics" and hasattr(cli.main, "__wrapped__")
    world.run()
    lines = [json.loads(x) for f in (world.tmp / "calls").glob("*.jsonl") for x in f.read_text().splitlines()]
    assert len(lines) == 1 and lines[0]["command"] == "daytrade_analytics" and lines[0]["outcome"] == "written"
    shapes.validate("call", lines[0])


# ---- A9: the passed-over candidates, marked hypothetical ----------------------------------------------------------------

def cand(sym, outcome, seen="2026-12-10T15:00:00Z", reason=None, code=None):
    rec = {"symbol": sym, "seen_utc": seen, "scan_rank": None, "outcome": outcome, "reason": reason,
           "refusal_code": code}
    return {"kind": "candidate", "record": shapes.validate("candidate", rec)}


def helper_line(sym):
    return {"kind": "helper", "record": shapes.validate("helper", {
        "symbol": sym, "verdict": "no_go", "model": "model-x", "seconds": 3.0, "reread_agreed": None})}


def write_candidates(w, lines, raw=()):
    d = w.out / "candidates"
    d.mkdir(parents=True, exist_ok=True)
    text = "".join(json.dumps(x, sort_keys=True) + "\n" for x in lines) + "".join(r + "\n" for r in raw)
    (d / f"{DAY}.jsonl").write_text(text, encoding="utf-8")


def passed_table():
    t = fake_bars_table()
    # Winter: 09:30 New York is 14:30Z. The opening range is 14:30 to 14:45Z.
    t["DDD"] = [bar("14:30", 10.0, 10.4, 9.6, 10.0), bar("15:00", 10.5, 10.6, 10.4, 10.5), bar("15:10", 10.5, 11.6, 10.5, 11.0)]
    t["EEE"] = [bar("14:30", 20.0, 20.4, 19.6, 20.0), bar("16:00", 20.5, 20.6, 20.4, 20.5), bar("16:05", 20.5, 20.5, 19.9, 20.0)]
    t["GGG"] = [bar("14:30", 30.0, 30.4, 27.6, 30.0), bar("15:00", 30.0, 30.2, 29.9, 30.1), bar("20:40", 30.1, 30.6, 30.0, 30.5)]
    return t


def passed_lines():
    return [cand("DDD", "skipped", reason="no_setup"), cand("EEE", "refused", code="quote_stale"),
            cand("GGG", "skipped", reason="time"), cand("AAA", "taken", seen="2026-12-10T14:40:00Z"),
            cand("FFF", "skipped", reason="spread"), helper_line("DDD")]


@pytest.fixture
def pworld(tmp_path):
    w = World(tmp_path, bars=Bars(passed_table()))
    write_candidates(w, passed_lines())
    return w


def test_a9_each_skipped_or_refused_candidate_gets_a_record_marked_hypothetical(pworld):
    code, res = pworld.run()
    assert code == 0 and res["passed_over"] == 4
    rows = pworld.rec()["passed_over"]
    assert [r["symbol"] for r in rows] == ["DDD", "EEE", "GGG", "FFF"]
    for r in rows:
        assert r["hypothetical"] is True and shapes.validate("passed_over", r) == r
    by = {r["symbol"]: r for r in rows}
    # DDD: range 9.60 to 10.40, stop 10.00; entry 10.50 (the 15:00 open), risk 0.50, target 11.50 hit at 15:10
    assert by["DDD"]["exit_kind"] == "target" and by["DDD"]["result_r"] == 2.0 and by["DDD"]["result_pct"] == 9.5238
    # EEE: stop 20.00, entry 20.50, stopped out at 16:05
    assert by["EEE"]["exit_kind"] == "stop" and by["EEE"]["result_r"] == -1.0 and by["EEE"]["result_pct"] == -2.439
    # GGG: stop 29.00, entry 30.00, target 32.00 never touched, flattened at the last close 30.50
    assert by["GGG"]["exit_kind"] == "flatten" and by["GGG"]["result_r"] == 0.5 and by["GGG"]["result_pct"] == 1.6667


def test_a9_a_taken_candidate_is_not_in_the_block_and_a_helper_line_is_not_a_candidate(pworld):
    pworld.run()
    assert "AAA" not in [r["symbol"] for r in pworld.rec()["passed_over"]]
    assert [r["symbol"] for r in pworld.rec()["passed_over"]].count("DDD") == 1


def test_a9_nothing_in_the_day_or_the_trades_or_the_pot_changes_with_the_candidates_file(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    a = World(tmp_path / "a", bars=Bars(passed_table()))
    b = World(tmp_path / "b", bars=Bars(passed_table()))
    write_candidates(b, passed_lines())
    assert a.run()[0] == 0 and b.run()[0] == 0
    ra, rb = a.rec(), b.rec()
    assert ra["passed_over"] == [] and len(rb["passed_over"]) == 4
    for key in ("schema", "date", "paper_only", "trades", "day"):
        assert json.dumps(ra[key], sort_keys=True) == json.dumps(rb[key], sort_keys=True)
    assert rb["day"]["trades"] == len(rb["trades"]) == 3 and rb["day"]["pot_return_pct"] == 0.9
    assert "passed_over" not in rb["day"] and all("passed_over" not in t for t in rb["trades"])


def test_a9_no_candidates_file_is_an_empty_block_and_a_line_in_missing(world):
    assert world.run()[0] == 0
    rec = world.rec()
    assert rec["passed_over"] == []
    assert {"where": "passed_over", "field": "passed_over", "why": "no candidates file for the day"} in rec["missing"]


def test_a9_no_bars_for_a_symbol_is_null_with_a_why_never_a_guess(pworld):
    pworld.run()
    rec = pworld.rec()
    f = {r["symbol"]: r for r in rec["passed_over"]}["FFF"]
    assert f["result_r"] is None and f["result_pct"] is None and f["hypothetical"] is True
    why = {(m["where"], m["field"]): m["why"] for m in rec["missing"]}
    assert why[("passed_over FFF", "result_r")] and why[("passed_over FFF", "result_pct")]


def test_a9_a_failing_bars_request_names_only_its_type(tmp_path):
    w = World(tmp_path, bars=Bars(passed_table(), boom=("DDD",)))
    write_candidates(w, passed_lines())
    assert w.run()[0] == 0
    rec = w.rec()
    d = {r["symbol"]: r for r in rec["passed_over"]}["DDD"]
    assert d["result_r"] is None
    assert {"where": "passed_over DDD", "field": "result_r",
            "why": "the bars could not be read (ConnectionError)"} in rec["missing"]
    assert "secret-looking" not in w.path.read_text(encoding="utf-8")


def test_a9_a_bad_line_is_left_out_with_a_why_and_the_rest_still_count(tmp_path):
    w = World(tmp_path, bars=Bars(passed_table()))
    write_candidates(w, [cand("DDD", "skipped", reason="time")], raw=["not json", json.dumps(
        {"kind": "candidate", "record": {"symbol": "EEE"}})])
    assert w.run()[0] == 0
    rec = w.rec()
    assert [r["symbol"] for r in rec["passed_over"]] == ["DDD"]
    assert {"where": "candidates line 2", "field": "passed_over", "why": "the line is not a valid candidate record"} in rec["missing"]
    assert any(m["where"] == "candidates line 3" for m in rec["missing"])


def test_a9_a_stop_not_below_the_entry_gives_null_not_a_trade(tmp_path):
    t = passed_table()
    t["DDD"] = [bar("14:30", 10.0, 10.4, 9.6, 10.0), bar("15:00", 9.9, 10.0, 9.8, 9.9)]    # entry 9.90 is under the stop 10.00
    w = World(tmp_path, bars=Bars(t))
    write_candidates(w, [cand("DDD", "skipped", reason="time")])
    assert w.run()[0] == 0
    (r,) = w.rec()["passed_over"]
    assert r["result_r"] is None and r["hypothetical"] is True


def test_a9_the_block_is_the_same_bytes_on_a_second_run(pworld):
    pworld.run()
    first = pworld.path.read_bytes()
    pworld.run(now=datetime(2026, 12, 12, 3, 0, tzinfo=UTC))
    assert pworld.path.read_bytes() == first


def test_a9_the_candidates_file_is_read_only_and_nothing_is_written_outside_the_results_folder(pworld, monkeypatch):
    from engine.daytrade import calllog
    cfile = pworld.out / "candidates" / f"{DAY}.jsonl"
    before, mtime = cfile.read_bytes(), cfile.stat().st_mtime_ns
    monkeypatch.setattr(calllog, "CALLS_DIR", pworld.tmp / "calls")
    rec = Recorder(monkeypatch)
    code, _ = pworld.run()
    monkeypatch.undo()
    assert code == 0 and cfile.read_bytes() == before and cfile.stat().st_mtime_ns == mtime
    assert not [p for p in rec.paths if p.is_relative_to(ROOT)]
    assert [p for p in rec.paths if p == cfile or p.is_relative_to(pworld.out / "candidates")] == []
    assert sorted(x.name for x in pworld.out.rglob("*.json")) == [f"{DAY}.json"]


def test_a9_only_the_passed_over_symbols_are_asked_for_beyond_the_day(pworld):
    pworld.run()
    asked = {c[0] for c in pworld.bars.calls}
    assert {"DDD", "EEE", "GGG", "FFF"} <= asked and "SPY" in asked


# ---- skip-fields: a passed-over record says what its candidate line said --------------------------------------------------------

SKIPFIELDS_OLD_KEYS = {"symbol", "hypothetical", "exit_kind", "result_r", "result_pct"}
SKIPFIELDS_NEW_KEYS = {"outcome", "reason", "refusal_code", "seen_utc"}


def test_skipfields_each_record_carries_the_four_fields_of_its_candidate_line(pworld):
    pworld.run()
    by = {r["symbol"]: r for r in pworld.rec()["passed_over"]}
    for r in by.values():
        assert set(r) == SKIPFIELDS_OLD_KEYS | SKIPFIELDS_NEW_KEYS
    pick = lambda r: {k: r[k] for k in SKIPFIELDS_NEW_KEYS}
    seen = "2026-12-10T15:00:00Z"
    assert pick(by["DDD"]) == {"outcome": "skipped", "reason": "no_setup", "refusal_code": None, "seen_utc": seen}
    assert pick(by["EEE"]) == {"outcome": "refused", "reason": None, "refusal_code": "quote_stale", "seen_utc": seen}
    assert pick(by["FFF"]) == {"outcome": "skipped", "reason": "spread", "refusal_code": None, "seen_utc": seen}
    assert by["FFF"]["result_r"] is None                                   # a null result still says why it was passed over


def test_skipfields_the_figures_are_what_they_were_without_the_fields(pworld):
    pworld.run()
    by = {r["symbol"]: {k: v for k, v in r.items() if k in SKIPFIELDS_OLD_KEYS} for r in pworld.rec()["passed_over"]}
    assert by["DDD"] == {"symbol": "DDD", "hypothetical": True, "exit_kind": "target", "result_r": 2.0, "result_pct": 9.5238}
    assert by["EEE"] == {"symbol": "EEE", "hypothetical": True, "exit_kind": "stop", "result_r": -1.0, "result_pct": -2.439}
    assert by["GGG"] == {"symbol": "GGG", "hypothetical": True, "exit_kind": "flatten", "result_r": 0.5, "result_pct": 1.6667}
    assert by["FFF"] == {"symbol": "FFF", "hypothetical": True, "exit_kind": "other", "result_r": None, "result_pct": None}
    for r in by.values():
        assert shapes.validate("passed_over", r) == r                      # the old shape of a record still validates

"""Spec 40, chunk 40.7 (A11): each crypto trade's analytics after the day, from a fixture ledger and fixture bars.

Fakes only: no network, no keys, no broker. The ledger is hand-chained in the records the crypto order script and the
adapter write (the same shapes tests/test_crypto_trade_report.py uses), with the quote the order script records at the
decision. Nothing is sent anywhere.
"""
import builtins
import io
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from engine import analytics_shapes as shapes  # noqa: E402
from engine import ledger as ledger_mod  # noqa: E402
from engine.cryptotrade import config as cconfig  # noqa: E402
from engine.cryptotrade import report  # noqa: E402
import crypto_analytics as cli  # noqa: E402

UTC = timezone.utc
CFG = cconfig.load()
B = CFG.broker
DAY = "2026-12-11"                                  # after the sealed window
NOW = datetime(2026, 12, 11, 23, 58, tzinfo=UTC)
KEEP = (1 - CFG.fee_taker_bps / 10000) ** 2


def at(hhmm, sec="00", day=DAY):
    return f"{day}T{hhmm}:{sec}+00:00"


def rec(ts, kind, **p):
    p.setdefault("broker", B)
    if kind in ("stop_placed", "stop_cancelled", "target_sell", "flatten_run", "dry_run"):
        p, kind = {"msg": kind, **p}, "note"
    return (ts, kind, p)


def decision(ts, coid, sym, qty, entry, stop, target, written, quote_time, bid, ask):
    return rec(ts, "decision", client_order_id=coid, qty=qty,
               decision={"symbol": sym, "entry": entry, "stop": stop, "target": target, "reason": "x",
                         "written_at": written, "inputs": []},
               quote={"bid": bid, "ask": ask, "time": quote_time})


def order(ts, coid, sym, side, qty, **kw):
    return rec(ts, "order", client_order_id=coid, symbol=sym, side=side, qty=qty, est_price=1, **kw)


def fill(ts, coid, sym, side, qty, price, **kw):
    return rec(ts, "fill", client_order_id=coid, symbol=sym, side=side, qty=qty, price=price, **kw)


def write_ledger(path, recs, head=True):
    prev, lines = ledger_mod.GENESIS, []
    for i, (ts, kind, payload) in enumerate(recs, 1):
        r = {"seq": i, "ts_utc": ts, "kind": kind, "payload": payload, "prev_hash": prev}
        r["hash"] = ledger_mod._hash(r)
        prev = r["hash"]
        lines.append(ledger_mod._canonical(r))
    Path(path).write_text("".join(x + "\n" for x in lines), encoding="utf-8")
    if head and lines:
        ledger_mod._write_head(str(path), len(lines), prev)
    return str(path)


HELD_A = "0.01995"                                   # 0.02 BTC bought less the 0.25% fee in the coin
HELD_B = "0.9975"
HELD_C = "9.975"


def day_records():
    return [
        # A: BTC bought at 50000, resting stop 49000, stopped out at 15:00
        decision(at("13:30"), "cdt-A", "BTC/USD", "0.02", 50000, 49000, 52000, at("13:29", "50"), at("13:29", "58"),
                 "49990", "50000"),
        order(at("13:30", "01"), "cdt-A", "BTC/USD", "buy", "0.02", stop_price="49000", target_price="52000"),
        fill(at("13:30", "03"), "cdt-A", "BTC/USD", "buy", "0.02", "50000"),
        rec(at("13:30", "04"), "stop_placed", client_order_id="cdt-A-stop", symbol="BTC/USD", stop_price="49000",
            order_id="oA"),
        fill(at("15:00"), "cdt-A-stop", "BTC/USD", "sell", HELD_A, "49000"),
        # B: ETH bought at 3000, target sold at 3200
        decision(at("16:00"), "cdt-B", "ETH/USD", "1", 3000, 2900, 3200, at("15:59", "30"), at("15:59", "55"),
                 "2999", "3000"),
        order(at("16:00", "01"), "cdt-B", "ETH/USD", "buy", "1", stop_price="2900", target_price="3200"),
        fill(at("16:00", "02"), "cdt-B", "ETH/USD", "buy", "1", "3000"),
        rec(at("16:00", "03"), "stop_placed", client_order_id="cdt-B-stop", symbol="ETH/USD", stop_price="2900",
            order_id="oB"),
        rec(at("17:00"), "stop_cancelled", symbol="ETH/USD", order_id="oB"),
        rec(at("17:00", "01"), "target_sell", symbol="ETH/USD", client_order_id="cdt-B-t"),
        order(at("17:00", "02"), "cdt-B-t", "ETH/USD", "sell", HELD_B),
        fill(at("17:00", "03"), "cdt-B-t", "ETH/USD", "sell", HELD_B, "3200"),
        # C: SOL bought at 100, flattened after the session
        decision(at("20:00"), "cdt-C", "SOL/USD", "10", 100, 95, 110, at("19:59", "40"), at("19:59", "50"),
                 "99.9", "100"),
        order(at("20:00", "01"), "cdt-C", "SOL/USD", "buy", "10", stop_price="95", target_price="110"),
        fill(at("20:00", "02"), "cdt-C", "SOL/USD", "buy", "10", "100"),
        order(at("23:56"), "cdt-C-flat", "SOL/USD", "sell", HELD_C),
        fill(at("23:56", "05"), "cdt-C-flat", "SOL/USD", "sell", HELD_C, "101"),
        # the stock pot's record is not this pot's
        ("2026-12-11T14:00:00+00:00", "fill", {"broker": "alpaca_paper_dt", "client_order_id": "dt-1", "symbol": "SPY",
                                               "side": "buy", "qty": 1, "price": 5}),
    ]


def bar(hhmm, o, h, l, c, day=DAY):
    return {"time": f"{day}T{hhmm}:00Z", "open": o, "high": h, "low": l, "close": c}


def bars_table():
    return {
        "BTC/USD": [bar("12:59", 40000, 60000, 30000, 45000),                         # before the session window
                    bar("13:00", 50000, 50100, 49900, 50050),
                    bar("13:29", 100, 99999, 1, 100),                                  # before the fill: must not count
                    bar("13:30", 50000, 50500, 49900, 50400), bar("14:00", 50400, 51000, 49500, 50000),
                    bar("15:00", 49100, 49200, 48900, 49000),
                    bar("15:01", 49000, 60000, 10000, 49000),                          # after the exit: must not count
                    bar("20:59", 50500, 50900, 50400, 51000),                          # the last bar of the window
                    bar("21:00", 51000, 90000, 51000, 90000)],                         # at the window end: outside
        "ETH/USD": [bar("16:00", 3000, 3100, 2950, 3050), bar("16:30", 3050, 3250, 3000, 3200),
                    bar("17:00", 3200, 3300, 3190, 3250)],
        "SOL/USD": [bar("20:00", 100, 104, 99, 102), bar("22:00", 102, 108, 98, 100), bar("23:55", 101, 105, 100, 104)],
        # passed over: ADA was seen at 14:10, XRP at 18:30
        "ADA/USD": [bar("13:10", 0.55, 0.60, 0.50, 0.55), bar("14:00", 0.52, 0.53, 0.51, 0.52),
                    bar("14:10", 0.52, 0.53, 0.51, 0.52), bar("14:20", 0.52, 0.60, 0.49, 0.50)],   # one bar touches both
        "XRP/USD": [bar("17:30", 1.0, 1.02, 0.98, 1.0), bar("18:00", 1.0, 1.01, 0.99, 1.0),
                    bar("18:30", 1.0, 1.01, 0.995, 1.0), bar("19:00", 1.0, 1.05, 0.995, 1.04),
                    bar("19:30", 1.04, 1.5, 0.5, 1.2)],                                 # after the target: must not count
    }


class Bars:
    def __init__(self, table=None, boom=()):
        self.table = bars_table() if table is None else table
        self.boom, self.calls = set(boom), []

    def __call__(self, symbol, start, end):
        self.calls.append((symbol, start, end))
        if symbol in self.boom:
            raise ConnectionError("secret-looking text that must not reach the file")
        return list(self.table.get(symbol, []))


def cand(sym, outcome, seen, rank=None, reason=None, code=None):
    return {"kind": "candidate", "record": {"symbol": sym, "seen_utc": seen, "scan_rank": rank, "outcome": outcome,
                                            "reason": reason, "refusal_code": code}}


def candidate_lines():
    return [cand("BTC/USD", "taken", f"{DAY}T13:25:00Z", 1),
            cand("ADA/USD", "skipped", f"{DAY}T14:10:00Z", 3, reason="no_setup"),
            cand("XRP/USD", "refused", f"{DAY}T18:30:00Z", 2, code="price_moved"),
            cand("DOGE/USD", "skipped", f"{DAY}T21:30:00Z", 5, reason="time"),          # seen after the entry window
            cand("LTC/USD", "skipped", f"{DAY}T15:00:00Z", 6, reason="spread"),         # no bars at all
            {"kind": "helper", "record": {"symbol": "ADA/USD", "verdict": "no_go", "model": "m", "seconds": 3.0,
                                          "reread_agreed": None}}]


class World:
    def __init__(self, tmp_path, records=None, bars=None, candidates=True):
        self.tmp = tmp_path
        self.ledger = write_ledger(tmp_path / "c.jsonl", records if records is not None else day_records())
        self.out = tmp_path / "res"
        self.bars = bars or Bars()
        if candidates:
            d = self.out / "candidates"
            d.mkdir(parents=True)
            (d / f"{DAY}.jsonl").write_text("".join(json.dumps(x) + "\n" for x in candidate_lines()), encoding="utf-8")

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


# ---- A11: each trade's figures ---------------------------------------------------------------------------------------

def test_one_validated_trade_record_per_round_trip_in_the_files_shape(world):
    code, res = world.run()
    assert code == 0 and res["outcome"] == "written" and res["trades"] == 3 and res["passed_over"] == 4
    rec = world.rec()
    assert [t["symbol"] for t in rec["trades"]] == ["BTC/USD", "ETH/USD", "SOL/USD"]
    for t in rec["trades"]:
        assert shapes.validate("trade", t) == t
    shapes.validate("day", rec["day"])
    for p in rec["passed_over"]:
        shapes.validate("passed_over", p)
    assert set(rec) == {"schema", "date", "paper_only", "trades", "day", "passed_over", "departures", "sold_early", "estimates", "shadow", "missing", "fees", "notes"}
    assert rec["paper_only"] is True and rec["date"] == DAY


def test_time_in_trade_exit_kind_and_the_two_delays(world):
    world.run()
    t = by_symbol(world.rec())
    assert t["BTC/USD"]["seconds_in_trade"] == 5397.0 and t["BTC/USD"]["exit_kind"] == "stop"       # 13:30:03 to 15:00:00
    assert t["ETH/USD"]["seconds_in_trade"] == 3601.0 and t["ETH/USD"]["exit_kind"] == "target"     # 16:00:02 to 17:00:03
    assert t["SOL/USD"]["exit_kind"] == "flatten" and t["SOL/USD"]["seconds_in_trade"] == 14163.0   # 20:00:02 to 23:56:05
    assert t["BTC/USD"]["decision_to_order_seconds"] == 11.0                                       # written_at 13:29:50, order 13:30:01
    assert t["BTC/USD"]["order_to_fill_seconds"] == 2.0                                            # order 13:30:01, fill 13:30:03


def test_quote_age_and_spread_come_from_the_recorded_quote(world):
    world.run()
    a = by_symbol(world.rec())["BTC/USD"]
    assert a["quote_age_seconds"] == 2.0 and a["spread_at_entry"] == 10.0            # decision 13:30:00, quote 13:29:58


def test_excursions_in_r_use_only_the_bars_between_entry_and_exit(world):
    world.run()
    t = by_symbol(world.rec())
    # BTC: entry 50000, stop 49000 (R = 1000); high 51000, low 48900 from 13:30 to 15:00 (the 13:29 and 15:01 bars are out)
    assert t["BTC/USD"]["mfe_r"] == 1.0 and t["BTC/USD"]["mae_r"] == -1.1
    # ETH: entry 3000, stop 2900 (R = 100); high 3300 at 17:00 (the exit minute counts), low 2950
    assert t["ETH/USD"]["mfe_r"] == 3.0 and t["ETH/USD"]["mae_r"] == -0.5
    # SOL: entry 100, stop 95 (R = 5); high 108, low 98, 20:00 to 23:56
    assert t["SOL/USD"]["mfe_r"] == 1.6 and t["SOL/USD"]["mae_r"] == -0.4


def test_an_open_trade_is_marked_open_and_its_time_is_null_with_a_why(tmp_path):
    recs = [r for r in day_records() if "cdt-C-flat" not in json.dumps(r[2])]
    w = World(tmp_path, records=recs)
    assert w.run()[0] == 0
    rec = w.rec()
    sol = by_symbol(rec)["SOL/USD"]
    assert sol["exit_kind"] == "open" and sol["seconds_in_trade"] is None
    assert {"where": "trade cdt-C", "field": "seconds_in_trade",
            "why": "the position is not closed in the ledger"} in rec["missing"]
    assert sol["mfe_r"] == 1.6 and sol["mae_r"] == -0.4                  # still measured, to the end of the UTC day


def test_a_figure_with_no_source_is_null_with_a_why_never_a_guess(tmp_path):
    recs = [(ts, k, {x: y for x, y in p.items() if x != "quote"}) for ts, k, p in day_records()]
    w = World(tmp_path, records=recs, bars=Bars(boom=("ETH/USD",)))
    assert w.run()[0] == 0
    rec = w.rec()
    t = by_symbol(rec)
    assert t["BTC/USD"]["quote_age_seconds"] is None and t["BTC/USD"]["spread_at_entry"] is None
    assert t["ETH/USD"]["mfe_r"] is None and t["ETH/USD"]["mae_r"] is None and t["BTC/USD"]["mfe_r"] == 1.0
    why = {(m["where"], m["field"]): m["why"] for m in rec["missing"]}
    assert why[("trade cdt-B", "mfe_r")] == "the bars could not be read (ConnectionError)"
    assert why[("trade cdt-A", "quote_age_seconds")]
    assert "secret-looking" not in w.path.read_text(encoding="utf-8")        # a client's text never reaches the file


def test_a_fill_time_from_the_broker_is_used_when_the_record_has_one(tmp_path):
    recs = day_records()
    recs[2] = fill(at("13:30", "03"), "cdt-A", "BTC/USD", "buy", "0.02", "50000", filled_at=at("13:30", "02"))
    w = World(tmp_path, records=recs)
    w.run()
    t = by_symbol(w.rec())["BTC/USD"]
    assert t["order_to_fill_seconds"] == 1.0 and t["seconds_in_trade"] == 5398.0


# ---- the day: BTC beside the pot ----------------------------------------------------------------------------------------

def test_the_day_holds_the_session_window_from_the_config_btc_and_the_pots_own_figure(world):
    world.run()
    day = world.rec()["day"]
    assert day["window_start_utc"] == f"{DAY}T13:00:00Z" and day["window_end_utc"] == f"{DAY}T21:00:00Z"
    assert CFG.session_start.strftime("%H:%M") == "13:00" and CFG.session_end.strftime("%H:%M") == "21:00"
    # BTC/USD: open of the 13:00 bar (50000) to the close of the 20:59 bar (51000); 12:59 and 21:00 are outside
    assert day["benchmark_symbol"] == "BTC/USD" and day["benchmark_return_pct"] == 2.0
    assert day["trades"] == 3 and day["date"] == DAY
    # the pot's figure is the report's own realized profit and loss of the day over the pot, with no second reckoning
    mine = report.build_report(list(ledger_mod.Ledger(world.ledger)), CFG, datetime.fromisoformat(DAY).date(), {}, {}, {},
                               None)
    assert day["pot_return_pct"] == round(mine["pot"]["realized_today"] / CFG.pot_usd * 100, 6)


def test_btc_missing_is_null_with_a_why_and_the_pot_figure_stays(tmp_path):
    w = World(tmp_path, bars=Bars(table={}))
    assert w.run()[0] == 0
    rec = w.rec()
    assert rec["day"]["benchmark_return_pct"] is None and rec["day"]["pot_return_pct"] is not None
    assert any(m["where"] == "day" and m["field"] == "benchmark_return_pct" and m["why"] for m in rec["missing"])


def test_the_figures_agree_with_the_day_report_for_the_same_day(world):
    world.run()
    mine = world.rec()
    theirs = report.build_report(list(ledger_mod.Ledger(world.ledger)), CFG, datetime.fromisoformat(DAY).date(), {}, {}, {},
                                 None)
    assert len(mine["trades"]) == len(theirs["trades"])
    assert [t["client_order_id"] for t in mine["trades"]] == [t["client_order_id"] for t in theirs["trades"]]
    want = {"target": "target", "stop": "stop", "flatten": "flatten", "manual": "other", "open": "open"}
    assert [t["exit_kind"] for t in mine["trades"]] == [want[t["outcome"]] for t in theirs["trades"]]
    assert mine["fees"] == {"usd": theirs["fees"]["usd"], "taker_bps": CFG.fee_taker_bps}      # fees noted beside the shapes


def test_only_trades_entered_on_the_day_are_the_days_trades(tmp_path):
    recs = day_records() + [order("2026-12-12T00:00:01+00:00", "cdt-D", "BTC/USD", "buy", "0.01", stop_price="49000"),
                            fill("2026-12-12T00:00:02+00:00", "cdt-D", "BTC/USD", "buy", "0.01", "50000")]
    w = World(tmp_path, records=recs)
    w.run()
    assert [t["client_order_id"] for t in w.rec()["trades"]] == ["cdt-A", "cdt-B", "cdt-C"]


# ---- passed over: hypothetical, marked, and in nothing else ------------------------------------------------------------

def test_passed_over_candidates_get_a_hypothetical_result_marked_so(world):
    world.run()
    rec = world.rec()
    po = {p["symbol"]: p for p in rec["passed_over"]}
    assert set(po) == {"ADA/USD", "XRP/USD", "DOGE/USD", "LTC/USD"}           # the taken coin is not in it
    assert all(p["hypothetical"] is True for p in rec["passed_over"])
    # XRP seen 18:30: entry 1.00 (open of the 18:30 bar), stop 0.98 (low of 17:30 to 18:29), target 1.04: hit at 19:00
    x = po["XRP/USD"]
    pnl = KEEP * 1.04 - 1.0
    assert x["exit_kind"] == "target" and x["result_r"] == round(pnl / 0.02, 4) and x["result_pct"] == round(pnl * 100, 4)
    # ADA seen 14:10: entry 0.52, stop 0.50 (low of 13:10 to 14:09), target 0.56; one bar touches both: the stop wins
    a = po["ADA/USD"]
    assert a["exit_kind"] == "stop" and a["result_r"] == round((KEEP * 0.50 - 0.52) / 0.02, 4)
    for sym in ("DOGE/USD", "LTC/USD"):                                    # no entry, no bars: null with a why
        assert po[sym]["result_r"] is None and po[sym]["result_pct"] is None and po[sym]["exit_kind"] == "other"
    why = {m["where"]: m["why"] for m in rec["missing"] if m["field"] == "result_r"}
    assert "outside the entry window" in why["passed_over DOGE/USD"]
    assert "no bar of the coin in the hour" in why["passed_over LTC/USD"]


def test_passed_over_changes_nothing_else_in_the_file(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    a, b = World(tmp_path / "a"), World(tmp_path / "b", candidates=False)
    a.run()
    b.run()
    ra, rb = a.rec(), b.rec()
    assert rb["passed_over"] == [] and len(ra["passed_over"]) == 4
    for key in ("trades", "day", "fees", "date", "schema"):
        assert ra[key] == rb[key]
    assert {"where": "passed_over", "field": "passed_over", "why": "no candidates file for the day"} in rb["missing"]


# ---- read only, own folder, same bytes -----------------------------------------------------------------------------------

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

        def rec_(p):
            if isinstance(p, (str, bytes, os.PathLike)):
                self.paths.append(Path(os.fsdecode(os.path.abspath(p))))

        def open_(file, mode="r", *a, **k):
            if any(c in str(mode) for c in "wax+"):
                rec_(file)
            return real_open(file, mode, *a, **k)
        monkeypatch.setattr(builtins, "open", open_)
        for mod, names in ((os, ("replace", "rename", "remove", "unlink", "mkdir", "makedirs", "rmdir")),
                           (Path, ("write_text", "write_bytes", "mkdir", "touch", "unlink", "rename", "replace"))):
            for name in names:
                monkeypatch.setattr(mod, name, self._wrap(getattr(mod, name), rec_))

    @staticmethod
    def _wrap(fn, rec_):
        def wrapped(*a, **k):
            if a:
                rec_(a[0])
            if fn.__name__ in ("replace", "rename") and len(a) > 1:
                rec_(a[1])
            return fn(*a, **k)
        return wrapped


def test_it_writes_only_inside_the_results_folders_analytics_subfolder(world, monkeypatch):
    from engine.cryptotrade import calllog
    monkeypatch.setattr(calllog, "CALLS_DIR", world.tmp / "calls")
    rec = Recorder(monkeypatch)
    code, _ = world.run()
    monkeypatch.undo()
    assert code == 0 and rec.paths
    allowed = (world.out / "analytics", world.tmp / "calls")
    outside = [str(p) for p in rec.paths if p != world.out and not any(p == a or p.is_relative_to(a) for a in allowed)]
    assert outside == []
    assert not [p for p in rec.paths if p.is_relative_to(ROOT)]
    assert sorted(x.name for x in (world.out / "analytics").iterdir()) == [f"{DAY}.json"]


def test_the_script_names_no_stock_track_module_and_builds_no_broker():
    src = (ROOT / "scripts" / "crypto_analytics.py").read_text(encoding="utf-8")
    assert "engine.daytrade" not in src and "daytrade_" not in src
    for bad in ("submit_", "AlpacaPaperBroker", "alpaca_adapter", "envkeys", "TradingClient", "paper=False"):
        assert bad not in src, bad


# ---- refusals and failures -------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("day", ["2024-12-03", "2025-06-01", "2026-12-02"])
def test_a_date_inside_the_sealed_window_is_refused_before_anything_is_read_or_written(tmp_path, day):
    w = World(tmp_path)
    code, res = w.run(date=day)
    assert code == 2 and "sealed" in res["error"] and w.bars.calls == []
    assert not (w.out / "analytics").exists()


def test_the_day_after_the_sealed_window_is_allowed(tmp_path):
    w = World(tmp_path)
    assert w.run(date="2026-12-03")[0] == 0


@pytest.mark.parametrize("args", [["--date", "tomorrow"], ["--date", "2027-01-01"], ["--bogus"]])
def test_usage_errors_exit_2(tmp_path, args):
    w = World(tmp_path)
    buf = io.StringIO()
    code = cli.main(["--ledger", w.ledger, "--out-dir", str(w.out), *args], env={}, out=buf,
                    deps=cli.Deps(now=lambda: NOW, bars=w.bars))
    assert code == 2 and "usage" in json.loads(buf.getvalue())["error"]


def test_an_unverified_ledger_exits_1_and_writes_nothing(tmp_path):
    w = World(tmp_path)
    p = Path(w.ledger)
    p.write_text(p.read_text(encoding="utf-8").replace('"qty":"0.02"', '"qty":"0.03"', 1), encoding="utf-8")
    code, res = w.run()
    assert code == 1 and res["error"] in ("ledger_unverified", "ledger_unreadable")
    assert not (w.out / "analytics").exists()


def test_an_unreadable_config_exits_1(tmp_path):
    w = World(tmp_path)
    buf = io.StringIO()
    code = cli.main(["--ledger", w.ledger, "--out-dir", str(w.out), "--date", DAY], env={}, out=buf,
                    deps=cli.Deps(now=lambda: NOW, bars=w.bars, config_path=tmp_path / "missing.yaml"))
    assert code == 1 and json.loads(buf.getvalue())["error"] == "config_unreadable"
    assert not (w.out / "analytics").exists()


def test_a_day_with_no_ledger_file_is_a_day_with_no_trades(tmp_path):
    w = World(tmp_path, records=[])
    Path(w.ledger).unlink(missing_ok=True)
    assert w.run()[0] == 0
    assert w.rec()["trades"] == [] and w.rec()["day"]["trades"] == 0


# ---- the call log ------------------------------------------------------------------------------------------------------------

def test_the_script_main_is_wrapped_and_logs_a_run_with_names_only(world, monkeypatch):
    from engine.cryptotrade import calllog
    assert getattr(cli.main, "__calllog__", None) == "crypto_analytics"
    monkeypatch.setattr(calllog, "CALLS_DIR", world.tmp / "calls")
    world.run()
    (f,) = (world.tmp / "calls").iterdir()
    line = json.loads(f.read_text().splitlines()[-1])
    shapes.validate("call", line)
    assert line["command"] == "crypto_analytics" and line["outcome"] == "written" and line["exit"] == 0
    assert "--date" in line["args"] and DAY not in f.read_text().split('"args"')[1].split('"end_utc"')[0]


# ---- skip-fields: a passed-over record says what its candidate line said --------------------------------------------------------

SKIPFIELDS_OLD_KEYS = {"symbol", "hypothetical", "exit_kind", "result_r", "result_pct"}
SKIPFIELDS_NEW_KEYS = {"outcome", "reason", "refusal_code", "seen_utc"}


def test_skipfields_each_record_carries_the_four_fields_of_its_candidate_line(world):
    world.run()
    by = {p["symbol"]: p for p in world.rec()["passed_over"]}
    for p in by.values():
        assert set(p) == SKIPFIELDS_OLD_KEYS | SKIPFIELDS_NEW_KEYS
    pick = lambda p: {k: p[k] for k in SKIPFIELDS_NEW_KEYS}
    assert pick(by["ADA/USD"]) == {"outcome": "skipped", "reason": "no_setup", "refusal_code": None,
                                   "seen_utc": f"{DAY}T14:10:00Z"}
    assert pick(by["XRP/USD"]) == {"outcome": "refused", "reason": None, "refusal_code": "price_moved",
                                   "seen_utc": f"{DAY}T18:30:00Z"}
    assert pick(by["LTC/USD"]) == {"outcome": "skipped", "reason": "spread", "refusal_code": None,
                                   "seen_utc": f"{DAY}T15:00:00Z"}
    assert by["LTC/USD"]["result_r"] is None                               # a null result still says why it was passed over


def test_skipfields_the_figures_are_what_they_were_without_the_fields(world):
    world.run()
    by = {p["symbol"]: {k: v for k, v in p.items() if k in SKIPFIELDS_OLD_KEYS} for p in world.rec()["passed_over"]}
    pnl = KEEP * 1.04 - 1.0
    assert by["XRP/USD"] == {"symbol": "XRP/USD", "hypothetical": True, "exit_kind": "target",
                             "result_r": round(pnl / 0.02, 4), "result_pct": round(pnl * 100, 4)}
    assert by["ADA/USD"]["exit_kind"] == "stop" and by["ADA/USD"]["result_r"] == round((KEEP * 0.50 - 0.52) / 0.02, 4)
    assert by["DOGE/USD"] == {"symbol": "DOGE/USD", "hypothetical": True, "exit_kind": "other", "result_r": None,
                              "result_pct": None}
    for p in by.values():
        assert shapes.validate("passed_over", p) == p

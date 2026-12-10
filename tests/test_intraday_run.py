"""Spec 29, chunk 29.10 (A16): the one-command intraday run. Fake clients and made-up bars only: no network,
no keys, no real price file. The runner's root is a temporary folder that holds copies of the config files and
made-up SPY and T-bill files."""
import ast
import json
import re
import shutil
import sys
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace as NS
from zoneinfo import ZoneInfo

import pytest

pytest.importorskip("exchange_calendars")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import intraday_run as run  # noqa: E402

from engine.intraday import attempts  # noqa: E402

NY = ZoneInfo("America/New_York")
NOW = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)
TODAY = date(2026, 12, 10)
VERSIONS = [f"ORB-{m:02d}-{t}R" for m in (5, 15, 30) for t in (1, 2)]
SESSIONS = [d for d in (date(2024, 9, 3) + timedelta(n) for n in range(0, 86)) if d.weekday() < 5 and d <= date(2024, 11, 27)]
REAL_WINDOW = (date(2024, 10, 1), date(2024, 11, 27))     # 20 warm-up sessions, then 22 scored
BASE = {"AAA": 20.0, "BBB": 30.0, "CCC": 25.0, "EEE": 12.0}
GAP = {"AAA": 0.04, "BBB": 0.02, "CCC": -0.01, "EEE": 0.01}
VOL0 = {"AAA": 50000, "BBB": 40000, "CCC": 30000, "EEE": 20000}


def rb(symbol, start, end, timeframe, feed, adjustment, limit=None):
    return {"symbol": symbol, "start": start, "end": end, "timeframe": timeframe, "feed": feed,
            "adjustment": adjustment, "limit": limit}


def prev_weekday(d):
    d -= timedelta(1)
    while d.weekday() > 4:
        d -= timedelta(1)
    return d


def close_of(sym, d):
    return round(BASE[sym] * (1 + 0.0005 * (d - date(2024, 1, 1)).days), 2)


def open_of(sym, d):
    return round(close_of(sym, prev_weekday(d)) * (1 + GAP[sym]), 2)


def daily_bar(sym, d):
    o, c = open_of(sym, d), close_of(sym, d)
    ts = datetime(d.year, d.month, d.day, 5, tzinfo=timezone.utc)
    return NS(timestamp=ts, open=o, high=round(max(o, c) * 1.01, 2), low=round(min(o, c) * 0.99, 2), close=c,
              volume=1_000_000)


def five_bars(sym, d):
    """A breakout day: P is the open; the 15-minute range is P*0.996 to P*1.004; a bar closes at 1.01 P at 09:45."""
    P = open_of(sym, d)
    shape = {0: (1, 1.004, 0.996, 1), 1: (1, 1.002, 0.998, 1), 2: (1, 1.002, 0.998, 1),
             3: (1, 1.012, 1, 1.01), 4: (1.01, 1.013, 1.01, 1.012), 5: (1.012, 1.012, 1.011, 1.012),
             6: (1.012, 1.035, 1.011, 1.02), 7: (1.02, 1.04, 1.02, 1.03), 8: (1.03, 1.06, 1.03, 1.05)}
    out = []
    for i in range(78):
        o, h, l, c = shape.get(i, (1.05, 1.051, 1.049, 1.05))
        mins = 30 + 5 * i
        ts = datetime(d.year, d.month, d.day, 9 + mins // 60, mins % 60, tzinfo=NY).astimezone(timezone.utc)
        out.append(NS(timestamp=ts, open=round(P * o, 4), high=round(P * h, 4), low=round(P * l, 4),
                      close=round(P * c, 4), volume=VOL0[sym] if i == 0 else 1000))
    return out


class Fake:
    """Serves bars for one or many symbols. Refuses a feed in `refuse`. Records every request."""
    def __init__(self, refuse=()):
        self.requests, self.refuse = [], set(refuse)

    def get_stock_bars(self, req):
        self.requests.append(req)
        if req["feed"] in self.refuse:
            raise RuntimeError("subscription does not permit querying recent SIP data")
        syms = req["symbol"] if isinstance(req["symbol"], list) else [req["symbol"]]
        data = {}
        for s in syms:
            if req["limit"] == 1:
                data[s] = [NS(timestamp=datetime(2016, 1, 4, 14, 30, tzinfo=timezone.utc), open=1.0, high=1.0,
                              low=1.0, close=1.0, volume=1)]
                continue
            if s == "SPY":
                data[s] = [x for x in five_bars("AAA", req["start"])] if req["timeframe"] == "5Min" else []
                continue
            if s not in BASE:
                continue
            days = [req["start"] + timedelta(n) for n in range((req["end"] - req["start"]).days + 1)]
            days = [d for d in days if d.weekday() < 5]
            if req["timeframe"] == "1Day":
                data[s] = [daily_bar(s, d) for d in days]
            else:
                data[s] = [b for d in days for b in five_bars(s, d)]
        return NS(data=data)


class Trading:
    def __init__(self):
        self.calls = 0

    def get_all_assets(self, req):
        self.calls += 1
        rows = [("AAA", "NASDAQ", "active"), ("BBB", "NASDAQ", "active"), ("CCC", "NYSE", "active"),
                ("EEE", "AMEX", "inactive"), ("DDD", "NASDAQ", "active"), ("SPY", "ARCA", "active"),
                ("BRK.B", "NYSE", "active")]
        return [NS(symbol=s, exchange=NS(value=e), status=NS(value=st), asset_class=NS(value="us_equity"))
                for s, e, st in rows]


def make_root(tmp_path):
    for name in ("limits.yaml", "costs.yaml", "intraday_costs.yaml"):
        (tmp_path / "config").mkdir(exist_ok=True)
        shutil.copy(ROOT / "config" / name, tmp_path / "config" / name)
    (tmp_path / "data" / "verified").mkdir(parents=True)
    (tmp_path / "data" / "long").mkdir(parents=True)
    rows = ["date,open,high,low,close,volume"]
    rf = ["date,rf"]
    for i, d in enumerate(SESSIONS):
        p = 100 * (1.0003) ** i
        rows.append(f"{d},{p:.2f},{p * 1.01:.2f},{p * 0.99:.2f},{p:.2f},1000000")
        rf.append(f"{d},0.0001")
    (tmp_path / "data" / "verified" / "spy_daily.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    (tmp_path / "data" / "long" / "rf_daily.csv").write_text("\n".join(rf) + "\n", encoding="utf-8")
    return tmp_path


BASE_ARGV = ["--account", "2000", "--risks", "0.5", "0.25"]
DRY_ARGV = BASE_ARGV + ["--dry-run", "--start", "2024-10-29", "--end", "2024-11-12", "--max-days", "4",
                        "--max-symbols", "50"]


def go(root, argv, client=None, trading=None, window=None):
    return run.main(argv, client=client or Fake(), trading_client=trading or Trading(), request_builder=rb,
                    assets_request_builder=lambda: None, root=root, today=TODAY, now=NOW, sleep=lambda s: None,
                    window=window)


def results_dir(root):
    return Path(root) / "results" / "intraday"


@pytest.fixture
def root(tmp_path):
    return make_root(tmp_path)


# ---- the probe ---------------------------------------------------------------------------------------

def test_a_refused_probe_stops_before_any_fetch(root, capsys):
    client, trading = Fake(refuse={"sip"}), Trading()
    assert go(root, DRY_ARGV, client, trading) == 2
    assert len(client.requests) == 1                       # the probe, nothing after it
    assert trading.calls == 0                              # no universe was drawn
    err = capsys.readouterr().err
    assert "STOPPED" in err and "no fallback" in err
    data = root / "data" / "intraday" / "dry-run" / "2024-10-29_2024-11-12"
    assert not list(data.glob("*_1day.csv")) and not (data / "5min-days").exists()
    assert not results_dir(root).exists()
    m = json.loads((data / "manifest.json").read_text(encoding="utf-8"))
    assert m["probe"]["answer"] == "refused"


def test_a_refused_real_probe_writes_nothing_under_results(root):
    client = Fake(refuse={"sip"})
    assert go(root, BASE_ARGV, client, window=REAL_WINDOW) == 2
    assert len(client.requests) == 1
    assert not results_dir(root).exists()


def test_no_request_is_ever_made_on_another_feed(root):
    client = Fake()
    assert go(root, DRY_ARGV, client) == 0
    assert client.requests and {r["feed"] for r in client.requests} == {"sip"}
    refused = Fake(refuse={"sip"})
    go(root, DRY_ARGV, refused)
    assert {r["feed"] for r in refused.requests} == {"sip"}


def test_there_is_no_feed_flag():
    with pytest.raises(SystemExit):
        run.main(BASE_ARGV + ["--feed", "iex"], client=Fake())


def test_account_and_risks_have_no_default():
    with pytest.raises(SystemExit):
        run.main(["--dry-run"], client=Fake())
    with pytest.raises(SystemExit):
        run.main(["--account", "2000", "--dry-run"], client=Fake())


def test_the_window_flags_belong_to_the_dry_run_only(root, capsys):
    client = Fake()
    assert go(root, BASE_ARGV + ["--start", "2024-10-29"], client) == 2
    assert go(root, BASE_ARGV + ["--max-days", "3"], client) == 2
    assert client.requests == []
    assert "dry-run" in capsys.readouterr().err


def test_missing_keys_stop_the_run_before_any_request(root, monkeypatch, capsys):
    for n in ("APCA_API_KEY_ID", "APCA_API_SECRET_KEY", "ALPACA_API_KEY", "ALPACA_API_SECRET"):
        monkeypatch.delenv(n, raising=False)
    assert run.main(DRY_ARGV, root=root, today=TODAY, now=NOW, sleep=lambda s: None) == 2
    assert "must be set" in capsys.readouterr().err


# ---- the dry run ------------------------------------------------------------------------------------

def test_the_dry_run_writes_no_attempt_line_and_no_report(root, capsys):
    client = Fake()
    assert go(root, DRY_ARGV, client) == 0
    assert not (results_dir(root) / "attempts.jsonl").exists()
    assert not list(results_dir(root).glob("*")) if results_dir(root).exists() else True
    out = capsys.readouterr().out
    for v in VERSIONS:
        assert v in out
    assert "dry run" in out.lower()
    assert (root / "data" / "intraday" / "dry-run" / "2024-10-29_2024-11-12" / "manifest.json").exists()
    assert not (root / "data" / "intraday" / "SPY_5min.csv").exists()


def test_the_dry_run_does_not_touch_the_real_cache(root):
    go(root, DRY_ARGV)
    real = root / "data" / "intraday"
    assert not list(real.glob("*_1day.csv")) and not (real / "manifest.json").exists()


def test_daily_bars_are_fetched_in_multi_symbol_batches(root):
    client = Fake()
    go(root, DRY_ARGV, client)
    daily = [r for r in client.requests if r["timeframe"] == "1Day" and r["limit"] is None]
    assert daily and all(isinstance(r["symbol"], list) and 1 < len(r["symbol"]) <= run.DAILY_BATCH for r in daily)
    days = [r for r in client.requests if r["timeframe"] == "5Min" and isinstance(r["symbol"], list)]
    assert days and all(r["start"] == r["end"] for r in days)        # one request a day for the day's names


def test_a_second_invocation_does_not_fetch_again(root):
    first = Fake()
    assert go(root, DRY_ARGV, first) == 0
    second = Fake()
    assert go(root, DRY_ARGV, second) == 0
    assert not [r for r in second.requests if isinstance(r["symbol"], list)]     # no bar batch is asked twice
    assert len(second.requests) < len(first.requests)


# ---- the real run -----------------------------------------------------------------------------------

def real(root, client=None, trading=None):
    return go(root, BASE_ARGV, client, trading, window=REAL_WINDOW)


def test_the_real_run_writes_six_attempt_lines_and_the_report(root, capsys):
    assert real(root) == 0
    lines = attempts.read(results_dir(root) / "attempts.jsonl")
    assert [d["key"] for d in lines] == VERSIONS
    assert attempts.count(results_dir(root) / "attempts.jsonl") == 6
    assert all(d["rule"]["risk_pct"] == 0.5 and d["rule"]["cost_multiplier"] == 1 for d in lines)
    assert all(d["window"]["end"] <= "2024-12-02" for d in lines)
    r = results_dir(root)
    assert (r / "report-I-0001.json").exists() and (r / "manifest-I-0001.json").exists()
    assert list(r.glob("universe-*.json"))
    assert "I-0001" in capsys.readouterr().out


def test_the_025_runs_write_no_attempt_line(root):
    real(root)
    lines = attempts.read(results_dir(root) / "attempts.jsonl")
    assert len(lines) == 6 and {d["rule"]["risk_pct"] for d in lines} == {0.5}
    rep = json.loads((results_dir(root) / "report-I-0001.json").read_text(encoding="utf-8"))
    for v in VERSIONS:
        assert rep["result"]["versions"][v]["runs"]["0.25%/1x"]["attempt"] is False
        assert "rule" not in rep["result"]["versions"][v]["runs"]["0.25%/1x"]
        assert rep["result"]["versions"][v]["runs"]["0.5%/1x"]["attempt"] is True


def test_six_versions_at_two_costs_and_two_risks_all_appear(root):
    real(root)
    rep = json.loads((results_dir(root) / "report-I-0001.json").read_text(encoding="utf-8"))
    vs = rep["result"]["versions"]
    assert list(vs) == VERSIONS
    for v in VERSIONS:
        assert set(vs[v]["runs"]) == {"0.5%/1x", "0.5%/2x", "0.25%/1x", "0.25%/2x"}
        assert set(vs[v]["gate"]) == {"1x", "2x"}
        assert "deflated_sharpe" in vs[v] and vs[v]["n_attempts"] == 6
        assert set(rep["comparison_plain_costs"][v]) == {"0.5%", "0.25%"}
    assert rep["result"]["n_attempts"] == 6
    assert len(rep["comparison_plain_costs"]) == 6
    assert rep["account"]["size"] == 2000 and rep["probe"]["answer"] == "served"


def test_the_runs_trade_and_the_figures_are_there(root):
    real(root)
    rep = json.loads((results_dir(root) / "report-I-0001.json").read_text(encoding="utf-8"))
    r = rep["result"]["versions"]["ORB-15-2R"]["runs"]["0.5%/1x"]
    assert r["figures"]["trades"] > 0
    assert r["figures"]["intraday_max_drawdown"] is not None                 # the runner supplies the 5-minute marks
    assert r["figures"]["skips"]["daily_stop"] == 0 and r["figures"]["skips"]["halt"] == 0   # supplied, not None
    assert rep["scan"]["days_scored"] == 22


def test_a_second_real_run_is_refused(root, capsys):
    assert real(root) == 0
    before = (results_dir(root) / "attempts.jsonl").read_bytes()
    again = Fake()
    assert real(root, again) == 2
    assert again.requests == []                                              # refused before any request
    assert (results_dir(root) / "attempts.jsonl").read_bytes() == before
    assert "once" in capsys.readouterr().err


def test_a_report_without_attempt_lines_still_refuses_a_rerun(root):
    assert real(root) == 0
    (results_dir(root) / "attempts.jsonl").unlink()
    assert real(root) == 2


def test_the_universe_is_drawn_once_and_reused(root):
    t1 = Trading()
    assert real(root, trading=t1) == 0
    assert t1.calls == 1
    names = sorted(p.name for p in results_dir(root).glob("universe-*.json"))
    u = json.loads((results_dir(root) / names[0]).read_text(encoding="utf-8"))
    assert u["symbols"] == ["AAA", "BBB", "CCC", "DDD", "EEE"] and u["delisted_check"]["status"] == "run"


def test_a_real_run_resumes_after_a_stop_without_refetching(root):
    class Dies(Fake):
        def get_stock_bars(self, req):
            if isinstance(req["symbol"], list) and req["timeframe"] == "5Min":
                raise ConnectionError("down")
            return super().get_stock_bars(req)
    assert real(root, Dies()) == 3                                           # fetch failure: resumable, nothing final
    assert not (results_dir(root) / "attempts.jsonl").exists()
    again = Fake()
    assert real(root, again) == 0
    assert not [r for r in again.requests if r["timeframe"] == "1Day" and isinstance(r["symbol"], list)]


def test_no_result_file_names_a_date_after_the_cutoff(root):
    real(root)
    from engine import holdout
    for p in results_dir(root).glob("*.json"):
        assert holdout.holdout_hits(json.loads(p.read_text(encoding="utf-8"))) == [], p.name


# ---- helpers and static reading --------------------------------------------------------------------

def test_the_pacer_spaces_requests_and_counts_pages():
    t = {"now": 0.0}
    slept = []

    def sleep(s):
        slept.append(s)
        t["now"] += s

    p = run.Pacer(per_minute=120, clock=lambda: t["now"], sleep=sleep)
    for _ in range(5):
        p.wait()
    assert sum(slept) == pytest.approx(4 * 0.5)
    p.charge(3)                                                              # three pages: two more tokens
    p.wait()
    assert sum(slept) >= 4 * 0.5 + 2 * 0.5


def test_retry_gives_up_after_the_set_number_and_names_the_type_only():
    calls = []

    class Bad:
        def get_stock_bars(self, req):
            calls.append(1)
            raise ValueError("secret-looking text")

    c = run.PacedClient(Bad(), run.Pacer(1000, lambda: 0.0, lambda s: None), retries=2, sleep=lambda s: None)
    with pytest.raises(run.FetchStop) as e:
        c.get_stock_bars({})
    assert len(calls) == 3 and "ValueError" in str(e.value) and "secret" not in str(e.value)


def test_the_runner_imports_no_order_path_and_calls_no_order():
    text = (ROOT / "scripts" / "intraday_run.py").read_text(encoding="utf-8")
    mods = set()
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.Import):
            mods |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            mods |= {(node.module or "")} | {f"{node.module}.{a.name}" for a in node.names}
    for bad in ("engine.alpaca_adapter", "engine.ledger_branch", "scripts.daily_paper_run", "daily_paper_run",
                "engine.trials"):
        assert not any(m == bad or m.startswith(bad + ".") for m in mods), bad
    for call in ("submit_order", "cancel_order", "replace_order", "close_position", "MarketOrderRequest",
                 "LimitOrderRequest", "StopOrderRequest"):
        assert not re.search(r"\b" + call + r"\b", text), call
    assert "log/trials" not in text and "limits.yaml\", \"w" not in text


# ---- the account: sizing, cash, the governor's latches -----------------------------------------------------------

def _account(risk, halt=False, cash_cap=None):
    from engine import governor
    from engine.intraday import sim
    limits = governor.load_limits(ROOT / "config" / "limits.yaml")
    plan = run._accounts_plan(2000, [Decimal(str(risk))], ROOT / "config" / "costs.yaml",
                              ROOT / "config" / "intraday_costs.yaml")
    key = ("ORB-15-2R", Decimal(str(risk)).normalize(), "1")
    acct = run.Account("ORB-15-2R", plan["rules"][key], plan["settings"][key], plan["costs"][key], limits, date(2024, 10, 28))
    acct.halt = halt
    return acct


def _trade(sym, entry, stop, exit_, t0=time(9, 50), t1=time(10, 20)):
    from engine.intraday import sim
    bars = {t0: sim.Bar(entry, entry, entry, entry), t1: sim.Bar(exit_, exit_, exit_, exit_)}
    return (0, sym, bars, sim.Trade(t0, entry, stop, entry + 2 * (entry - stop), t1, exit_, "target"))



@pytest.mark.parametrize("risk,shares", [(0.5, 20), (0.25, 10)])
def test_an_account_sizes_the_owners_example_from_the_stop(risk, shares):
    acct = _account(risk)
    acct.day(date(2024, 10, 29), time(16, 0), [_trade("XYZ", 20.0, 19.5, 21.0)])
    assert [t["shares"] for t in acct.trades] == [shares]
    assert acct.eq > acct.size and acct.order_skips["governor_refused"] == 0
    assert acct.marks[0] == (date(2024, 10, 28), 2000.0) and acct.marks[-1][1] == float(acct.eq)


def test_cash_runs_out_across_overlapping_trades_and_each_exit_frees_it():
    acct = _account(0.5)
    cands = [_trade("AAA", 20.0, 19.9, 20.2, time(9, 50), time(15, 55)), _trade("BBB", 30.0, 29.9, 30.3, time(10, 0), time(15, 55)),
             _trade("CCC", 20.0, 19.9, 20.2, time(10, 5), time(15, 55)), _trade("DDD", 25.0, 24.9, 25.0, time(10, 10), time(15, 55))]
    for i, c in enumerate(cands):
        cands[i] = (i,) + c[1:]
    acct.day(date(2024, 10, 29), time(16, 0), cands)
    spent = sum(t["shares"] * t["trade"].entry for t in acct.trades)
    assert spent <= 2000 and len(acct.trades) >= 3           # $500 cap each; the fourth gets what cash is left, or none


def test_a_latched_halt_refuses_the_order_and_is_counted_not_retried():
    acct = _account(0.5, halt=True)
    acct.day(date(2024, 10, 29), time(16, 0), [_trade("XYZ", 20.0, 19.5, 21.0)])
    assert acct.trades == [] and acct.order_skips["governor_refused"] == 1 and acct.counts["halt"] == 1
    assert acct.eq == acct.size


def test_a_drawdown_trips_derisk_then_halt_and_never_clears():
    acct = _account(0.5)
    acct.eq = Decimal(1650)                                   # 17.5% under a 2000 peak
    acct._latches()
    assert acct.derisk and not acct.halt
    acct.eq = Decimal(1500)                                   # 25% under
    acct._latches()
    assert acct.halt
    acct.eq = Decimal(2000)
    acct._latches()
    assert acct.halt and not acct.derisk                      # derisk resumes; the halt stays until the owner clears it


def test_two_dry_runs_of_different_windows_keep_separate_caches(root):
    assert go(root, DRY_ARGV) == 0
    other = BASE_ARGV + ["--dry-run", "--start", "2024-11-04", "--end", "2024-11-15", "--max-days", "3"]
    assert go(root, other) == 0
    assert len(list((root / "data" / "intraday" / "dry-run").iterdir())) == 2


# ---- review fixes: look-ahead on same-slot exits, final writes, a refused daily batch, stale bundles -----------------

def _two_overlapping(outcome):
    from engine.intraday import sim
    a_bars = {time(9, 50): sim.Bar(20.0, 20.0, 19.0, 19.5), time(10, 0): sim.Bar(19.5, 19.5, 19.5, 19.5)}
    a = sim.Trade(time(9, 50), 20.0, 19.5, 21.0, time(10, 0), 19.5, outcome)
    b = sim.Trade(time(10, 0), 25.0, 24.5, 26.0, time(15, 55), 25.5, "flat")
    return [(0, "AAA", a_bars, a), (1, "BBB", {time(10, 0): sim.Bar(25.0, 25.0, 25.0, 25.0)}, b)]


@pytest.mark.parametrize("outcome,known", [("stop", False), ("gap_stop", True)])
def test_an_exit_inside_the_entry_bar_of_a_later_trade_is_not_known_at_its_open(monkeypatch, outcome, known):
    acct = _account(0.5)
    seen = []
    orig = run.sim.plan_order

    def spy(sym, entry, stop, settings, costs, equity, cash, orders_today, extra, limits):
        seen.append((sym, equity, cash))
        return orig(sym, entry, stop, settings, costs, equity, cash, orders_today, extra, limits)

    monkeypatch.setattr(run.sim, "plan_order", spy)
    acct.day(date(2024, 10, 29), time(16, 0), _two_overlapping(outcome))
    (_, eq_a, cash_a), (_, eq_b, cash_b) = seen
    assert eq_a == 2000
    if known:                                    # a bar that opens through the stop: the loss is known at that open
        assert eq_b < 2000 and cash_b > 1500
    else:                                        # stopped inside the bar: still open, no loss booked, cash still held
        assert eq_b == 2000 and cash_b < cash_a - 300


class _Rejected(Exception):
    status_code = 400


def test_the_final_files_are_built_before_any_is_written(root, monkeypatch):
    from engine.intraday import attempts as att
    orig = att.line
    n = {"i": 0}

    def bad(*a, **k):
        n["i"] += 1
        if n["i"] == 4:
            raise att.AttemptsError("injected")
        return orig(*a, **k)

    monkeypatch.setattr(run.attempts, "line", bad)
    assert real(root) == 2
    r = results_dir(root)
    assert not (r / "attempts.jsonl").exists() and not (r / "report-I-0001.json").exists() \
        and not (r / "manifest-I-0001.json").exists()
    monkeypatch.setattr(run.attempts, "line", orig)
    assert real(root) == 0 and attempts.count(r / "attempts.jsonl") == 6


class Picky(Fake):
    """Refuses (with `err`) any daily request that names DDD, in a batch or alone."""
    def __init__(self, err):
        super().__init__()
        self.err = err

    def get_stock_bars(self, req):
        s = req["symbol"]
        if req["timeframe"] == "1Day" and req["limit"] is None and "DDD" in (s if isinstance(s, list) else [s]):
            self.requests.append(req)
            raise self.err
        return super().get_stock_bars(req)


def test_a_batch_that_keeps_failing_is_retried_one_symbol_at_a_time_and_a_rejection_is_recorded(root):
    client = Picky(_Rejected("nope"))
    assert real(root, client) == 0
    m = json.loads((root / "data" / "intraday" / "manifest.json").read_text(encoding="utf-8"))
    assert m["daily_fetch_refused"] == {"DDD": "_Rejected"} and "DDD" in m["no_daily_bars"]
    singles = [r["symbol"][0] for r in client.requests if r["timeframe"] == "1Day" and r["limit"] is None
               and isinstance(r["symbol"], list) and len(r["symbol"]) == 1]
    assert set(singles) >= {"AAA", "DDD"}


def test_a_network_failure_in_a_daily_batch_still_stops_with_exit_3(root):
    assert real(root, Picky(ConnectionError("down"))) == 3
    assert not (results_dir(root) / "attempts.jsonl").exists()


def test_a_stored_day_bundle_that_does_not_match_the_days_names_is_refused(root, capsys):
    assert go(root, DRY_ARGV) == 0
    folder = root / "data" / "intraday" / "dry-run" / "2024-10-29_2024-11-12"
    meta = next((folder / "5min-days").glob("*.meta.json"))
    m = json.loads(meta.read_text(encoding="utf-8"))
    m["symbols"] = m["symbols"][:-1]
    meta.write_text(json.dumps(m), encoding="utf-8")
    assert go(root, DRY_ARGV) == 2
    assert "bundle" in capsys.readouterr().err

"""Spec 36, chunk 36.9 (A11): the one-command crypto run. Fake clients and made-up bars only: no network, no keys, no real price
file. The runner's root is a temporary folder that holds copies of the config files and a made-up SPY file.

alpaca-py must not stay in sys.modules after these tests: nothing here builds a real request or client.
"""
import hashlib
import json
import re
import shutil
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import crypto_intraday_run as cli  # noqa: E402
import intraday_run as stock_run  # noqa: E402

from engine import holdout  # noqa: E402
from engine.intraday import attempts, crypto_score, crypto_universe, universe  # noqa: E402
from engine.intraday import crypto_intake as intake  # noqa: E402

UTC = timezone.utc
NOW = datetime(2026, 12, 11, 12, 0, tzinfo=UTC)
TODAY = date(2026, 12, 11)
FIRST = date(2024, 10, 1)                                      # the day the fake serves BTC/USD from
REAL_WINDOW = (date(2024, 10, 1), date(2024, 11, 27))
COINS = {"BTC/USD": 60000.0, "ETH/USD": 3000.0, "SOL/USD": 150.0, "DOGE/USD": 0.15}
NAMES = ["CORB-060-1R", "CORB-060-2R", "CORB-120-1R", "CORB-120-2R", "CORB-240-1R", "CORB-240-2R"]
SPY_DATES = [d for d in (date(2024, 9, 3) + timedelta(n) for n in range(0, 86)) if d.weekday() < 5 and d <= date(2024, 11, 27)]


@pytest.fixture(autouse=True, scope="module")
def _forget_alpaca_py():
    before = {m for m in sys.modules if m == "alpaca" or m.startswith("alpaca.")}
    yield
    after = {m for m in sys.modules if m == "alpaca" or m.startswith("alpaca.")}
    assert after == before, "a test imported alpaca-py"


def rb(symbol, start, end, timeframe="5Min", limit=None):
    return {"symbol": symbol, "start": start, "end": end, "timeframe": timeframe, "limit": limit}


def qb(symbol, day):
    return {"symbol": symbol, "day": day}


def _is_bar_fetch(r):
    """A coin's history request: not the probe (one day), not a first-bar or delisted-check request (limit 1)."""
    return r["limit"] is None and r["timeframe"] == "5Min" and r["start"] != r["end"]


def day_bars(sym, d):
    """A staircase day: the price climbs 0.05% a bar to bar 14; then it climbs on, or on every third day it falls."""
    p = COINS[sym] * (1 + 0.0001 * (d - FIRST).days)
    out, prev, c14 = [], p, None
    for i in range(288):
        if i <= 14:
            c = p * (1 + 0.0005 * i)
            c14 = c if i == 14 else c14
        elif d.toordinal() % 3 == 0:
            c = c14 * (1 - 0.0006 * (i - 14))
        else:
            c = c14 * (1 + 0.0005 * (i - 14))
        ts = datetime(d.year, d.month, d.day, i * 5 // 60, i * 5 % 60, tzinfo=UTC)
        out.append(NS(timestamp=ts, open=prev, high=max(prev, c) * 1.0004, low=min(prev, c) * 0.9996, close=c,
                      volume=100_000.0 / p * (1 + 0.1 * list(COINS).index(sym))))
        prev = c
    return out


class Data:
    """Serves 5-minute bars for COINS from FIRST (all of them, or `only`), the probe and first-bar answers, and past quotes."""
    def __init__(self, empty=False, only=None, refuse=False):
        self.requests, self.quote_requests, self.empty, self.only, self.refuse = [], [], empty, only, refuse

    def get_crypto_bars(self, req):
        self.requests.append(req)
        if self.refuse:
            raise RuntimeError("secret detail that must not be repeated")
        sym = req["symbol"]
        if self.empty:
            return NS(data={})
        if req["limit"] == 1:
            if sym == "LUNA/USD" and req["timeframe"] == "1Day":
                return NS(data={})
            return NS(data={sym: [NS(timestamp=datetime(FIRST.year, FIRST.month, FIRST.day, tzinfo=UTC), open=1.0, high=1.0,
                                     low=1.0, close=1.0, volume=1.0)]})
        if sym not in COINS or (self.only is not None and sym not in self.only):
            return NS(data={})
        first = max(req["start"], FIRST)
        days = [first + timedelta(n) for n in range(max(0, (req["end"] - first).days + 1))]
        return NS(data={sym: [b for d in days for b in day_bars(sym, d)]})

    def get_crypto_quotes(self, req):
        self.quote_requests.append(req)
        sym = req["symbol"]
        if sym in ("BTC/USD", "ETH/USD"):
            q = NS(bid_price=99.95, ask_price=100.05, timestamp=datetime(2024, 11, 1, 12, tzinfo=UTC))
            return NS(data={sym: [q, q]})
        return NS(data={})


class MustNotBeCalled:
    def __getattr__(self, name):
        raise AssertionError(f"the client was used: {name}")


class Trading:
    """Only the asset list: any other call is an AttributeError."""
    def __init__(self):
        self.calls = 0

    def get_all_assets(self, req):
        self.calls += 1
        rows = [("BTC/USD", "active", "crypto"), ("ETH/USD", "active", "crypto"), ("SOL/USD", "active", "crypto"),
                ("DOGE/USD", "active", "crypto"), ("LUNA/USD", "inactive", "crypto"), ("USDT/USD", "active", "crypto"),
                ("BTC/USDT", "active", "crypto"), ("AAPL", "active", "us_equity")]
        return [NS(symbol=s, exchange=NS(value="CRYPTO"), status=NS(value=st), asset_class=NS(value=c)) for s, st, c in rows]


class Tick:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        self.t += 1.0
        return self.t


def i0001_bytes():
    """The six lines of I-0001 as the repository holds them. The real I-0002 run (36.10, 2026-12-11) appended its
    own six after them; the made-up root starts from I-0001's alone, as the repository did before that run."""
    raw = (ROOT / "results" / "intraday" / "attempts.jsonl").read_bytes().splitlines(keepends=True)
    keep = [line for line in raw if json.loads(line).get("run") == "I-0001"]
    assert len(keep) == 6
    return b"".join(keep)


def make_root(tmp_path, with_attempts=True):
    (tmp_path / "config").mkdir()
    for name in ("limits.yaml", "costs.yaml"):
        shutil.copy(ROOT / "config" / name, tmp_path / "config" / name)
    (tmp_path / "data" / "verified").mkdir(parents=True)
    rows = ["date,open,high,low,close,volume"]
    for i, d in enumerate(SPY_DATES):
        p = 100 * 1.0003 ** i
        rows.append(f"{d},{p:.2f},{p * 1.01:.2f},{p * 0.99:.2f},{p:.2f},1000000")
    (tmp_path / "data" / "verified" / "spy_daily.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    if with_attempts:                                          # the six lines of I-0001, so the run counts 12
        (tmp_path / "results" / "intraday").mkdir(parents=True)
        (tmp_path / "results" / "intraday" / "attempts.jsonl").write_bytes(i0001_bytes())
    return tmp_path


def go(root, *argv, data=None, trading=None, window=None, **kw):
    args = dict(client=data or Data(), trading_client=trading or Trading(), request_builder=rb, assets_request_builder=lambda: None,
                quotes_builder=qb, root=root, today=TODAY, now=NOW, sleep=lambda s: None, clock_fn=Tick(), window=window)
    args.update(kw)
    return cli.main(["--rate", "100000", *argv], **args)


REAL = ("--account", "2000")
DRY = ("--account", "2000", "--dry-run", "--start", "2024-11-04", "--end", "2024-11-08", "--max-symbols", "3")


def results_dir(root):
    return root / "results" / "intraday"


def tree(root):
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file())


def digest(root):
    return {n: hashlib.sha256((root / n).read_bytes()).hexdigest() for n in tree(root)}


# ---- fails first: a dry run writes no attempt line, no report and no universe file -------------------------------------------

def test_a_dry_run_writes_no_attempt_line_no_report_no_universe_file_and_prints_a_summary(tmp_path, capsys):
    root = make_root(tmp_path)
    before = digest(root)
    assert go(root, *DRY) == 0
    after = digest(root)
    assert {n: h for n, h in before.items()} == {n: after[n] for n in before}                # nothing existing changed
    new = sorted(set(after) - set(before))
    assert new and all(n.startswith("data/intraday/crypto/dry-run/2024-11-04_2024-11-08/") for n in new), new
    assert not any(n.startswith("results/") for n in new)
    assert not list(results_dir(root).glob("universe-crypto-*")) and not (results_dir(root) / "report-I-0002.json").exists()
    assert attempts.count(results_dir(root) / "attempts.jsonl") == 6                      # I-0001's, untouched
    out = capsys.readouterr().out
    assert "dry run (nothing final written)" in out and "CORB-060-1R" in out and "measured spread" in out
    assert "no attempt line, report, universe file" in out


def test_a_dry_run_with_no_results_folder_does_not_create_one(tmp_path):
    root = make_root(tmp_path, with_attempts=False)
    assert go(root, *DRY) == 0
    assert not (root / "results").exists()


def test_a_dry_run_takes_a_few_coins_beta_first_and_few_days_and_a_second_one_fetches_no_bars_again(tmp_path):
    root = make_root(tmp_path)
    data = Data()
    assert go(root, *DRY, data=data) == 0
    stored = sorted(p.name for p in (root / "data" / "intraday" / "crypto" / "dry-run" / "2024-11-04_2024-11-08").glob("*.csv"))
    assert stored == ["BTC-USD_5min.csv", "DOGE-USD_5min.csv", "ETH-USD_5min.csv"]
    assert any(_is_bar_fetch(r) for r in data.requests)
    again = Data()
    assert go(root, *DRY, data=again) == 0
    assert not any(_is_bar_fetch(r) for r in again.requests)                              # stored bars are verified, not refetched
    assert max(d for d in (r["end"] for r in data.requests)) <= holdout.TUNING_END


def test_the_dry_run_reads_bars_from_the_store_36_2_wrote_for_btc_held(tmp_path, capsys):
    root = make_root(tmp_path)
    go(root, *DRY)
    folder = root / "data" / "intraday" / "crypto" / "dry-run" / "2024-11-04_2024-11-08"
    closes = crypto_score.day_closes(folder)                                              # integration item 1: the real layout
    assert date(2024, 11, 1) in closes and date(2024, 11, 8) in closes and all(d <= holdout.TUNING_END for d in closes)
    assert "BTC held: return" in capsys.readouterr().out


# ---- the real run ---------------------------------------------------------------------------------------------------------

class FinishedRun(NS):
    """One real run of the made-up root (39.4), done once for the tests that only read what it left, or that
    start from a copy of it. Its folder is never written to by a test: a test that changes things copies it."""


@pytest.fixture(scope="module")
def finished(tmp_path_factory):
    import contextlib
    import io
    root = tmp_path_factory.mktemp("finished_real_run")
    make_root(root)
    before = digest(root)
    data, trading, out, err = Data(), Trading(), io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = go(root, *REAL, window=REAL_WINDOW, data=data, trading=trading)
    return FinishedRun(root=root, rc=rc, before=before, after=digest(root), data=data, trading=trading,
                       out=out.getvalue(), err=err.getvalue())


def copy_of(run, tmp_path):
    """A private copy of the finished run's folder, for a test that goes on to write in it."""
    shutil.copytree(run.root, tmp_path, dirs_exist_ok=True)
    return tmp_path


def test_the_real_run_writes_the_universe_manifest_report_six_attempt_lines_and_the_guard(finished):
    root, rc = finished.root, finished.rc
    assert rc == 0, finished.err
    res = results_dir(root)
    names = sorted(p.name for p in res.iterdir())
    assert names == ["attempts.jsonl", "manifest-I-0002.json", "report-I-0002.json", "run-I-0002.done",
                     "universe-crypto-2026-12-11.json"]
    lines = attempts.read(res / "attempts.jsonl")
    mine = [d for d in lines if d["run"] == "I-0002"]
    assert len(lines) == 12 and [d["key"] for d in mine] == NAMES
    assert {d["source"] for d in mine} == {"intraday"} and {d["rule"]["asset_class"] for d in mine} == {"crypto"}
    assert {d["rule"]["cost_multiplier"] for d in mine} == {1} and all(d["returns"] for d in mine)
    assert all(d["window"]["end"] <= "2024-12-02" for d in mine)
    first6 = i0001_bytes()
    assert (res / "attempts.jsonl").read_bytes().startswith(first6)                      # I-0001's lines are untouched, appended to
    assert not (root / "log").exists()                                                   # the daily registry is not even created
    rep = json.loads((res / "report-I-0002.json").read_text())
    man = json.loads((res / "manifest-I-0002.json").read_text())
    for obj in (rep, man):
        assert holdout.holdout_hits(obj) == []
    assert rep["n_attempts"] == 12 and rep["experiment"] == "I-0002" and rep["dry_run"] is False
    assert rep["survivorship"] == crypto_universe.BIAS_STATEMENT and rep["universe"]["bias"] == crypto_universe.BIAS_STATEMENT
    assert list(rep["versions"]) == NAMES
    v = rep["versions"]["CORB-060-1R"]
    assert set(v["at_cost"]) == {"1x", "2x", "4x"} and set(v["btc_eth_only"]) == {"1x", "2x"}
    assert v["at_cost"]["1x"]["trades"] > 0 and v["at_cost"]["1x"]["trades_by_outcome"]
    assert rep["eligible_coins_a_day"]["median"] == 4 and rep["inactive_ever_eligible"]["count"] == 0
    assert rep["btc_held"]["symbol"] == "BTC/USD" and rep["btc_held"]["gates"] is False
    assert rep["measured_spread"]["coins"]["BTC/USD"]["median_half_spread_bps"] == pytest.approx(5.0, rel=1e-9)
    assert "no past quotes" in rep["measured_spread"]["coins"]["SOL/USD"]["says"]
    assert man["universe"]["sha256"] == crypto_universe.verify_file(res / "universe-crypto-2026-12-11.json")["sha256"]
    assert man["bar_files"]["coins_without_bars"] == ["LUNA/USD"] and man["window"]["end"] == "2024-11-27"
    u = crypto_universe.verify_file(res / "universe-crypto-2026-12-11.json")
    assert u["symbols"] == ["BTC/USD", "DOGE/USD", "ETH/USD", "LUNA/USD", "SOL/USD"] and u["inactive_symbols"] == ["LUNA/USD"]
    assert u["counts"]["stablecoins_dropped"] == {"USDT": 1} and u["delisted_check"]["status"] == "run"
    assert "I-0002" in finished.out


def test_the_real_run_takes_its_data_from_the_probe_the_universe_and_the_store_in_that_order(finished):
    data, trading, root = finished.data, finished.trading, finished.root
    assert finished.rc == 0
    first = data.requests[0]
    assert (first["symbol"], first["timeframe"], first["limit"]) == ("BTC/USD", "5Min", None) and first["start"] == first["end"]
    assert trading.calls == 1                                                         # the one account call: the asset list
    assert max(r["end"] for r in data.requests) <= holdout.TUNING_END
    manifest = json.loads((root / "data" / "intraday" / "crypto" / "manifest.json").read_text())
    assert manifest["probe"]["answer"] == "served" and manifest["first_5min_date"]["BTC/USD"] == "2024-10-01"
    assert sorted(manifest["no_bars"]) == ["LUNA/USD"]


def test_the_report_and_the_attempt_lines_come_from_one_scored_run_at_one_x_half_percent(finished):
    root = finished.root
    rep = json.loads((results_dir(root) / "report-I-0002.json").read_text())
    mine = [d for d in attempts.read(results_dir(root) / "attempts.jsonl") if d["run"] == "I-0002"]
    for d in mine:
        figs = rep["versions"][d["key"]]["at_cost"]["1x"]
        assert d["costs"]["multiplier"] == 1 and d["costs"]["fee_taker_bps"] == 25.0 and d["rule"]["cost_multiplier"] == 1
        assert figs["trades"] > 0 and len(d["returns"]) >= 15
    at = rep["versions"]["CORB-060-1R"]["at_cost"]
    assert at["1x"]["cost_in_r"]["mean"] < at["2x"]["cost_in_r"]["mean"] < at["4x"]["cost_in_r"]["mean"]   # dearer fills at 2x and 4x


# ---- refuses a second real run ----------------------------------------------------------------------------------------------

def test_a_second_real_run_is_refused_and_touches_nothing(finished, tmp_path, capsys):
    root = copy_of(finished, tmp_path)
    assert finished.rc == 0
    before = digest(root)
    capsys.readouterr()
    rc = go(root, *REAL, window=REAL_WINDOW, data=MustNotBeCalled(), trading=MustNotBeCalled())
    assert rc == 2 and "run once" in capsys.readouterr().err
    assert digest(root) == before


@pytest.mark.parametrize("what", ["report", "manifest", "guard", "attempt_line"])
def test_any_one_trace_of_the_run_is_enough_to_refuse(tmp_path, capsys, what):
    root = make_root(tmp_path)
    res = results_dir(root)
    if what == "attempt_line":
        mine = [d for d in _six_lines()]
        attempts.append_run(res / "attempts.jsonl", mine, run="I-0002", recorded="2026-12-11")
    else:
        (res / {"report": "report-I-0002.json", "manifest": "manifest-I-0002.json", "guard": "run-I-0002.done"}[what]).write_text("x")
    before = digest(root)
    rc = go(root, *REAL, window=REAL_WINDOW, data=MustNotBeCalled(), trading=MustNotBeCalled())
    assert rc == 2 and "run once" in capsys.readouterr().err and digest(root) == before


def _six_lines():
    from test_crypto_score import SPY_DOWN, six
    return crypto_score.attempt_results(crypto_score.score_experiment(six(), SPY_DOWN, n_attempts=12))


def test_a_dry_run_is_not_blocked_by_a_finished_real_run_and_changes_nothing_there(finished, tmp_path):
    root = copy_of(finished, tmp_path)
    assert finished.rc == 0
    res_before = digest(root)
    assert go(root, *DRY) == 0
    after = digest(root)
    assert {n: h for n, h in after.items() if n.startswith("results/")} == {n: h for n, h in res_before.items() if n.startswith("results/")}


# ---- refused before anything is fetched ---------------------------------------------------------------------------------------

@pytest.mark.parametrize("argv", [
    ("--account", "2000", "--dry-run", "--end", "2024-12-03"),                       # a window that ends in the holdout
    ("--account", "2000", "--dry-run", "--start", "2024-12-01", "--end", "2024-12-09"),
    ("--account", "2000", "--start", "2024-11-04"),                                  # dry-run arguments on the real run
    ("--account", "2000", "--max-symbols", "3"),
    ("--account", "0", "--dry-run"), ("--account", "-5", "--dry-run"),
])
def test_a_bad_window_or_account_is_refused_before_any_client_or_account_call(tmp_path, capsys, argv):
    root = make_root(tmp_path)
    rc = go(root, *argv, data=MustNotBeCalled(), trading=MustNotBeCalled())
    assert rc == 2 and "REFUSED" in capsys.readouterr().err
    assert not (root / "data" / "intraday").exists()


def test_a_probe_that_is_empty_or_refused_stops_with_nothing_else_fetched(tmp_path, capsys):
    for data in (Data(empty=True), Data(refuse=True)):
        (tmp_path / str(id(data))).mkdir()
        root = make_root(tmp_path / str(id(data)))
        trading = Trading()
        rc = go(root, *REAL, window=REAL_WINDOW, data=data, trading=trading)
        err = capsys.readouterr().err
        assert rc == 2 and "probe was not served" in err and "secret" not in err
        assert len(data.requests) == 1 and trading.calls == 0                        # the probe only: no universe, no bars
        assert not list(results_dir(root).glob("universe-crypto-*")) and not (results_dir(root) / "run-I-0002.done").exists()
        manifest = json.loads((root / "data" / "intraday" / "crypto" / "manifest.json").read_text())
        assert manifest["probe"]["answer"] in ("empty", "refused") and manifest["files"] == {}


def test_fewer_than_three_eligible_coins_a_day_stops_before_any_version_is_run(tmp_path, capsys):
    root = make_root(tmp_path)
    rc = go(root, *REAL, window=REAL_WINDOW, data=Data(only=("BTC/USD", "ETH/USD")))
    err = capsys.readouterr().err
    assert rc == 4 and "floors are not changed to fit" in err and "[needs-user-call]" in err
    res = results_dir(root)
    assert not (res / "report-I-0002.json").exists() and not (res / "manifest-I-0002.json").exists()
    assert not (res / "run-I-0002.done").exists() and attempts.count(res / "attempts.jsonl") == 6


def test_the_dry_run_says_a_real_run_would_stop_on_too_few_coins_and_goes_on(tmp_path, capsys):
    root = make_root(tmp_path)
    assert go(root, *DRY, data=Data(only=("BTC/USD", "ETH/USD"))) == 0
    assert "a real run would stop here" in capsys.readouterr().out


# ---- the stock globs (integration item 2): the crypto universe file is not a stock universe file -------------------------------

def _crypto_file(folder):
    u = crypto_universe.build_universe(Trading().get_all_assets(None), TODAY)
    return crypto_universe.write_universe(u, out_dir=folder, root=folder.parent.parent)


def _stock_rows():
    return [NS(symbol=s, exchange=NS(value="NASDAQ"), status=NS(value="active"), asset_class=NS(value="us_equity"))
            for s in ("AAPL", "MSFT", "IBM")]


def _stock_file(root):
    return universe.write_universe(universe.build_universe(_stock_rows(), date(2026, 12, 10)), root=root)


def test_stock_files_ignore_the_crypto_universe_file_and_still_see_the_stock_one(tmp_path):
    folder = results_dir(tmp_path)
    folder.mkdir(parents=True)
    crypto = _crypto_file(folder)
    assert crypto.name == "universe-crypto-2026-12-11.json" and universe.stock_files(folder) == []
    universe.check_draw(tmp_path)                                                    # a crypto file does not block a stock draw
    stock = _stock_file(tmp_path)                                                    # and the stock file is written beside it
    assert universe.stock_files(folder) == [stock] and stock.name == "universe-2026-12-10.json"
    with pytest.raises(universe.UniverseError, match="already exists"):              # the stock draw is still once
        universe.check_draw(tmp_path)
    with pytest.raises(universe.UniverseError):
        _stock_file(tmp_path)


def test_the_crypto_draw_ignores_the_stock_file_and_refuses_a_second_crypto_one(tmp_path):
    folder = results_dir(tmp_path)
    _stock_file(tmp_path)
    crypto_universe.check_draw(tmp_path)
    _crypto_file(folder)
    with pytest.raises(universe.UniverseError, match="already exists"):
        crypto_universe.check_draw(tmp_path)


def _stock_ctx(root):
    class NoBars:
        def get_stock_bars(self, req):
            raise RuntimeError("no network here")
    trading = Trading()
    trading.get_all_assets = lambda req: _stock_rows()
    return {"root": root, "dry": True, "pacer": stock_run.Pacer(), "trading": lambda: trading, "assets_builder": lambda: None,
            "probe_client": NoBars(), "build": lambda *a, **k: None, "today": date(2026, 12, 12)}


def test_the_stock_run_does_not_reuse_the_crypto_universe_file_and_does_reuse_its_own(tmp_path):
    folder = results_dir(tmp_path)
    folder.mkdir(parents=True)
    _crypto_file(folder)
    u, path = stock_run._universe(_stock_ctx(tmp_path), NS())                       # only a crypto file: drawn afresh, in memory
    assert path is None and u["symbols"] == ["AAPL", "IBM", "MSFT"] and u["date_drawn"] == "2026-12-12"
    stock = _stock_file(tmp_path)
    u, path = stock_run._universe(_stock_ctx(tmp_path), NS())                       # both files: the stock one is reused
    assert path == stock and u["date_drawn"] == "2026-12-10"


def test_the_crypto_run_does_not_reuse_a_stock_universe_file_and_does_reuse_its_own(tmp_path):
    folder = results_dir(tmp_path)
    _stock_file(tmp_path)
    ctx = {"root": tmp_path, "dry": True, "pacer": stock_run.Pacer(), "trading": lambda: Trading(), "assets_builder": lambda: None,
           "client": Data(), "build": rb, "today": TODAY}
    u, path = cli._universe(ctx)
    assert path is None and "BTC/USD" in u["symbols"]
    crypto = _crypto_file(folder)
    u, path = cli._universe(ctx)
    assert path == crypto


# ---- no order, no write outside the two folders -------------------------------------------------------------------------------

def test_the_run_writes_only_under_its_two_folders_and_never_touches_config_or_the_daily_registry(finished):
    before = finished.before
    assert any(n.startswith("config/") for n in before)
    assert finished.rc == 0
    after = finished.after
    changed = sorted(n for n in after if n not in before or after[n] != before[n])
    assert changed and all(n.startswith(("data/intraday/", "results/intraday/")) for n in changed), changed
    assert {n: h for n, h in after.items() if n.startswith(("config/", "data/verified/"))} == \
        {n: h for n, h in before.items() if n.startswith(("config/", "data/verified/"))}
    assert not any(n.startswith("log/") for n in after)


def test_the_script_names_no_order_call_and_the_data_client_is_asked_only_for_bars_and_quotes(tmp_path):
    text = (ROOT / "scripts" / "crypto_intraday_run.py").read_text(encoding="utf-8")
    assert not re.search(r"alpaca_adapter|ledger_branch|submit_order|MarketOrderRequest|import alpaca|from alpaca", text)
    data = Data()
    root = make_root(tmp_path)
    assert go(root, *DRY, data=data) == 0
    assert data.quote_requests and all(set(q) == {"symbol", "day"} for q in data.quote_requests)   # the past-quotes sample ran

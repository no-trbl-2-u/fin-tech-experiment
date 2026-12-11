"""Spec 36, chunk 36.2 (A2): the crypto intake. Fake clients and made-up bars only: no network, no keys.

alpaca-py must not stay in sys.modules after these tests (the adapter's tests assert it is not imported unless a
client needs it): the one test that builds a real request class removes whatever alpaca modules it imported.
"""
import ast
import hashlib
import importlib.util
import json
import subprocess
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import crypto_intraday_fetch as cli  # noqa: E402
import intraday_run as run  # noqa: E402

from engine import holdout  # noqa: E402
from engine.intraday import crypto_intake as intake  # noqa: E402
from engine.intraday.crypto_intake import IntakeError, ProbeRefused  # noqa: E402

UTC = timezone.utc
START, END = date(2024, 11, 25), date(2024, 11, 26)
NOW = datetime(2026, 12, 11, 12, 0, tzinfo=UTC)


@pytest.fixture(autouse=True, scope="module")
def _forget_alpaca_py():
    yield
    for m in [m for m in sys.modules if m == "alpaca" or m.startswith("alpaca.")]:
        del sys.modules[m]


def rb(symbol, start, end, timeframe="5Min", limit=None):
    return {"symbol": symbol, "start": start, "end": end, "timeframe": timeframe, "limit": limit}


def b5(day, hh, mm, price=100.0, volume=1000.0):
    ts = datetime(day.year, day.month, day.day, hh, mm, tzinfo=UTC)
    return NS(timestamp=ts, open=price, high=price + 1, low=price - 1, close=price + 0.5, volume=volume)


def full_day(day, price=100.0, skip=()):
    return [b5(day, i * 5 // 60, i * 5 % 60, price + i * 0.01) for i in range(288) if i not in skip]


class Fake:
    """Serves bars; records every request. `empty` serves nothing; `refuse` raises; `only` limits the coins."""
    def __init__(self, empty=False, refuse=False, only=None, extra=(), skip=()):
        self.requests, self.empty, self.refuse, self.only = [], empty, refuse, only
        self.extra, self.skip = list(extra), skip

    def get_crypto_bars(self, req):
        self.requests.append(req)
        if self.refuse:
            raise RuntimeError("secret detail that must not be repeated")
        sym = req["symbol"]
        if self.empty or (self.only is not None and sym not in self.only):
            return NS(data={})
        if req["limit"] == 1:
            return NS(data={sym: [b5(date(2021, 1, 4), 0, 0)]})
        days = [req["start"] + timedelta(n) for n in range((req["end"] - req["start"]).days + 1)]
        return NS(data={sym: [x for d in days for x in full_day(d, skip=self.skip)] + self.extra})


class MustNotBeCalled:
    def get_crypto_bars(self, req):
        raise AssertionError("the client was called")


def go(tmp_path, client, **kw):
    args = dict(symbols=["BTC/USD"], start=START, end=END, client=client, request_builder=rb, root=tmp_path, now=NOW)
    args.update(kw)
    return intake.run_intake(**args)


def folder(tmp_path):
    return intake.folder_of(tmp_path)


# ---- refused before any client is built or called ---------------------------------------------------------

def test_an_end_after_the_cutoff_raises_before_a_client_exists(tmp_path, monkeypatch):
    def boom(env):
        raise AssertionError("a client was built")
    monkeypatch.setattr(intake, "_alpaca_client", boom)
    for end in (date(2024, 12, 3), date(2026, 12, 2), date(2026, 12, 11)):
        with pytest.raises(IntakeError, match="2024-12-02"):
            intake.run_intake(["BTC/USD"], START, end, client=None, root=tmp_path)
    assert not folder(tmp_path).exists()
    assert holdout.TUNING_END == intake.CUTOFF == date(2024, 12, 2)


def test_the_command_refuses_a_late_end_before_it_builds_a_client(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(intake, "_alpaca_client", lambda env: (_ for _ in ()).throw(AssertionError("built")))
    code = cli.main(["--symbols", "BTC/USD", "--start", "2024-11-25", "--end", "2024-12-03"], root=tmp_path,
                    env_file=tmp_path / "none.env")
    assert code == 2 and "REFUSED" in capsys.readouterr().err
    assert not folder(tmp_path).exists()


@pytest.mark.parametrize("symbol", ["BTC/USDT", "BTCUSD", "btc/usd", "BTC/USD\n", "../x/USD", "ETH/BTC", "", "A B/USD"])
def test_only_coin_slash_usd_symbols_are_taken(tmp_path, symbol):
    with pytest.raises(IntakeError, match="symbol"):
        go(tmp_path, MustNotBeCalled(), symbols=[symbol])


def test_an_output_folder_outside_the_crypto_folder_is_refused(tmp_path):
    for out in (tmp_path / "data" / "intraday", tmp_path / "data" / "sealed", tmp_path / "elsewhere"):
        with pytest.raises(IntakeError, match="outside"):
            go(tmp_path, MustNotBeCalled(), out_dir=out)
    link = tmp_path / "data" / "intraday" / "crypto"
    link.parent.mkdir(parents=True)
    link.symlink_to(tmp_path / "elsewhere")
    (tmp_path / "elsewhere").mkdir()
    with pytest.raises(IntakeError, match="outside"):
        go(tmp_path, MustNotBeCalled())


def test_start_after_end_and_a_bad_timeframe_are_refused(tmp_path):
    with pytest.raises(IntakeError, match="after end"):
        go(tmp_path, MustNotBeCalled(), start=END, end=START)
    with pytest.raises(IntakeError, match="timeframe"):
        intake.check_request("BTC/USD", START, END, folder(tmp_path), tmp_path, timeframe="1Min")


# ---- the probe ---------------------------------------------------------------------------------------------

@pytest.mark.parametrize("kind", ["empty", "refused"])
def test_an_empty_or_refused_probe_stops_with_no_further_call(tmp_path, kind):
    c = Fake(empty=kind == "empty", refuse=kind == "refused")
    with pytest.raises(ProbeRefused) as e:
        go(tmp_path, c)
    assert len(c.requests) == 1 and c.requests[0]["start"] == c.requests[0]["end"] == intake.PROBE_DAY
    assert c.requests[0]["symbol"] == "BTC/USD" and c.requests[0]["timeframe"] == "5Min"
    assert "secret" not in str(e.value)
    m = json.loads((folder(tmp_path) / "manifest.json").read_text())
    assert m["probe"]["answer"] == kind and m["files"] == {}
    assert sorted(p.name for p in folder(tmp_path).iterdir()) == ["manifest.json"]
    if kind == "refused":
        assert m["probe"]["error_type"] == "RuntimeError" and "secret" not in json.dumps(m)


def test_the_command_exits_2_on_a_refused_probe(tmp_path, capsys):
    code = cli.main(["--symbols", "BTC/USD", "--start", "2024-11-25"], client=Fake(empty=True),
                    request_builder=rb, root=tmp_path)
    assert code == 2 and "STOPPED" in capsys.readouterr().err


def test_the_probe_then_the_first_bar_then_the_coins(tmp_path):
    c = Fake()
    res = go(tmp_path, c, symbols=["BTC/USD", "ETH/USD"])
    assert c.requests[0] == rb("BTC/USD", intake.PROBE_DAY, intake.PROBE_DAY)
    assert c.requests[1] == rb("BTC/USD", intake.HISTORY_START, intake.CUTOFF, "5Min", 1)
    assert [r["symbol"] for r in c.requests[2:]] == ["BTC/USD", "ETH/USD"]
    assert res["probe"]["answer"] == "served" and res["first_5min_date"]["BTC/USD"] == "2021-01-04"
    assert sorted(res["files"]) == ["BTC-USD_5min.csv", "ETH-USD_5min.csv"]
    assert all(r["end"] <= holdout.TUNING_END for r in c.requests)


# ---- fetch, write, validate, load --------------------------------------------------------------------------

def test_a_fetch_writes_the_grid_file_and_a_meta_file_that_load_reads_back(tmp_path):
    go(tmp_path, Fake())
    p = intake.path_of("BTC/USD", folder(tmp_path))
    rows = intake.load_5min(p)
    assert len(rows) == 2 * 288 and rows[0].dt == datetime(2024, 11, 25, 0, 0) and rows[-1].dt == datetime(2024, 11, 26, 23, 55)
    assert p.read_text().splitlines()[:2] == ["datetime,open,high,low,close,volume", "2024-11-25 00:00,100,101,99,100.5,1000"]
    meta = json.loads(Path(str(p)[:-4] + ".meta.json").read_text())
    assert meta["symbol"] == "BTC/USD" and meta["timeframe"] == "5Min" and meta["row_count"] == 576
    assert meta["first_bar"] == "2024-11-25 00:00" and meta["last_bar"] == "2024-11-26 23:55" and meta["gap_slots"] == 0
    assert meta["csv_sha256"] == hashlib.sha256(p.read_bytes()).hexdigest() and meta["fetched_at_utc"] and meta["location"]
    assert intake.verify_folder(folder(tmp_path))["files"]["BTC-USD_5min.csv"]["rows"] == 576


def test_a_gap_is_counted_and_never_filled(tmp_path):
    go(tmp_path, Fake(skip=(10, 11, 100)))
    p = intake.path_of("BTC/USD", folder(tmp_path))
    assert len(intake.load_5min(p)) == 2 * 285
    assert json.loads(Path(str(p)[:-4] + ".meta.json").read_text())["gap_slots"] == 6
    assert intake.verify_folder(folder(tmp_path))["files"]["BTC-USD_5min.csv"]["gap_slots"] == 6


def test_a_bar_dated_after_the_end_is_dropped_and_noted_and_a_bar_after_the_cutoff_never_gets_in(tmp_path):
    late = b5(date(2024, 12, 3), 0, 0)
    go(tmp_path, Fake(extra=[late]), end=date(2024, 12, 2), start=date(2024, 12, 1))
    p = intake.path_of("BTC/USD", folder(tmp_path))
    rows = intake.load_5min(p)
    assert rows[-1].dt == datetime(2024, 12, 2, 23, 55)
    assert "dropped 1 bar(s) dated outside" in json.loads(Path(str(p)[:-4] + ".meta.json").read_text())["notes"][0]


def test_an_off_grid_bar_in_a_fetch_fails_and_writes_nothing(tmp_path):
    odd = NS(timestamp=datetime(2024, 11, 26, 12, 3, tzinfo=UTC), open=1.0, high=2.0, low=1.0, close=1.5, volume=1)
    with pytest.raises(IntakeError, match="grid"):
        go(tmp_path, Fake(extra=[odd]))
    assert not intake.path_of("BTC/USD", folder(tmp_path)).exists()


def test_a_coin_with_no_bars_is_recorded_and_the_rest_are_fetched(tmp_path):
    res = go(tmp_path, Fake(only={"BTC/USD", "ETH/USD"}), symbols=["BTC/USD", "NEWCOIN/USD", "ETH/USD"])
    assert sorted(res["files"]) == ["BTC-USD_5min.csv", "ETH-USD_5min.csv"] and list(res["no_bars"]) == ["NEWCOIN/USD"]
    assert not intake.path_of("NEWCOIN/USD", folder(tmp_path)).exists()


def test_a_failed_fetch_stops_and_names_the_type_only(tmp_path):
    class Dies(Fake):
        def get_crypto_bars(self, req):
            if req["symbol"] == "ETH/USD":
                raise ValueError("secret detail")
            return super().get_crypto_bars(req)
    with pytest.raises(IntakeError) as e:
        go(tmp_path, Dies(), symbols=["BTC/USD", "ETH/USD"])
    assert "ValueError" in str(e.value) and "secret" not in str(e.value)
    assert intake.path_of("BTC/USD", folder(tmp_path)).exists()       # what was stored is kept


def test_a_stored_pair_is_verified_and_skipped_never_overwritten(tmp_path):
    go(tmp_path, Fake())
    p = intake.path_of("BTC/USD", folder(tmp_path))
    before = p.read_bytes()
    c = Fake()
    go(tmp_path, c, symbols=["BTC/USD", "ETH/USD"])
    assert p.read_bytes() == before
    assert [r["symbol"] for r in c.requests[1:]] == ["ETH/USD"]      # the first-bar date is already in the manifest
    Path(str(p)[:-4] + ".meta.json").unlink()
    with pytest.raises(IntakeError, match="only one"):
        go(tmp_path, MustNotBeCalled())


def write_file(tmp_path, body, rows=None, sha=None):
    """A data file and a meta file with the right hash, holding `body` (CSV text after the header)."""
    folder(tmp_path).mkdir(parents=True, exist_ok=True)
    p = folder(tmp_path) / "TST-USD_5min.csv"
    data = ("datetime,open,high,low,close,volume\n" + body).encode()
    p.write_bytes(data)
    n = len([x for x in body.splitlines() if x])
    meta = {"csv_sha256": sha or hashlib.sha256(data).hexdigest(), "row_count": n if rows is None else rows}
    Path(str(p)[:-4] + ".meta.json").write_text(json.dumps(meta))
    return p


GOOD = "2024-11-25 00:00,1,2,1,1.5,10\n2024-11-25 00:05,1,2,1,1.5,10\n"


def test_the_good_file_loads(tmp_path):
    assert len(intake.load_5min(write_file(tmp_path, GOOD))) == 2


@pytest.mark.parametrize("body,word", [
    ("2024-11-25 00:03,1,2,1,1.5,10\n", "grid"),                                   # off the grid
    ("2024-11-25 00:00,1,2,1,1.5,10\n2024-11-25 00:00,1,2,1,1.5,10\n", "ascending"),   # a repeat
    ("2024-11-25 00:05,1,2,1,1.5,10\n2024-11-25 00:00,1,2,1,1.5,10\n", "ascending"),   # descending
    ("2024-12-03 00:00,1,2,1,1.5,10\n", "after 2024-12-02"),                         # past the date
    ("2025-01-01 00:00,1,2,1,1.5,10\n", "after 2024-12-02"),
    ("2024-11-25 00:00,0,2,1,1.5,10\n", "positive"),
    ("2024-11-25 00:00,1,2,-1,1.5,10\n", "positive"),
    ("2024-11-25 00:00,1,nan,1,1.5,10\n", "positive"),
    ("2024-11-25 00:00,1,inf,1,1.5,10\n", "positive"),
    ("2024-11-25 00:00,1,1,2,1.5,10\n", "below low"),
    ("2024-11-25 00:00,1,2,1,1.5,-1\n", "volume"),
    ("2024-11-25 00:00,1,2,1,1.5,nan\n", "volume"),
    ("2024-11-25 24:00,1,2,1,1.5,10\n", "unparseable"),                             # past 23:55
    ("2024-11-25 00:00,1,2,1,1.5\n", "unparseable"),
])
def test_a_bad_stored_file_fails_on_load(tmp_path, body, word):
    with pytest.raises(IntakeError, match=word):
        intake.load_5min(write_file(tmp_path, body))


def test_a_changed_file_or_count_or_header_or_missing_meta_fails_on_load(tmp_path):
    with pytest.raises(IntakeError, match="sha256"):
        intake.load_5min(write_file(tmp_path, GOOD, sha="0" * 64))
    with pytest.raises(IntakeError, match="row_count"):
        intake.load_5min(write_file(tmp_path, GOOD, rows=3))
    p = write_file(tmp_path, GOOD)
    p.write_bytes(p.read_bytes().replace(b"datetime", b"date"))
    with pytest.raises(IntakeError):
        intake.load_5min(p)
    Path(str(p)[:-4] + ".meta.json").unlink()
    with pytest.raises(IntakeError, match="meta"):
        intake.load_5min(p)


def test_verify_folder_catches_a_changed_file(tmp_path):
    go(tmp_path, Fake())
    p = intake.path_of("BTC/USD", folder(tmp_path))
    p.write_bytes(p.read_bytes() + b"\n")
    with pytest.raises(IntakeError, match="sha256"):
        intake.verify_folder(folder(tmp_path))


# ---- the real request class (alpaca-py is only imported here, and forgotten after) -------------------------

@pytest.mark.skipif(importlib.util.find_spec("alpaca") is None, reason="alpaca-py is not installed")
def test_the_real_request_is_a_crypto_five_minute_request_ending_at_the_last_second_of_the_cutoff():
    from alpaca.data.requests import CryptoBarsRequest
    req = intake._alpaca_request("BTC/USD", date(2021, 1, 1), holdout.TUNING_END)
    assert isinstance(req, CryptoBarsRequest) and req.symbol_or_symbols == "BTC/USD"
    assert req.timeframe.amount == 5 and req.timeframe.unit.value == "Min"
    naive_utc = lambda t: t.astimezone(UTC).replace(tzinfo=None) if t.tzinfo else t     # alpaca-py stores UTC without a zone
    assert naive_utc(req.start) == datetime(2021, 1, 1, 0, 0) and naive_utc(req.end) == datetime(2024, 12, 2, 23, 59, 59)
    assert intake._alpaca_request("BTC/USD", START, END, "5Min", 1).limit == 1
    with pytest.raises(AssertionError):
        intake._alpaca_request("BTC/USD", START, date(2024, 12, 3))


def test_importing_the_intake_and_the_command_does_not_import_alpaca():
    code = ("import sys; sys.path.insert(0, %r); sys.path.insert(0, %r); import engine.intraday.crypto_intake, "
            "crypto_intraday_fetch; assert not [m for m in sys.modules if m == 'alpaca' or m.startswith('alpaca.')]"
            % (str(ROOT), str(ROOT / "scripts")))
    assert subprocess.run([sys.executable, "-c", code], capture_output=True).returncode == 0


# ---- PacedClient forwards get_crypto_bars, and the stock call is as it was --------------------------------

def test_the_paced_client_forwards_crypto_bars_behind_the_pacer_and_retries():
    calls, slept = [], []

    class Flaky:
        def get_crypto_bars(self, req):
            calls.append(req)
            if len(calls) < 3:
                raise ValueError("secret-looking text")
            return NS(data={"BTC/USD": [1, 2, 3]})

    pacer = run.Pacer(1000, lambda: 0.0, lambda s: None)
    got = run.PacedClient(Flaky(), pacer, retries=3, sleep=slept.append).get_crypto_bars("req")
    assert got.data == {"BTC/USD": [1, 2, 3]} and calls == ["req"] * 3 and slept == [2, 4] and pacer.requests == 3
    calls.clear()

    class Bad:
        def get_crypto_bars(self, req):
            calls.append(1)
            raise ValueError("secret-looking text")
    with pytest.raises(run.FetchStop) as e:
        run.PacedClient(Bad(), run.Pacer(1000, lambda: 0.0, lambda s: None), retries=2, sleep=lambda s: None).get_crypto_bars({})
    assert len(calls) == 3 and "ValueError" in str(e.value) and "secret" not in str(e.value)
    with pytest.raises(ValueError):                      # retries=0 re-raises the provider's own exception
        run.PacedClient(Bad(), run.Pacer(1000, lambda: 0.0, lambda s: None), retries=0).get_crypto_bars({})


def test_the_paced_client_stock_call_is_unchanged():
    seen = []

    class Stock:
        def get_stock_bars(self, req):
            seen.append(req)
            return NS(data={"AAPL": list(range(25000))})

        def get_crypto_bars(self, req):
            raise AssertionError("the stock call must not touch the crypto method")

    pacer = run.Pacer(60, lambda: 0.0, lambda s: None)
    res = run.PacedClient(Stock(), pacer).get_stock_bars("q")
    assert seen == ["q"] and len(res.data["AAPL"]) == 25000 and pacer.requests == 1 and pacer.pages == 3


# ---- static: no order path, no sealed or forward path, writes only the crypto folder ---------------------

def _strings(path):
    tree = ast.parse(Path(path).read_text(encoding="utf-8"))
    docs = {id(n.body[0].value) for n in ast.walk(tree)
            if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef)) and n.body and isinstance(n.body[0], ast.Expr)
            and isinstance(getattr(n.body[0], "value", None), ast.Constant)}
    return [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs]


@pytest.mark.parametrize("rel", ["engine/intraday/crypto_intake.py", "scripts/crypto_intraday_fetch.py"])
def test_the_new_files_name_no_sealed_or_forward_path_and_no_order_path(rel):
    text = (ROOT / rel).read_text(encoding="utf-8")
    assert not [s for s in _strings(ROOT / rel) if "sealed" in s or "forward" in s or "holdout.csv" in s]
    mods = set()
    for n in ast.walk(ast.parse(text)):
        if isinstance(n, ast.Import):
            mods |= {a.name for a in n.names}
        elif isinstance(n, ast.ImportFrom):
            mods |= {n.module or ""} | {f"{n.module}.{a.name}" for a in n.names}
    for bad in ("engine.alpaca_adapter", "engine.ledger_branch", "engine.trials", "daily_paper_run"):
        assert not any(m == bad or m.startswith(bad + ".") for m in mods), bad
    for call in ("submit_order", "cancel_order", "MarketOrderRequest", "LimitOrderRequest"):
        assert call not in text


def test_the_crypto_folder_is_ignored_by_git():
    r = subprocess.run(["git", "check-ignore", "-q", "data/intraday/crypto/BTC-USD_5min.csv"], cwd=ROOT)
    assert r.returncode == 0
    assert "data/intraday/crypto/" in (ROOT / ".gitignore").read_text().splitlines()

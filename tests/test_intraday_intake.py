"""Spec 29, chunk 29.1 (A1, A2): the intraday intake. Fake clients only: no network, no keys, made-up bars."""
import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace as NS
from zoneinfo import ZoneInfo

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import intraday_fetch as cli  # noqa: E402

from engine.intraday import intake  # noqa: E402
from engine.intraday.intake import IntakeError, ProbeRefused  # noqa: E402

NY = ZoneInfo("America/New_York")
START, END = date(2024, 11, 25), date(2024, 11, 26)


def rb(symbol, start, end, timeframe, feed, adjustment, limit=None):
    return {"symbol": symbol, "start": start, "end": end, "timeframe": timeframe, "feed": feed,
            "adjustment": adjustment, "limit": limit}


def b5(day, hh, mm, price=100.0):
    ts = datetime(day.year, day.month, day.day, hh, mm, tzinfo=NY).astimezone(timezone.utc)
    return NS(timestamp=ts, open=price, high=price + 1, low=price - 1, close=price + 0.5, volume=1000)


def session(day, price=100.0, extended=True):
    bars = [b5(day, 9 + (30 + 5 * i) // 60, (30 + 5 * i) % 60, price + i * 0.01) for i in range(78)]
    if extended:                       # SIP also serves pre- and after-hours bars; the intake drops them
        bars = [b5(day, 8, 0), b5(day, 4, 5)] + bars + [b5(day, 16, 0)]
    return sorted(bars, key=lambda b: b.timestamp)


def daily(day, price=100.0):
    return NS(timestamp=datetime(day.year, day.month, day.day, 5, tzinfo=timezone.utc), open=price,
              high=price + 1, low=price - 1, close=price + 0.5, volume=5000)


class Fake:
    """Serves bars by timeframe; refuses a feed named in `refuse`; records every request."""
    def __init__(self, refuse=(), empty=False):
        self.requests, self.refuse, self.empty = [], set(refuse), empty

    def get_stock_bars(self, req):
        self.requests.append(req)
        if req["feed"] in self.refuse:
            raise RuntimeError("subscription does not permit querying recent SIP data")
        if self.empty:
            return NS(data={})
        sym = req["symbol"]
        if req["timeframe"] == "1Day":
            days = [START + timedelta(n) for n in range((req["end"] - req["start"]).days + 1)]
            return NS(data={sym: [daily(d) for d in days if d.weekday() < 5]})
        if req["limit"] == 1:
            return NS(data={sym: [b5(date(2016, 1, 4), 9, 30)]})
        days = [req["start"] + timedelta(n) for n in range((req["end"] - req["start"]).days + 1)]
        return NS(data={sym: [x for d in days if d.weekday() < 5 for x in session(d)]})


class MustNotBeCalled:
    def get_stock_bars(self, req):
        raise AssertionError("the client was called")


def run(tmp_path, client, **kw):
    args = dict(symbols=["SPY"], start=START, end=END, timeframes=("5Min", "1Day"), feed="sip",
                client=client, request_builder=rb, root=tmp_path,
                now=datetime(2026, 12, 9, tzinfo=timezone.utc))
    args.update(kw)
    return intake.run_intake(**args)


# ---- A1: refused before any client call -------------------------------------------------------------

def test_end_after_the_cutoff_raises_before_the_client_is_touched(tmp_path):
    with pytest.raises(IntakeError, match="2024-12-02"):
        run(tmp_path, MustNotBeCalled(), end=date(2024, 12, 3))


def test_the_cutoff_day_itself_is_allowed_by_the_check(tmp_path):
    intake.check_request("SPY", START, date(2024, 12, 2), "5Min", "sip", tmp_path / "data" / "intraday", tmp_path)


@pytest.mark.parametrize("tf", ["1Min", "15Min", "1Hour", "5min", "", None])
def test_other_timeframes_are_refused_before_the_client(tmp_path, tf):
    with pytest.raises(IntakeError, match="timeframe"):
        run(tmp_path, MustNotBeCalled(), timeframes=(tf,))


def test_a_feed_other_than_sip_needs_the_owner_flag(tmp_path):
    with pytest.raises(IntakeError, match="feed"):
        run(tmp_path, MustNotBeCalled(), feed="iex")
    with pytest.raises(IntakeError, match="feed"):
        run(tmp_path, MustNotBeCalled(), feed="iex", allow_feed="otc")      # the flag names another feed
    intake.check_request("SPY", START, END, "5Min", "iex", tmp_path / "data" / "intraday", tmp_path, allow_feed="iex")


def test_an_unknown_feed_is_refused_even_when_named(tmp_path):
    with pytest.raises(IntakeError, match="feed"):
        run(tmp_path, MustNotBeCalled(), feed="nasdaq", allow_feed="nasdaq")


@pytest.mark.parametrize("sub", ["data/raw", "results/intraday", "..", "../elsewhere", "data/intraday/../raw"])
def test_an_output_folder_outside_data_intraday_is_refused(tmp_path, sub):
    with pytest.raises(IntakeError, match="output"):
        run(tmp_path, MustNotBeCalled(), out_dir=tmp_path / sub)


def test_a_symlink_out_of_the_folder_is_refused(tmp_path):
    (tmp_path / "data").mkdir()
    (tmp_path / "elsewhere").mkdir()
    (tmp_path / "data" / "intraday").symlink_to(tmp_path / "elsewhere")
    with pytest.raises(IntakeError, match="output"):
        run(tmp_path, MustNotBeCalled())


@pytest.mark.parametrize("sym", ["../x", "spy", "A B", "", "SPY/USD", "TOOLONGNAME"])
def test_a_symbol_that_could_name_a_path_is_refused(tmp_path, sym):
    with pytest.raises(IntakeError, match="symbol"):
        run(tmp_path, MustNotBeCalled(), symbols=[sym])


def test_start_after_end_is_refused(tmp_path):
    with pytest.raises(IntakeError, match="start"):
        run(tmp_path, MustNotBeCalled(), start=date(2024, 11, 27), end=date(2024, 11, 26))


def test_missing_keys_stop_the_intake_before_any_client_exists(tmp_path):
    with pytest.raises(IntakeError, match="APCA_API_KEY_ID"):
        intake.run_intake(["SPY"], START, END, ("5Min",), "sip", env={}, root=tmp_path)


# ---- A2: the probe ---------------------------------------------------------------------------------

def test_a_fake_that_refuses_sip_stops_the_intake_after_one_call(tmp_path):
    fake = Fake(refuse={"sip"})
    with pytest.raises(ProbeRefused, match="SIP"):
        run(tmp_path, fake)
    assert len(fake.requests) == 1
    assert fake.requests[0]["feed"] == "sip" and fake.requests[0]["symbol"] == "SPY"
    assert fake.requests[0]["timeframe"] == "5Min"
    assert fake.requests[0]["end"] <= date(2024, 12, 2)
    assert not list((tmp_path / "data" / "intraday").glob("*.csv"))       # nothing fetched, on no feed
    m = json.loads((tmp_path / "data" / "intraday" / "manifest.json").read_text())
    assert m["probe"]["answer"] == "refused" and m["probe"]["feed"] == "sip"
    assert m["probe"]["date"] <= "2024-12-02" and m["files"] == {}


def test_an_empty_probe_answer_is_a_refusal_too(tmp_path):
    fake = Fake(empty=True)
    with pytest.raises(ProbeRefused):
        run(tmp_path, fake)
    assert len(fake.requests) == 1
    m = json.loads((tmp_path / "data" / "intraday" / "manifest.json").read_text())
    assert m["probe"]["answer"] == "empty"


def test_the_probe_message_names_no_fallback_and_no_secret(tmp_path):
    with pytest.raises(ProbeRefused) as e:
        run(tmp_path, Fake(refuse={"sip"}))
    msg = str(e.value)
    assert "nothing was fetched" in msg.lower() and "owner" in msg and "subscription does not permit" not in msg


def test_a_fake_that_serves_sip_lets_the_intake_go_on_and_records_the_probe(tmp_path):
    fake = Fake()
    res = run(tmp_path, fake)
    assert all(r["feed"] == "sip" for r in fake.requests)
    m = json.loads((tmp_path / "data" / "intraday" / "manifest.json").read_text())
    assert m["probe"]["answer"] == "served" and m["probe"]["bars"] > 0
    assert m["first_5min_date"] == {"SPY": "2016-01-04"}
    assert set(m["files"]) == {"SPY_5min.csv", "SPY_1day.csv"}
    assert res["probe"]["answer"] == "served"


def test_the_probe_is_the_first_request_of_the_run(tmp_path):
    fake = Fake()
    run(tmp_path, fake)
    assert fake.requests[0]["end"] - fake.requests[0]["start"] <= timedelta(days=1)
    assert fake.requests[0]["end"] < date(2024, 12, 3)


# ---- A2: files, meta, manifest, validation ----------------------------------------------------------

def test_each_file_has_a_meta_and_the_manifest_holds_the_hash(tmp_path):
    run(tmp_path, Fake())
    d = tmp_path / "data" / "intraday"
    meta = json.loads((d / "SPY_5min.meta.json").read_text())
    assert meta["symbol"] == "SPY" and meta["feed"] == "sip" and meta["timeframe"] == "5Min"
    assert meta["adjustment"] == "split" and meta["row_count"] == 78 * 2
    assert meta["first_bar"] == "2024-11-25 09:30" and meta["last_bar"] == "2024-11-26 15:55"
    assert any("outside" in n for n in meta["notes"])
    m = json.loads((d / "manifest.json").read_text())
    assert m["files"]["SPY_5min.csv"]["sha256"] == meta["csv_sha256"]
    assert (d / "SPY_5min.csv").read_text().splitlines()[0] == "datetime,open,high,low,close,volume"
    assert (d / "SPY_5min.csv").read_text().splitlines()[1].startswith("2024-11-25 09:30,")
    assert json.loads((d / "SPY_1day.meta.json").read_text())["timeframe"] == "1Day"
    assert (d / "SPY_1day.csv").read_text().splitlines()[0] == "date,open,high,low,close,volume"
    intake.verify_folder(d)


def test_a_second_run_does_not_overwrite(tmp_path):
    run(tmp_path, Fake())
    with pytest.raises(IntakeError, match="already exists"):
        run(tmp_path, Fake())


def test_the_request_asks_for_split_adjusted_sip(tmp_path):
    fake = Fake()
    run(tmp_path, fake)
    assert {r["adjustment"] for r in fake.requests} == {"split"}


def _stored(tmp_path):
    run(tmp_path, Fake(), timeframes=("5Min",))
    return tmp_path / "data" / "intraday" / "SPY_5min.csv"


def _rewrite(path, fn, fix_meta=True):
    lines = path.read_text().splitlines()
    lines = fn(lines)
    path.write_text("\n".join(lines) + "\n")
    if fix_meta:                                      # keep the hash honest so the rule itself is what fails
        import hashlib
        mp = path.with_name(path.stem + ".meta.json")
        meta = json.loads(mp.read_text())
        meta["csv_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        meta["row_count"] = len(lines) - 1
        mp.write_text(json.dumps(meta))


def test_a_good_file_loads(tmp_path):
    p = _stored(tmp_path)
    rows = intake.load_5min(p)
    assert len(rows) == 156 and rows[0].dt == datetime(2024, 11, 25, 9, 30)


@pytest.mark.parametrize("name,mutate,match", [
    ("descending", lambda ls: [ls[0], ls[2], ls[1]] + ls[3:], "ascending"),
    ("duplicate", lambda ls: ls[:2] + [ls[1]] + ls[2:], "ascending"),
    ("zero price", lambda ls: [ls[0], ls[1].replace(",100,101,", ",0,101,", 1)] + ls[2:], "positive"),
    ("off grid", lambda ls: [ls[0], ls[1].replace("09:30", "09:32")] + ls[2:], "5-minute"),
    ("before the open", lambda ls: [ls[0], ls[1].replace("09:30", "09:25")] + ls[2:], "09:30"),
    ("the 16:00 bar", lambda ls: ls[:-1] + [ls[-1].replace("15:55", "16:00")], "16:00"),
    ("after cutoff", lambda ls: ls[:-1] + [ls[-1].replace("2024-11-26 15:55", "2024-12-03 15:55")], "2024-12-02"),
    ("high below low", lambda ls: [ls[0], "2024-11-25 09:30,100,99,101,100,5"] + ls[2:], "high"),
    ("bad number", lambda ls: [ls[0], ls[1].replace(",100,101,", ",abc,101,", 1)] + ls[2:], "unparseable"),
])
def test_validation_fails_closed_on_load(tmp_path, name, mutate, match):
    p = _stored(tmp_path)
    _rewrite(p, mutate)
    with pytest.raises(IntakeError, match=match):
        intake.load_5min(p)


def test_a_changed_byte_fails_the_hash_on_load(tmp_path):
    p = _stored(tmp_path)
    _rewrite(p, lambda ls: ls[:1] + [ls[1].replace(",1000", ",1001")] + ls[2:], fix_meta=False)
    with pytest.raises(IntakeError, match="sha256"):
        intake.load_5min(p)


def test_a_missing_meta_fails_closed(tmp_path):
    p = _stored(tmp_path)
    p.with_name("SPY_5min.meta.json").unlink()
    with pytest.raises(IntakeError, match="meta"):
        intake.load_5min(p)


def test_a_wrong_header_fails_closed(tmp_path):
    p = _stored(tmp_path)
    _rewrite(p, lambda ls: ["date,open,high,low,close,volume"] + ls[1:])
    with pytest.raises(IntakeError, match="header"):
        intake.load_5min(p)


def test_the_folder_check_catches_a_file_that_changed_since_the_manifest(tmp_path):
    p = _stored(tmp_path)
    _rewrite(p, lambda ls: ls[:1] + [ls[1].replace(",1000", ",1001")] + ls[2:])   # meta fixed, manifest not
    with pytest.raises(IntakeError, match="manifest"):
        intake.verify_folder(p.parent)


def test_the_folder_check_needs_a_manifest(tmp_path):
    (tmp_path / "x").mkdir()
    with pytest.raises(IntakeError, match="manifest"):
        intake.verify_folder(tmp_path / "x")


def test_daily_files_load_and_refuse_a_date_after_the_cutoff(tmp_path):
    run(tmp_path, Fake())
    p = tmp_path / "data" / "intraday" / "SPY_1day.csv"
    assert intake.load_daily(p)
    _rewrite(p, lambda ls: ls + ["2024-12-03,100,101,99,100,5"])
    with pytest.raises(IntakeError, match="2024-12-02"):
        intake.load_daily(p)


def test_an_intake_with_nothing_inside_regular_hours_is_refused(tmp_path):
    class OnlyPre(Fake):
        def get_stock_bars(self, req):
            if req["limit"] == 1 or req["timeframe"] != "5Min" or req["start"] == req["end"]:
                return super().get_stock_bars(req)
            return NS(data={"SPY": [b5(START, 8, 0)]})
    with pytest.raises(IntakeError, match="regular-hours"):
        run(tmp_path, OnlyPre(), timeframes=("5Min",))


def test_no_order_module_is_imported():
    src = (ROOT / "engine" / "intraday" / "intake.py").read_text()
    for name in ("alpaca_adapter", "ledger_branch", "submit_order", "TradingClient"):
        assert name not in src


# ---- the command ------------------------------------------------------------------------------------

def test_cli_probe_refused_exits_nonzero_and_says_so(tmp_path, capsys):
    code = cli.main(["--start", "2024-11-25", "--end", "2024-11-26"], client=Fake(refuse={"sip"}),
                    request_builder=rb, root=tmp_path)
    out = capsys.readouterr()
    assert code != 0 and "SIP" in out.err + out.out


def test_cli_refuses_a_date_after_the_cutoff_without_a_client(tmp_path, capsys):
    code = cli.main(["--start", "2024-11-25", "--end", "2024-12-03"], client=MustNotBeCalled(),
                    request_builder=rb, root=tmp_path)
    assert code != 0 and "2024-12-02" in capsys.readouterr().err


def test_cli_writes_the_folder(tmp_path, capsys):
    code = cli.main(["--start", "2024-11-25", "--end", "2024-11-26", "--symbols", "SPY"], client=Fake(),
                    request_builder=rb, root=tmp_path)
    assert code == 0
    assert (tmp_path / "data" / "intraday" / "SPY_5min.csv").exists()


def test_cli_feed_flag_is_the_only_way_to_another_feed(tmp_path, capsys):
    argv = ["--start", "2024-11-25", "--end", "2024-11-26", "--feed", "iex"]
    assert cli.main(argv, client=MustNotBeCalled(), request_builder=rb, root=tmp_path) != 0
    assert cli.main(argv + ["--allow-feed", "iex"], client=Fake(), request_builder=rb, root=tmp_path) == 0


# ---- hd-data: early closes (A?hd-close) and the symbol full match (A?hd-refuse) ----------------------

EARLY_DAYS = [date(2023, 11, 24), date(2024, 7, 3), date(2024, 11, 29)]   # in the window (on or before 2024-12-02)


class OneDay(Fake):
    """Serves a full 09:30 to 15:55 session plus a 13:05 bar for one day (and extended-hours bars)."""
    def __init__(self, day):
        super().__init__()
        self.day = day

    def get_stock_bars(self, req):
        if req["timeframe"] == "5Min" and req["limit"] != 1 and req["start"] == self.day:
            self.requests.append(req)
            return NS(data={req["symbol"]: session(self.day)})
        return super().get_stock_bars(req)


def _early_run(tmp_path, day):
    pytest.importorskip("exchange_calendars")
    run(tmp_path, OneDay(day), start=day, end=day, timeframes=("5Min",),
        request_builder=rb)
    return tmp_path / "data" / "intraday" / "SPY_5min.csv"


@pytest.mark.parametrize("day", EARLY_DAYS)
def test_an_early_close_day_keeps_only_bars_before_one_pm_and_counts_the_rest(tmp_path, day):
    p = _early_run(tmp_path, day)
    rows = intake.load_5min(p)
    assert len(rows) == 42
    assert rows[0].dt.strftime("%H:%M") == "09:30" and rows[-1].dt.strftime("%H:%M") == "12:55"
    notes = json.loads(p.with_name("SPY_5min.meta.json").read_text())["notes"]
    assert any("1:00 pm" in n and "36" in n for n in notes)       # 13:00 to 15:55 is 36 bars


def test_a_regular_day_still_keeps_78_bars(tmp_path):
    pytest.importorskip("exchange_calendars")
    run(tmp_path, OneDay(date(2024, 11, 26)), start=date(2024, 11, 26), end=date(2024, 11, 26),
        timeframes=("5Min",))
    assert len(intake.load_5min(tmp_path / "data" / "intraday" / "SPY_5min.csv")) == 78


@pytest.mark.parametrize("day", EARLY_DAYS)
def test_a_load_fails_on_a_bar_at_or_after_the_early_close(tmp_path, day):
    p = _early_run(tmp_path, day)
    last = f"{day} 12:55"
    _rewrite(p, lambda ls: ls + [ls[-1].replace(last, f"{day} 13:05")])
    with pytest.raises(IntakeError, match="1:00 pm|13:00"):
        intake.load_5min(p)


@pytest.mark.parametrize("sym", ["SPY\n", "SPY\n\n", "\nSPY"])
def test_a_symbol_with_a_newline_is_refused_by_the_full_match(tmp_path, sym):
    with pytest.raises(IntakeError, match="symbol"):
        intake.check_request(sym, START, END, "5Min", "sip", tmp_path / "data" / "intraday", tmp_path)


def test_2024_12_24_is_an_early_close_day_but_is_past_the_cutoff_so_it_is_refused(tmp_path):
    pytest.importorskip("exchange_calendars")
    day = date(2024, 12, 24)
    assert day in intake.early_close_days(date(2024, 12, 1), date(2024, 12, 31))
    with pytest.raises(IntakeError, match="2024-12-02"):
        run(tmp_path, MustNotBeCalled(), start=day, end=day)


def test_the_early_close_days_of_the_window_come_from_the_calendar():
    pytest.importorskip("exchange_calendars")
    got = intake.early_close_days(date(2024, 1, 1), date(2024, 12, 2))
    assert {date(2024, 7, 3), date(2024, 11, 29)} <= got and date(2024, 11, 26) not in got

"""40.?weekly-ny-dates: the weekly reader picks each track's day files by the date that track names them with.

The stock pot and the options pot work in New York days; the crypto pot in UTC days. The call logs are named by the UTC
date a call started on (engine/*/calllog.py), the stock pot's candidates file by the UTC date of seen_utc, everything else
by the New York date (analytics, the options pot's candidates, stamps and traces) or, for the crypto pot, the UTC date.
The week here is 2026-W50: Saturday 2026-12-05 to Friday 2026-12-11, whose edge on Sunday evening New York is
Monday 2026-12-07 00:00 UTC (EST, UTC-5).
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pytest  # noqa: E402

from engine import analytics_shapes as shapes  # noqa: E402
from scripts.weekly import analytics_blocks, coin_track, options_track, stock_track  # noqa: E402

FXS = shapes.FIXTURES
DAYS = ["2026-12-05", "2026-12-06", "2026-12-07", "2026-12-08", "2026-12-09", "2026-12-10", "2026-12-11"]


def _jl(rows):
    return "".join(json.dumps(r) + "\n" for r in rows)


def _w(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _call(start):
    return {**FXS["call"], "start_utc": start, "end_utc": start, "ms": 0}


def _cand(seen, symbol="AAA"):
    return {"kind": "candidate", "record": {**FXS["candidate"], "symbol": symbol, "seen_utc": seen}}


def _helper(symbol="AAA"):
    return {"kind": "helper", "record": {**FXS["helper"], "symbol": symbol}}


@pytest.fixture
def read(monkeypatch):
    """What a track's reader handed analytics_blocks.build."""
    got = {}
    monkeypatch.setattr(analytics_blocks, "build", lambda r: got.setdefault("read", r) and {})
    return got


def _call_files(res):
    _w(res / "calls" / "2026-12-05.jsonl", _jl([_call("2026-12-05T01:00:00Z")]))     # Friday 20:00 NY of the week before
    _w(res / "calls" / "2026-12-07.jsonl", _jl([_call("2026-12-07T00:30:00Z"),       # Sunday 19:30 NY
                                                _call("2026-12-07T15:00:00Z")]))     # Monday 10:00 NY
    _w(res / "calls" / "2026-12-12.jsonl", _jl([_call("2026-12-12T01:00:00Z"),       # Friday 20:00 NY, last day of the week
                                                _call("2026-12-12T15:00:00Z")]))     # Saturday 10:00 NY: the next week


def _keys(read_calls):
    return {d: len(v) for d, v in read_calls.items() if v}


@pytest.mark.parametrize("mod, sub", [(stock_track, "flatten"), (options_track, "guard")])
def test_a_new_york_pots_call_lines_go_to_the_new_york_date_of_their_start(tmp_path, read, mod, sub):
    res = tmp_path / "res"
    _call_files(res)
    _w(res / "calls" / sub / "2026-12-07.jsonl", _jl([_call("2026-12-07T00:45:00Z")]))      # the flatten or guard task
    mod.analytics(DAYS, res, None, None)
    calls = read["read"]["calls"]
    # Sunday evening NY (Monday UTC) is Sunday's; the next UTC day's Friday evening is Friday's; the week before's
    # Friday evening (Saturday UTC, in the week's own list) and the next week's Saturday are not this week's
    assert _keys(calls) == {"2026-12-06": 2, "2026-12-07": 1, "2026-12-11": 1}
    assert [c["start_utc"] for c in calls["2026-12-06"]] == ["2026-12-07T00:30:00Z", "2026-12-07T00:45:00Z"]
    assert read["read"]["sources"]["calls"]["dates"] == ["2026-12-05", "2026-12-07"]      # the day after the week is read, not counted


def test_the_crypto_pot_keeps_the_utc_date_of_the_file(tmp_path, read):
    res = tmp_path / "res"
    _call_files(res)
    coin_track.analytics(DAYS, res, None, None)
    calls = read["read"]["calls"]
    assert _keys(calls) == {"2026-12-05": 1, "2026-12-07": 2}      # a UTC pot: the file's date, and no day after the week


def test_the_stock_candidates_file_is_named_by_the_utc_date_and_read_by_the_new_york_date(tmp_path, read):
    res = tmp_path / "res"
    _w(res / "candidates" / "2026-12-07.jsonl", _jl([_cand("2026-12-07T00:30:00Z"), _helper(),     # Sunday evening NY
                                                     _cand("2026-12-07T15:00:00Z", "BBB")]))
    _w(res / "candidates" / "2026-12-12.jsonl", _jl([_cand("2026-12-12T01:00:00Z", "CCC"), _helper("CCC"),   # Friday evening NY
                                                     _cand("2026-12-12T15:00:00Z", "DDD"), _helper("DDD")]))   # next week
    _w(res / "candidates" / "2026-12-05.jsonl", _jl([_cand("2026-12-05T01:00:00Z", "EEE"), _helper("EEE")]))   # last week's
    stock_track.analytics(DAYS, res, None, None)
    r = read["read"]
    assert {d: [c["symbol"] for c in v] for d, v in r["candidates"].items() if v} == {
        "2026-12-06": ["AAA"], "2026-12-07": ["BBB"], "2026-12-11": ["CCC"]}
    assert {d: len(v) for d, v in r["helpers"].items() if v} == {"2026-12-06": 1, "2026-12-11": 1}
    assert r["sources"]["candidates"]["dates"] == ["2026-12-05", "2026-12-07"]


def test_the_options_candidates_file_is_named_by_the_new_york_date_and_read_by_that_name(tmp_path, read):
    res = tmp_path / "res"
    _w(res / "candidates" / "2026-12-06.jsonl", _jl([_cand("2026-12-07T00:30:00Z", "SPY")]))      # named for Sunday NY
    _w(res / "candidates" / "2026-12-12.jsonl", _jl([_cand("2026-12-12T15:00:00Z", "QQQ")]))      # a day past the week: not read
    options_track.analytics(DAYS, res, None, None)
    r = read["read"]
    assert {d: len(v) for d, v in r["candidates"].items() if v} == {"2026-12-06": 1}


@pytest.mark.parametrize("mod", [stock_track, options_track])
def test_the_new_york_dated_files_are_read_by_their_name(tmp_path, read, mod):
    """Analytics (and its departures and sold_early), stamps and traces are named by the New York date: no shift."""
    res = tmp_path / "res"
    _w(res / "analytics" / "2026-12-06.json", json.dumps({"trades": []}))
    _w(res / "stamps" / "2026-12-06.json", json.dumps(FXS["stamp"]))
    _w(res / "traces" / "2026-12-06.json", json.dumps(FXS["trace"]))
    _w(res / "analytics" / "2026-12-12.json", json.dumps({"trades": []}))
    mod.analytics(DAYS, res, None, None)
    s = read["read"]["sources"]
    assert s["analytics"]["dates"] == ["2026-12-06"] and s["stamps"]["dates"] == ["2026-12-06"]
    assert s["trace"]["dates"] == ["2026-12-06"]


def test_ny_key_unit():
    days = set(DAYS)
    assert stock_track.ny_key("2026-12-07", "2026-12-07T00:30:00Z", days) == "2026-12-06"
    assert stock_track.ny_key("2026-12-12", "2026-12-12T00:59:59Z", days) == "2026-12-11"
    assert stock_track.ny_key("2026-12-12", "2026-12-12T05:00:00Z", days) is None
    assert stock_track.ny_key("2026-12-08", "2026-12-11T15:00:00Z", days) == "2026-12-08"     # not the file's date: its name
    assert stock_track.ny_key("2026-12-08", None, days) == "2026-12-08"
    assert options_track.ny_key("2026-07-07", "2026-07-07T03:30:00Z", {"2026-07-06"}) == "2026-07-06"     # EDT, UTC-4
    assert stock_track.next_day(DAYS) == "2026-12-12" and stock_track.next_day([]) is None

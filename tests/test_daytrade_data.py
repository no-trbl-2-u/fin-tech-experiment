"""Spec 35, chunk 35.6 (A9): the session's data commands read IEX prices, Alpaca news and SEC filings.

Fake clients only: no network, no keys. One test builds the real alpaca-py clients with dummy keys and replaces
the HTTP adapter with a recorder, so the set of hosts and the feed of every price request are proven on the wire
the real clients would use.
"""
import ast
import importlib.util
import json
import re
import shutil
import subprocess
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace as NS
from zoneinfo import ZoneInfo

import pytest

# alpaca-py must not stay in sys.modules after collection or after these tests: the adapter's tests assert it is not
# imported unless a client needs it. So the skip looks for the package without importing it, and a module fixture
# removes whatever alpaca modules a test imported.
if importlib.util.find_spec("alpaca") is None:
    pytest.skip("alpaca-py is not installed", allow_module_level=True)

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from engine.daytrade import data  # noqa: E402
import daytrade_data as cli  # noqa: E402

NY = ZoneInfo("America/New_York")
UTC = timezone.utc
NOW = datetime(2026, 12, 10, 15, 0, tzinfo=UTC)          # Thursday 10:00 New York, 30 minutes into the session
TODAY = date(2026, 12, 10)
SECRET = "sk-very-secret-value"


@pytest.fixture(autouse=True, scope="module")
def _forget_alpaca_py():
    yield
    for m in [m for m in sys.modules if m == "alpaca" or m.startswith("alpaca.")]:
        del sys.modules[m]


def utc(d, hh, mm=0):
    """A New York wall-clock time on date d as an aware UTC datetime."""
    return datetime(d.year, d.month, d.day, hh, mm, tzinfo=NY).astimezone(UTC)


def bar(ts, o, h, l, c, v=1000):
    return NS(timestamp=ts, open=o, high=h, low=l, close=c, volume=v)


def feed_of(req):
    f = getattr(req, "feed", None)
    return getattr(f, "value", f)


class FakeStock:
    def __init__(self, bars=None, snaps=None, quotes=None, trades=None):
        self.bars, self.snaps, self.quotes, self.trades = bars or {}, snaps or {}, quotes or {}, trades or {}
        self.calls = []

    def _syms(self, req):
        s = req.symbol_or_symbols
        return [s] if isinstance(s, str) else list(s)

    def get_stock_bars(self, req):
        self.calls.append(("bars", req))
        out = {}
        for s in self._syms(req):
            rows = list(self.bars.get((s, str(req.timeframe)), self.bars.get((s, "any"), [])))
            if getattr(req, "sort", None) is not None and getattr(req.sort, "value", req.sort) == "desc":
                rows = rows[::-1]
            if req.limit:
                rows = rows[:req.limit]
            if rows:
                out[s] = rows
        return NS(data=out)

    def get_stock_snapshot(self, req):
        self.calls.append(("snapshot", req))
        return {s: self.snaps[s] for s in self._syms(req) if s in self.snaps}

    def get_stock_latest_quote(self, req):
        self.calls.append(("quote", req))
        return {s: self.quotes[s] for s in self._syms(req) if s in self.quotes}

    def get_stock_latest_trade(self, req):
        self.calls.append(("trade", req))
        return {s: self.trades[s] for s in self._syms(req) if s in self.trades}


class FakeNews:
    def __init__(self, articles=None, boom=None):
        self.articles, self.boom, self.calls = articles or [], boom, []

    def get_news(self, req):
        self.calls.append(req)
        if self.boom:
            raise self.boom
        return NS(data={"news": list(self.articles)})


class FakeTrading:
    def __init__(self, assets=None, clock=None, calendar=None):
        self.assets, self._clock, self.calendar = assets or [], clock, calendar if calendar is not None else []
        self.calls = []

    def get_all_assets(self, filt=None):
        self.calls.append(("assets", filt))
        return list(self.assets)

    def get_clock(self):
        self.calls.append(("clock", None))
        return self._clock

    def get_calendar(self, filt=None):
        self.calls.append(("calendar", filt))
        return list(self.calendar)


class FakeHttp:
    def __init__(self, routes):
        self.routes, self.calls = routes, []

    def __call__(self, url):
        self.calls.append(url)
        for key, val in self.routes.items():
            if url.startswith(key):
                return val
        raise AssertionError(f"unexpected url {url}")


class Clk:
    """A fake monotonic clock that only sleep() advances."""

    def __init__(self):
        self.t, self.sleeps = 100.0, []

    def monotonic(self):
        return self.t

    def sleep(self, s):
        self.sleeps.append(s)
        self.t += s


def ctx(tmp_path, stock=None, news=None, trading=None, http=None, now=NOW, clk=None):
    clk = clk or Clk()
    return data.Context(stock=stock or FakeStock(), news=news or FakeNews(), trading=trading or FakeTrading(),
                        http=http or FakeHttp({}), now=lambda: now, cache_dir=tmp_path / "dt",
                        sleep=clk.sleep, monotonic=clk.monotonic)


# ---- clock ----------------------------------------------------------------------------------------------------

def _clock(is_open=True):
    return NS(timestamp=NOW.astimezone(NY), is_open=is_open, next_open=datetime(2026, 12, 11, 9, 30, tzinfo=NY),
              next_close=datetime(2026, 12, 10, 16, 0, tzinfo=NY))


def _cal(d, close):
    return NS(date=d, open=datetime(d.year, d.month, d.day, 9, 30), close=datetime(d.year, d.month, d.day, *close))


def test_clock_open_day(tmp_path):
    t = FakeTrading(clock=_clock(), calendar=[_cal(TODAY, (16, 0))])
    out = data.clock(ctx(tmp_path, trading=t))
    assert out["is_open"] is True and out["market_day"] is True and out["early_close"] is False
    assert out["open"] == "09:30" and out["close"] == "16:00" and out["date"] == "2026-12-10"
    assert out["now_ny"].startswith("2026-12-10T10:00:00") and out["fetched_at"] == "2026-12-10T15:00:00Z"
    assert out["next_open_ny"].startswith("2026-12-11T09:30")


def test_clock_early_close_day(tmp_path):
    t = FakeTrading(clock=_clock(), calendar=[_cal(TODAY, (13, 0))])
    out = data.clock(ctx(tmp_path, trading=t))
    assert out["close"] == "13:00" and out["early_close"] is True


def test_clock_market_holiday(tmp_path):
    t = FakeTrading(clock=_clock(False), calendar=[])
    out = data.clock(ctx(tmp_path, trading=t))
    assert out["market_day"] is False and out["is_open"] is False and out["open"] is None and out["close"] is None


# ---- bars -----------------------------------------------------------------------------------------------------

def _five_min(n=6, start=(9, 30)):
    t0 = utc(TODAY, *start)
    return [bar(t0 + timedelta(minutes=5 * i), 10 + i, 11 + i, 9 + i, 10.5 + i, 100 + i) for i in range(n)]


def _cal_today(stock):
    return FakeTrading(clock=_clock(), calendar=[_cal(TODAY, (16, 0))])


def test_bars_latest_n_completed_in_new_york_time(tmp_path):
    rows = _five_min(6)                        # 09:30..09:55 starts; the 09:55 bar ends 10:00 = now: complete
    rows.append(bar(utc(TODAY, 10, 0), 20, 21, 19, 20.5))   # starts now: incomplete
    stock = FakeStock(bars={("AAPL", "any"): rows})
    out = data.bars(ctx(tmp_path, stock=stock, trading=_cal_today(stock)), "AAPL", "5Min", limit=3, days=1)
    assert out["feed"] == "iex" and out["timeframe"] == "5Min" and out["symbol"] == "AAPL"
    assert [b["time"][11:16] for b in out["bars"]] == ["09:45", "09:50", "09:55"]
    assert out["bars"][0]["time"].endswith("-05:00")
    assert out["incomplete_bar_dropped"] is True and "incomplete" in out["note"].lower()
    assert set(out["bars"][0]) == {"time", "open", "high", "low", "close", "volume"}
    assert out["fetched_at"] == "2026-12-10T15:00:00Z"


def test_bars_without_an_incomplete_bar_says_so(tmp_path):
    stock = FakeStock(bars={("AAPL", "any"): _five_min(4)})
    out = data.bars(ctx(tmp_path, stock=stock, trading=_cal_today(stock)), "AAPL", "5Min", limit=10, days=1)
    assert out["incomplete_bar_dropped"] is False and len(out["bars"]) == 4


def test_bars_request_names_iex_and_the_timeframe(tmp_path):
    stock = FakeStock(bars={("AAPL", "any"): _five_min(2)})
    data.bars(ctx(tmp_path, stock=stock, trading=_cal_today(stock)), "AAPL", "1Min", limit=5, days=1)
    kinds = [k for k, _ in stock.calls]
    assert kinds == ["bars"]
    req = stock.calls[0][1]
    assert feed_of(req) == "iex" and "Min" in str(req.timeframe) and req.timeframe.amount_value == 1


def test_bars_back_over_prior_sessions(tmp_path):
    prior = date(2026, 12, 9)
    cal = FakeTrading(clock=_clock(), calendar=[_cal(prior, (16, 0)), _cal(TODAY, (16, 0))])
    rows = _five_min(2, (15, 50))
    rows = [bar(utc(prior, 15, 50), 5, 6, 4, 5.5), bar(utc(prior, 15, 55), 5, 6, 4, 5.5)] + _five_min(3)
    stock = FakeStock(bars={("AAPL", "any"): rows})
    out = data.bars(ctx(tmp_path, stock=stock, trading=cal), "AAPL", "5Min", limit=10, days=2)
    assert len(out["bars"]) == 5 and out["bars"][0]["time"].startswith("2026-12-09T15:50")
    assert stock.calls[0][1].start.astimezone(NY).date() == prior


def test_bars_drop_outside_the_regular_session(tmp_path):
    rows = [bar(utc(TODAY, 8, 0), 1, 2, 1, 1.5)] + _five_min(2)
    stock = FakeStock(bars={("AAPL", "any"): rows})
    out = data.bars(ctx(tmp_path, stock=stock, trading=_cal_today(stock)), "AAPL", "5Min", limit=10, days=1)
    assert len(out["bars"]) == 2 and out["bars"][0]["time"][11:16] == "09:30"


@pytest.mark.parametrize("make", [
    lambda t: [bar(t, 10, 11, 9, 10), bar(t, 10, 11, 9, 10)],                                 # duplicate time
    lambda t: [bar(t, 10, 8, 9, 9)],                                                         # high below low
    lambda t: [bar(t, 0, 1, 0, 1)],                                                          # non-positive price
    lambda t: [bar(t, float("nan"), 11, 9, 10)],                                             # not finite
    lambda t: [bar(t, 10, 11, 9, 10, -5)],                                                   # negative volume
])
def test_bars_validation_refuses(tmp_path, make):
    stock = FakeStock(bars={("AAPL", "any"): make(utc(TODAY, 9, 30))})
    with pytest.raises(data.DataError):
        data.bars(ctx(tmp_path, stock=stock, trading=_cal_today(stock)), "AAPL", "5Min", limit=5, days=1)


def test_bars_refuses_a_bad_timeframe_symbol_or_count(tmp_path):
    c = ctx(tmp_path)
    for args in (("AAPL", "15Min", 5, 1), ("aapl", "5Min", 5, 1), ("../x", "5Min", 5, 1), ("AAPL", "5Min", 0, 1),
                 ("AAPL", "5Min", 5, 0), ("AAPL", "5Min", 5, 99)):
        with pytest.raises(data.DataError):
            data.bars(c, *args)
    assert c.stock.calls == []


def test_bars_with_no_data_is_an_empty_list_not_an_error(tmp_path):
    stock = FakeStock()
    out = data.bars(ctx(tmp_path, stock=stock, trading=_cal_today(stock)), "AAPL", "5Min", limit=5, days=1)
    assert out["bars"] == [] and out["count"] == 0


# ---- quote ----------------------------------------------------------------------------------------------------

def _quote_world(age=5, bid=19.98, ask=20.02):
    q = NS(timestamp=NOW - timedelta(seconds=age), bid_price=bid, bid_size=3, ask_price=ask, ask_size=2)
    t = NS(timestamp=NOW - timedelta(seconds=2), price=20.0, size=100)
    return FakeStock(quotes={"AAPL": q}, trades={"AAPL": t})


def test_quote_spread_and_freshness(tmp_path):
    stock = _quote_world(age=5)
    out = data.quote(ctx(tmp_path, stock=stock), "AAPL")
    assert out["feed"] == "iex" and out["bid"] == 19.98 and out["ask"] == 20.02
    assert out["bid_size"] == 3 and out["ask_size"] == 2 and out["last_trade"]["price"] == 20.0
    assert out["spread_cents"] == pytest.approx(4.0) and out["spread_bps"] == pytest.approx(4 / 20.0 * 100, rel=1e-6)
    assert out["stale"] is False and out["quote_age_seconds"] == 5
    assert out["quote_time"].startswith("2026-12-10T09:59:55") and out["last_trade"]["time"].startswith("2026-12-10T09:59:58")
    assert all(feed_of(r) == "iex" for _, r in stock.calls) and {k for k, _ in stock.calls} == {"quote", "trade"}


def test_quote_older_than_sixty_seconds_is_flagged(tmp_path):
    assert data.quote(ctx(tmp_path, stock=_quote_world(age=61)), "AAPL")["stale"] is True
    assert data.quote(ctx(tmp_path, stock=_quote_world(age=60)), "AAPL")["stale"] is False


def test_quote_with_no_book_has_no_spread(tmp_path):
    out = data.quote(ctx(tmp_path, stock=_quote_world(bid=0, ask=0)), "AAPL")
    assert out["spread_cents"] is None and out["spread_bps"] is None and "no usable bid or ask" in out["note"]


def test_quote_crossed_book_is_flagged(tmp_path):
    out = data.quote(ctx(tmp_path, stock=_quote_world(bid=20.05, ask=20.0)), "AAPL")
    assert out["crossed"] is True


def test_quote_unknown_symbol_is_an_error(tmp_path):
    with pytest.raises(data.DataError):
        data.quote(ctx(tmp_path, stock=FakeStock()), "ZZZZ")


# ---- news -----------------------------------------------------------------------------------------------------

def _article(i, hours_ago=1):
    return NS(id=100 + i, headline=f"Head {i}", summary=f"Sum {i}", source="benzinga", symbols=["AAPL", "MSFT"],
              url=f"https://example.test/{i}", created_at=NOW - timedelta(hours=hours_ago),
              updated_at=NOW, content="<p>BODY</p>", author="a")


def test_news_fields_and_request(tmp_path):
    n = FakeNews([_article(1), _article(2, 3)])
    out = data.news(ctx(tmp_path, news=n), "AAPL", hours=24)
    assert [a["id"] for a in out["articles"]] == [101, 102]
    a = out["articles"][0]
    assert set(a) == {"id", "time", "headline", "summary", "source", "symbols", "url"}
    assert a["time"].startswith("2026-12-10T09:00:00") and a["symbols"] == ["AAPL", "MSFT"]
    assert "BODY" not in json.dumps(out)
    req = n.calls[0]
    assert req.symbols == "AAPL" and req.include_content is False
    assert req.start == NOW - timedelta(hours=24) and out["hours"] == 24 and out["source"] == "alpaca"
    assert "feed" not in out


def test_news_refuses_bad_hours(tmp_path):
    for h in (0, -1, 24 * 31):
        with pytest.raises(data.DataError):
            data.news(ctx(tmp_path), "AAPL", hours=h)


# ---- filings --------------------------------------------------------------------------------------------------

TICKERS = {"0": {"cik_str": 320193, "ticker": "AAPL", "title": "Apple Inc."},
           "1": {"cik_str": 789019, "ticker": "MSFT", "title": "Microsoft"}}


def _subs():
    return {"filings": {"recent": {
        "accessionNumber": ["0000320193-26-000010", "0000320193-26-000009", "0000320193-25-000100"],
        "filingDate": ["2026-12-08", "2026-12-01", "2025-10-30"],
        "acceptanceDateTime": ["2026-12-08T21:05:00.000Z", "2026-12-01T21:00:00.000Z", "2025-10-30T21:00:00.000Z"],
        "form": ["8-K", "4", "10-K"],
        "primaryDocument": ["a8k.htm", "xslF345X05/doc4.xml", "a10k.htm"],
        "items": ["2.02,9.01", "", ""]}}}


def _http():
    return FakeHttp({"https://www.sec.gov/files/company_tickers.json": TICKERS,
                     "https://data.sec.gov/submissions/CIK0000320193.json": _subs()})


def test_filings_lists_recent_filings_within_days(tmp_path):
    h = _http()
    out = data.filings(ctx(tmp_path, http=h), "AAPL", days=30)
    assert out["source"] == "sec" and out["cik"] == "0000320193" and out["days"] == 30
    f = out["filings"]
    assert [x["accession_number"] for x in f] == ["0000320193-26-000010", "0000320193-26-000009"]
    assert f[0]["form"] == "8-K" and f[0]["filing_date"] == "2026-12-08" and f[0]["items"] == ["2.02", "9.01"]
    assert f[0]["url"] == "https://www.sec.gov/Archives/edgar/data/320193/000032019326000010/a8k.htm"
    assert f[1]["items"] is None
    assert "feed" not in out and out["fetched_at"] == "2026-12-10T15:00:00Z"
    assert h.calls == ["https://www.sec.gov/files/company_tickers.json",
                       "https://data.sec.gov/submissions/CIK0000320193.json"]


def test_filings_unknown_ticker_is_an_error(tmp_path):
    with pytest.raises(data.DataError):
        data.filings(ctx(tmp_path, http=_http()), "ZZZZ", days=30)


def test_filings_spaces_its_requests_well_under_ten_a_second(tmp_path):
    clk = Clk()
    c = ctx(tmp_path, http=_http(), clk=clk)
    data.filings(c, "AAPL", days=30)
    assert clk.sleeps and all(s >= 0.1 for s in clk.sleeps)       # the second request waited
    assert data.SEC_MIN_INTERVAL >= 0.2                             # at most 5 requests a second


def test_filings_ticker_map_is_cached_for_the_day(tmp_path):
    h = _http()
    c = ctx(tmp_path, http=h)
    data.filings(c, "AAPL", days=30)
    h2 = _http()
    data.filings(ctx(tmp_path, http=h2), "AAPL", days=30)
    assert "https://www.sec.gov/files/company_tickers.json" not in h2.calls and len(h2.calls) == 1


def test_filings_refuses_bad_days(tmp_path):
    for d in (0, 400):
        with pytest.raises(data.DataError):
            data.filings(ctx(tmp_path, http=_http()), "AAPL", days=d)


def test_real_http_refuses_a_host_that_is_not_sec(tmp_path):
    get = data.sec_http("Test Agent test@example.invalid")
    for url in ("https://query1.finance.yahoo.com/x", "https://stooq.com/q", "http://data.sec.gov/x",
                "https://evil.test/data.sec.gov"):
        with pytest.raises(data.DataError):
            get(url)


# ---- scan -----------------------------------------------------------------------------------------------------

def _asset(sym, name=None, exch="NASDAQ", tradable=True):
    return NS(symbol=sym, name=name or f"{sym} Inc. Common Stock", exchange=exch, tradable=tradable,
              status="active", asset_class="us_equity")


def _daily(close, vol, n=20, today_partial=None):
    out = [bar(utc(TODAY - timedelta(days=n - i), 0), close, close, close, close, vol) for i in range(n)]
    if today_partial:
        out.append(bar(utc(TODAY, 0), *today_partial))
    return out


def _snap(price, vol, trade_day=TODAY, bar_day=TODAY):
    return NS(latest_trade=NS(price=price, size=1, timestamp=utc(trade_day, 9, 59)),
              daily_bar=NS(volume=vol, timestamp=utc(bar_day, 0), close=price) if vol is not None else None,
              latest_quote=None, minute_bar=None, previous_daily_bar=None)


def _scan_world():
    assets = [_asset("GAPA"), _asset("GAPB"), _asset("DOWN"), _asset("LOWP"), _asset("THIN"), _asset("SHRT"),
              _asset("NTRD"), _asset("QQQE", "Some Index ETF"), _asset("WARR", "Foo Corp Warrant"),
              _asset("ARCX", exch="ARCA"), _asset("OTCX", exch="OTC"), _asset("NOTR", tradable=False),
              _asset("BRK.B"), _asset("NYSX", exch="NYSE")]
    d = {"GAPA": _daily(10, 200_000, today_partial=(10, 10, 10, 10, 5)),
         "GAPB": _daily(50, 100_000), "DOWN": _daily(30, 100_000), "LOWP": _daily(4, 9_000_000),
         "THIN": _daily(20, 1_000), "SHRT": _daily(10, 500_000, n=10), "NTRD": _daily(10, 500_000),
         "QQQE": _daily(10, 500_000), "NYSX": _daily(25, 100_000)}
    stock = FakeStock(bars={(s, "any"): v for s, v in d.items()},
                      snaps={"GAPA": _snap(10.5, 30_770),          # +5.0%, 2.0x
                             "GAPB": _snap(51.0, 23_077),          # +2.0%, 3.0x
                             "DOWN": _snap(29.0, 50_000), "LOWP": _snap(4.4, 1), "THIN": _snap(21, 1),
                             "NTRD": _snap(11, 5, trade_day=TODAY - timedelta(days=1)),
                             "NYSX": _snap(25.25, 3_846)})         # +1.0%, 0.5x
    return FakeTrading(assets=assets, clock=_clock(), calendar=[_cal(TODAY, (16, 0))]), stock


def test_scan_ranks_candidates_and_applies_the_floors(tmp_path):
    trading, stock = _scan_world()
    out = data.scan(ctx(tmp_path, stock=stock, trading=trading), top=10)
    syms = [c["symbol"] for c in out["candidates"]]
    assert set(syms) == {"GAPA", "GAPB", "NYSX"}
    first = {c["symbol"]: c for c in out["candidates"]}
    a = first["GAPA"]
    assert a["prior_close"] == 10.0 and a["last_price"] == 10.5 and a["gap_pct"] == pytest.approx(5.0)
    assert a["last_time"].startswith("2026-12-10T09:59") and a["volume_so_far"] == 30_770
    assert a["relative_volume"] == pytest.approx(2.0, rel=1e-3)
    assert first["GAPB"]["gap_pct"] == pytest.approx(2.0) and first["GAPB"]["relative_volume"] == pytest.approx(3.0, rel=1e-3)
    # GAPA: gap rank 1, rel rank 2 (sum 3); GAPB: 2 + 1 (sum 3), tie goes to the larger gap
    assert [c["rank"] for c in out["candidates"]] == [1, 2, 3] and syms[0] == "GAPA" and syms[-1] == "NYSX"
    assert set(a) >= {"symbol", "prior_close", "last_price", "last_time", "gap_pct", "volume_so_far",
                      "relative_volume", "rank", "gap_rank", "relative_volume_rank"}
    assert out["feed"] == "iex" and out["floors"] == {"min_prior_close": 5.0, "min_median_dollar_volume": 1_000_000.0,
                                                      "sessions": 20}
    assert "small share" in out["volume_note"] and "IEX" in out["volume_note"]
    assert "elapsed" in out["relative_volume_method"]


def test_scan_top_limits_the_output(tmp_path):
    trading, stock = _scan_world()
    out = data.scan(ctx(tmp_path, stock=stock, trading=trading), top=1)
    assert [c["symbol"] for c in out["candidates"]] == ["GAPA"]


def test_scan_universe_filter(tmp_path):
    trading, stock = _scan_world()
    data.scan(ctx(tmp_path, stock=stock, trading=trading), top=10)
    asked = {s for k, r in stock.calls if k == "bars" for s in r.symbol_or_symbols}
    assert asked == {"GAPA", "GAPB", "DOWN", "LOWP", "THIN", "SHRT", "NTRD", "NYSX"}   # no ETF, warrant, ARCA, OTC, untradable, dotted
    filt = [f for k, f in trading.calls if k == "assets"][0]
    assert getattr(filt.status, "value", filt.status) == "active" and getattr(filt.asset_class, "value", filt.asset_class) == "us_equity"


def test_scan_every_price_request_is_iex_and_counted(tmp_path):
    trading, stock = _scan_world()
    out = data.scan(ctx(tmp_path, stock=stock, trading=trading), top=10)
    assert stock.calls and all(feed_of(r) == "iex" for _, r in stock.calls)
    kinds = [k for k, _ in stock.calls]
    assert out["requests"] == {"assets": 1, "calendar": 1, "daily_bars": kinds.count("bars"),
                               "snapshots": kinds.count("snapshot"), "total": 2 + len(stock.calls)}
    assert out["cache"] == {"universe": "miss", "daily_stats": "miss"}
    daily = [r for k, r in stock.calls if k == "bars"][0]
    assert daily.timeframe.unit.value == "Day" and daily.end.astimezone(NY).date() <= TODAY


def test_scan_second_run_uses_the_disk_cache(tmp_path):
    trading, stock = _scan_world()
    data.scan(ctx(tmp_path, stock=stock, trading=trading), top=10)
    trading2, stock2 = _scan_world()
    out = data.scan(ctx(tmp_path, stock=stock2, trading=trading2), top=10)
    assert [k for k, _ in stock2.calls] == ["snapshot"] and [k for k, _ in trading2.calls] == ["calendar"]
    assert out["cache"] == {"universe": "hit", "daily_stats": "hit"}
    assert out["requests"] == {"assets": 0, "calendar": 1, "daily_bars": 0, "snapshots": 1, "total": 2}
    assert {c["symbol"] for c in out["candidates"]} == {"GAPA", "GAPB", "NYSX"}
    assert (tmp_path / "dt").is_dir()


def test_scan_batches_requests(tmp_path, monkeypatch):
    monkeypatch.setattr(data, "DAILY_BATCH", 3)
    monkeypatch.setattr(data, "SNAPSHOT_BATCH", 2)
    trading, stock = _scan_world()
    out = data.scan(ctx(tmp_path, stock=stock, trading=trading), top=10)
    assert out["requests"]["daily_bars"] == 3                 # 8 survivors of the universe filter, 3 at a time
    assert out["requests"]["snapshots"] == 3                  # 5 pass the floors (GAPA GAPB DOWN NTRD NYSX), 2 at a time
    assert all(len(r.symbol_or_symbols) <= 3 for k, r in stock.calls if k == "bars")
    assert {c["symbol"] for c in out["candidates"]} == {"GAPA", "GAPB", "NYSX"}


def test_scan_before_the_open_has_no_volume_and_no_relative_volume(tmp_path):
    trading, stock = _scan_world()
    before = datetime(2026, 12, 10, 13, 0, tzinfo=UTC)         # 08:00 New York
    stock.snaps["GAPA"] = _snap(10.5, 9999, bar_day=TODAY - timedelta(days=1))     # the daily bar is yesterday's
    out = data.scan(ctx(tmp_path, stock=stock, trading=trading, now=before), top=10)
    a = {c["symbol"]: c for c in out["candidates"]}["GAPA"]
    assert a["volume_so_far"] == 0 and a["relative_volume"] is None
    assert out["candidates"][0]["symbol"] == "GAPA"            # still ranked by gap


# ---- the CLI --------------------------------------------------------------------------------------------------

def run_cli(tmp_path, argv, capsys, env=None, **kw):
    c = kw.pop("context", None) or ctx(tmp_path, **kw)
    code = cli.main(argv, env={"APCA_API_KEY_ID": "k", "APCA_API_SECRET_KEY": SECRET, **(env or {})},
                    context_factory=lambda env, ua: c)
    out, err = capsys.readouterr()
    return code, json.loads(out), err


def test_cli_prints_one_json_object(tmp_path, capsys):
    stock = _quote_world()
    code, out, err = run_cli(tmp_path, ["quote", "AAPL"], capsys, stock=stock)
    assert code == 0 and out["symbol"] == "AAPL" and "fetched_at" in out and err == ""


def test_cli_a_client_exception_is_reported_by_type_only(tmp_path, capsys):
    n = FakeNews(boom=ConnectionError(f"GET https://x?key={SECRET} failed"))
    code, out, err = run_cli(tmp_path, ["news", "AAPL"], capsys, news=n)
    assert code != 0 and set(out) == {"error", "error_type", "fetched_at"} and out["error_type"] == "ConnectionError"
    assert SECRET not in json.dumps(out) and SECRET not in err and "failed" not in json.dumps(out)


def test_cli_a_refusal_is_a_json_error_with_a_nonzero_exit(tmp_path, capsys):
    code, out, _ = run_cli(tmp_path, ["bars", "AAPL", "--timeframe", "5Min", "--limit", "0"], capsys)
    assert code != 0 and "error" in out


def test_cli_bad_arguments_are_json_errors(tmp_path, capsys):
    code, out, _ = run_cli(tmp_path, ["bars", "AAPL", "--timeframe", "15Min"], capsys)
    assert code != 0 and "error" in out
    code, out, _ = run_cli(tmp_path, ["frobnicate"], capsys)
    assert code != 0 and "error" in out


def test_cli_has_no_feed_flag(tmp_path, capsys):
    for cmd in (["quote", "AAPL"], ["bars", "AAPL", "--timeframe", "5Min"], ["scan"]):
        code, out, _ = run_cli(tmp_path, cmd + ["--feed", "sip"], capsys)
        assert code != 0 and "error" in out


def test_cli_filings_refuses_without_sec_user_agent(tmp_path, capsys):
    seen = []
    code = cli.main(["filings", "AAPL"], env={"APCA_API_KEY_ID": "k", "APCA_API_SECRET_KEY": "s"},
                    context_factory=lambda env, ua: seen.append(ua))
    out = json.loads(capsys.readouterr().out)
    assert code != 0 and "SEC_USER_AGENT" in out["error"] and seen == []


def test_cli_filings_passes_the_user_agent_to_the_context(tmp_path, capsys):
    seen = []
    c = ctx(tmp_path, http=_http())
    code = cli.main(["filings", "AAPL", "--days", "30"],
                    env={"SEC_USER_AGENT": "Test Agent test@example.invalid"},
                    context_factory=lambda env, ua: (seen.append(ua), c)[1])
    out = json.loads(capsys.readouterr().out)
    assert code == 0 and seen == ["Test Agent test@example.invalid"] and len(out["filings"]) == 2


def test_cli_missing_alpaca_keys_names_the_variables_not_values(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(cli, "ENV_FILE", tmp_path / "no.env")
    code = cli.main(["quote", "AAPL"], env={})
    out = json.loads(capsys.readouterr().out)
    assert code != 0 and "APCA_API_KEY_ID" in out["error"]


# ---- the wire: real alpaca-py clients, a recording adapter ---------------------------------------------------

def _wire_json(url, query):
    path = url.split("?")[0]
    if path.endswith("/v2/stocks/bars"):
        daily = query["timeframe"][0] == "1Day"
        sym = query["symbols"][0].split(",")[0]
        if daily:
            rows = [{"t": f"2026-11-{10 + i:02d}T05:00:00Z", "o": 10, "h": 10, "l": 10, "c": 10, "v": 200000,
                     "n": 1, "vw": 10} for i in range(20)]
        else:
            rows = [{"t": "2026-12-10T14:30:00Z", "o": 10, "h": 11, "l": 9, "c": 10, "v": 100, "n": 1, "vw": 10}]
        return {"bars": {sym: rows}, "next_page_token": None}
    if path.endswith("/v2/stocks/snapshots"):
        return {"AAA": {"latestTrade": {"t": "2026-12-10T14:59:00Z", "p": 10.5, "s": 1, "x": "V", "c": [], "i": 1, "z": "C"},
                        "dailyBar": {"t": "2026-12-10T05:00:00Z", "o": 10, "h": 11, "l": 10, "c": 10.5, "v": 30770, "n": 1, "vw": 10}}}
    if path.endswith("/quotes/latest"):
        return {"quotes": {"AAA": {"t": "2026-12-10T14:59:50Z", "ax": "V", "ap": 10.02, "as": 1, "bx": "V", "bp": 9.98,
                                   "bs": 1, "c": [], "z": "C"}}}
    if path.endswith("/trades/latest"):
        return {"trades": {"AAA": {"t": "2026-12-10T14:59:55Z", "x": "V", "p": 10.0, "s": 5, "c": [], "i": 1, "z": "C"}}}
    if path.endswith("/v1beta1/news"):
        return {"news": [{"id": 1, "headline": "H", "summary": "S", "source": "x", "url": "https://e.test/1",
                          "created_at": "2026-12-10T14:00:00Z", "updated_at": "2026-12-10T14:00:00Z", "symbols": ["AAA"],
                          "author": "a", "content": "", "images": []}], "next_page_token": None}
    if path.endswith("/v2/assets"):
        return [{"id": "904837e3-3b76-47ec-b432-046db621571b", "class": "us_equity", "exchange": "NASDAQ",
                 "symbol": "AAA", "name": "AAA Inc. Common Stock", "status": "active", "tradable": True,
                 "marginable": True, "shortable": True, "easy_to_borrow": True, "fractionable": True}]
    if path.endswith("/v2/clock"):
        return {"timestamp": "2026-12-10T10:00:00-05:00", "is_open": True, "next_open": "2026-12-11T09:30:00-05:00",
                "next_close": "2026-12-10T16:00:00-05:00"}
    if path.endswith("/v2/calendar"):
        return [{"date": "2026-12-10", "open": "09:30", "close": "16:00", "settlement_date": "2026-12-11"}]
    if path.endswith("company_tickers.json"):
        return {"0": {"cik_str": 1, "ticker": "AAA", "title": "AAA"}}
    if "/submissions/CIK" in path:
        return {"filings": {"recent": {"accessionNumber": ["0000000001-26-000001"], "filingDate": ["2026-12-09"],
                                        "form": ["8-K"], "primaryDocument": ["x.htm"], "items": ["8.01"],
                                        "acceptanceDateTime": ["2026-12-09T21:00:00.000Z"]}}}
    raise AssertionError(f"unexpected request {url}")


@pytest.fixture
def wire(monkeypatch):
    import requests
    from urllib.parse import parse_qs, urlsplit
    seen = []

    def send(self, request, **kw):
        u = urlsplit(request.url)
        seen.append({"host": u.netloc, "path": u.path, "query": parse_qs(u.query), "headers": dict(request.headers),
                     "scheme": u.scheme})
        body = json.dumps(_wire_json(request.url, parse_qs(u.query))).encode()
        r = requests.Response()
        r.status_code, r._content, r.url, r.request = 200, body, request.url, request
        r.headers["Content-Type"] = "application/json"
        return r

    monkeypatch.setattr(requests.adapters.HTTPAdapter, "send", send)
    return seen


def test_every_request_goes_to_alpaca_or_sec_and_every_price_request_names_iex(tmp_path, wire, monkeypatch):
    monkeypatch.setattr(cli, "ENV_FILE", tmp_path / "none.env")
    env = {"APCA_API_KEY_ID": "dummy-id", "APCA_API_SECRET_KEY": "dummy-secret",
           "SEC_USER_AGENT": "Test Agent test@example.invalid"}
    clk = Clk()
    monkeypatch.setattr(data.time, "sleep", clk.sleep)
    monkeypatch.setattr(data, "CACHE_DIR", tmp_path / "dt")
    monkeypatch.setattr(data, "_utcnow", lambda: NOW)
    cmds = [["clock"], ["scan", "--top", "3"], ["bars", "AAA", "--timeframe", "5Min", "--limit", "3"],
            ["bars", "AAA", "--timeframe", "1Min"], ["quote", "AAA"], ["news", "AAA", "--hours", "12"],
            ["filings", "AAA", "--days", "30"]]
    import io, contextlib
    for argv in cmds:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = cli.main(argv, env=env)
        out = json.loads(buf.getvalue())
        assert code == 0, (argv, out)
    hosts = {r["host"] for r in wire}
    assert hosts <= {"data.alpaca.markets", "paper-api.alpaca.markets", "www.sec.gov", "data.sec.gov"}, hosts
    assert {"data.alpaca.markets", "paper-api.alpaca.markets", "www.sec.gov", "data.sec.gov"} == hosts
    assert all(r["scheme"] == "https" for r in wire)
    price = [r for r in wire if r["host"] == "data.alpaca.markets" and "/v2/stocks/" in r["path"]]
    assert {r["path"] for r in price} >= {"/v2/stocks/bars", "/v2/stocks/snapshots", "/v2/stocks/quotes/latest", "/v2/stocks/trades/latest"}
    assert all(r["query"].get("feed") == ["iex"] for r in price), [r["path"] for r in price if r["query"].get("feed") != ["iex"]]
    assert not any("yahoo" in r["host"] or "stooq" in r["host"] for r in wire)
    sec = [r for r in wire if r["host"].endswith("sec.gov")]
    assert sec and all(r["headers"].get("User-Agent") == "Test Agent test@example.invalid" for r in sec)


# ---- static: no order path, no other source, no forbidden folder ---------------------------------------------

FILES = (ROOT / "engine" / "daytrade" / "data.py", ROOT / "scripts" / "daytrade_data.py")


def _text(p):
    return p.read_text(encoding="utf-8")


def _imports(text):
    names = set()
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.Import):
            names |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            base = ("." * node.level) + (node.module or "")
            names |= {base} | {f"{base}.{a.name}" for a in node.names}
    return names


def test_the_data_files_place_no_order_and_import_no_order_path():
    for p in FILES:
        text = _text(p)
        for call in ("submit_order", "cancel_order", "replace_order", "close_position", "close_all_positions",
                     "MarketOrderRequest", "LimitOrderRequest", "StopOrderRequest", "StopLimitOrderRequest",
                     "TrailingStopOrderRequest", "OrderRequest", "exercise_options", "place_order"):
            assert not re.search(r"\b" + call + r"\b", text), (p.name, call)
        for bad in ("engine.alpaca_adapter", "engine.ledger_branch", "engine.ledger", "engine.broker", "engine.governor",
                    "scripts.daily_paper_run", "daily_paper_run", "engine.trials", "engine.intraday"):
            assert not any(m == bad or m.startswith(bad + ".") for m in _imports(text)), (p.name, bad)


def test_the_data_files_name_no_other_price_source_or_forbidden_folder():
    for p in FILES:
        text = _text(p).lower()
        for bad in ("yahoo", "yfinance", "stooq", "finance.yahoo", "data/sealed", "data/forward", "data/intraday",
                    "feed=\"sip\"", "datafeed.sip", "datafeed.otc", "delayed_sip"):
            assert bad not in text, (p.name, bad)
        assert "TradingClient(" not in _text(p) or "paper=True" in _text(p)


def test_every_alpaca_price_request_in_the_source_names_the_iex_feed():
    text = _text(FILES[0])
    for req in ("StockBarsRequest(", "StockSnapshotRequest(", "StockLatestQuoteRequest(", "StockLatestTradeRequest("):
        for m in re.finditer(re.escape(req), text):
            assert "feed=DataFeed.IEX" in text[m.start(): m.start() + 400], req


def test_no_daily_path_module_imports_the_daytrade_package():
    for g in ("scripts/loop_*.py", "scripts/forward_sim.py", "scripts/build_dashboard.py", "scripts/daily_paper_run.py",
              "scripts/bar_sim.py", "engine/paper_rules.py", "engine/trials.py", "engine/loop_log.py"):
        for p in ROOT.glob(g):
            mods = _imports(_text(p))
            assert not any(m.startswith("engine.daytrade") or m == "daytrade_data" or m.endswith("daytrade_data")
                           for m in mods), p


@pytest.mark.skipif(shutil.which("git") is None, reason="git not installed")
def test_the_daytrade_cache_folder_is_git_ignored():
    for path in ("data/daytrade/universe-2026-12-10.json", "data/daytrade/sec_tickers.json"):
        assert subprocess.run(["git", "check-ignore", "-q", path], cwd=ROOT).returncode == 0

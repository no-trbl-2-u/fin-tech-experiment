"""The option data fetch and the model check, with a fake client (plan 05.5). No network."""
import json
import math
import os
import sys
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from engine.fetch import FetchError
from engine.holdout import TUNING_END
from engine.options import bs_price, parse_occ, premium_vol, realised_vol, years_to_expiry

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import fetch_option_bars as fob  # noqa: E402


def ts(d):
    return datetime(d.year, d.month, d.day, 5, 0, tzinfo=timezone.utc)      # 00:00 New York


def bar(d, c):
    return SimpleNamespace(timestamp=ts(d), open=c, high=c * 1.01, low=c * 0.99, close=c, volume=100.0)


def sessions(a, b):
    d, out = a, []
    while d <= b:
        if d.weekday() < 5:
            out.append(d)
        d += timedelta(days=1)
    return out


SPY_DAYS = sessions(fob.SPY_START, TUNING_END)
SPY = {d: 470 + 5 * math.sin(i / 3) + 0.2 * i for i, d in enumerate(SPY_DAYS)}


class FakeStock:
    def __init__(self, late=False):
        self.late = late
        self.calls = []

    def get_stock_bars(self, req):
        self.calls.append(req)
        rows = [bar(d, c) for d, c in SPY.items()]
        if self.late:
            rows.append(bar(TUNING_END + timedelta(days=1), 500.0))
        return {"SPY": rows}


class FakeOptions:
    """Prices every contract at the model value times (1 + bias), so the check should find the bias."""

    def __init__(self, bias=0.0, late=False, fail=False, premium=None):
        self.bias, self.late, self.fail, self.calls = bias, late, fail, []
        self.premium = premium or (lambda expiry: 0.0)       # added volatility points, by expiry

    def get_option_bars(self, req):
        sym, start, end = req
        self.calls.append(req)
        if self.fail:
            raise RuntimeError("secret-bearing message")
        c = parse_occ(sym)
        days = sorted(SPY)
        out = []
        for d in days:
            if start <= d <= end:
                hist = [SPY[x] for x in days if x < d]
                vol = premium_vol(realised_vol(hist, 20), self.premium(c.expiry), "add")
                m = bs_price(c.right, SPY[d], c.strike, years_to_expiry(d, c.expiry), 0.0, vol)
                out.append(bar(d, m * (1 + self.bias)))
        if self.late:
            out.append(bar(TUNING_END + timedelta(days=3), 1.0))
        return {sym: out}


def stock_req(symbol, start, end, feed, adjustment):
    assert adjustment == "raw" and end <= TUNING_END
    return (symbol, start, end)


def opt_req(symbol, start, end):
    return (symbol, start, end)


def fetch(tmp_path, **kw):
    return fob.run_fetch(tmp_path / "options", kw.pop("stock", FakeStock()), kw.pop("opts", FakeOptions()),
                         stock_req, opt_req, now=datetime(2026, 12, 6, tzinfo=timezone.utc))


def test_the_fixed_set_is_a_call_and_a_put_per_monthly_expiry_feb_to_nov_2024():
    exps = fob.expiries()
    assert exps[0] == date(2024, 2, 16) and exps[-1] == date(2024, 11, 15) and len(exps) == 10
    assert all(e.weekday() == 4 and 15 <= e.day <= 21 for e in exps)
    picked = fob.pick_contracts(SPY)
    assert len(picked) == 20
    for sym, e, s, t in picked:
        c = parse_occ(sym)
        assert c.expiry == e and c.root == "SPY" and c.strike == float(int(c.strike))
        assert (e - s).days == 60 and (e - t).days == 30 and t <= TUNING_END
        ref = SPY[max(d for d in SPY if d <= e - timedelta(days=45))]
        assert abs(c.strike - ref) <= 0.5                                # near the money
    assert fob.occ_symbol("SPY", date(2024, 3, 15), "C", 512.5) == "SPY240315C00512500"


def test_fetch_writes_spy_each_contract_and_a_meta_file(tmp_path):
    meta = fetch(tmp_path)
    out = tmp_path / "options"
    assert (out / "spy_raw_daily.csv").exists() and (out / "spy_raw_daily.meta.json").exists()
    assert json.loads((out / "spy_raw_daily.meta.json").read_text())["adjustment"] == "raw"
    assert len(meta["contracts"]) == 20 and meta["last_allowed_date"] == "2024-12-02"
    for c in meta["contracts"]:
        lines = (out / f"{c['symbol']}.csv").read_text().splitlines()
        assert lines[0] == "date,open,high,low,close,volume" and len(lines) - 1 == c["rows"] > 0
        assert max(x.split(",")[0] for x in lines[1:]) <= "2024-12-02"
    assert json.loads((out / "meta.json").read_text()) == meta
    with pytest.raises(FetchError):
        fetch(tmp_path)                                                    # refuses to overwrite


@pytest.mark.parametrize("kw", [{"stock": FakeStock(late=True)}, {"opts": FakeOptions(late=True)}])
def test_a_bar_after_the_cut_stops_the_run_and_writes_nothing(tmp_path, kw):
    with pytest.raises(FetchError, match="holdout"):
        fetch(tmp_path, **kw)
    assert not (tmp_path / "options").exists()


def test_no_request_reaches_past_the_cut(tmp_path):
    o = FakeOptions()
    fetch(tmp_path, opts=o)
    assert all(end <= TUNING_END for _, _, end in o.calls)
    with pytest.raises(FetchError):
        fob.fetch_option_rows(o, "SPY241220C00600000", date(2024, 11, 1), date(2024, 12, 3), opt_req)


def test_a_failed_fetch_names_the_error_type_only(tmp_path):
    with pytest.raises(FetchError) as e:
        fetch(tmp_path, opts=FakeOptions(fail=True))
    assert "RuntimeError" in str(e.value) and "secret" not in str(e.value)


def test_no_keys_in_the_environment_is_refused_without_reading_dot_env(capsys):
    assert fob.main(["--fetch", "--out", "unused"], env={}) == 2
    err = capsys.readouterr().err
    assert "must be set in the environment" in err


@pytest.mark.parametrize("bias", [0.0, 0.05, -0.08])
def test_compare_finds_the_gap_between_bar_close_and_model(tmp_path, bias):
    fetch(tmp_path, opts=FakeOptions(bias=bias))
    res = fob.compare(tmp_path / "options", half_spread=0.063)
    assert res["days"] > 300 and len(res["contracts"]) == 20
    assert res["median_gap"] == pytest.approx(bias, abs=1e-6)
    assert res["share_within_half_spread"] == (1.0 if abs(bias) <= 0.063 else 0.0)
    assert res["compared_with"].startswith("daily bar close")


def test_compare_from_the_command_line_writes_json(tmp_path, capsys):
    fetch(tmp_path, opts=FakeOptions(bias=0.02))
    j = tmp_path / "check.json"
    cfg = tmp_path / "options.yaml"
    cfg.write_text(open(os.path.join(fob.ROOT, "config", "options.yaml"), encoding="utf-8").read()
                   .replace("vol_window_days: 60", "vol_window_days: 20").replace("vol_premium: 0.01425", "vol_premium: 0"),
                   encoding="utf-8")
    assert fob.main(["--compare", "--out", str(tmp_path / "options"), "--json", str(j), "--rate", "0",
                     "--options-config", str(cfg)]) == 0
    res = json.loads(j.read_text())
    assert res["median_gap"] == pytest.approx(0.02, abs=1e-6) and res["rate"] == "0"
    assert res["vol_window_days"] == 20 and res["vol_premium"] == 0


def test_compare_splits_by_half_and_right_and_uses_the_premium(tmp_path):
    fetch(tmp_path, opts=FakeOptions(premium=lambda e: 0.02))
    flat = fob.compare(tmp_path / "options", 0.063)
    assert flat["calls_median_gap"] > 0.063 and flat["puts_median_gap"] > 0.063    # the market is dearer
    res = fob.compare(tmp_path / "options", 0.063, 20, None, 0.02, "add")
    assert res["median_gap"] == pytest.approx(0.0, abs=1e-9)
    for h in ("fit", "oos"):
        assert set(res["by_half"][h]) >= {"C", "P", "all"} and res["by_half"][h]["both_within_half_spread"]
    assert res["by_half"]["fit"]["all"]["days"] + res["by_half"]["oos"]["all"]["days"] == res["days"]


def test_fit_chooses_on_the_first_half_only_and_reports_the_second(tmp_path):
    # Feb-Jun contracts carry +2 points over realised volatility, Jul-Nov +5: the fit must find 2 points from the
    # first half alone and show the second half missing.
    fetch(tmp_path, opts=FakeOptions(premium=lambda e: 0.02 if e.month <= 6 else 0.05))
    grids = {"add": [i * 0.005 for i in range(0, 13)], "mult": [i * 0.05 for i in range(0, 13)]}
    res = fob.fit(tmp_path / "options", 0.063, None, windows=(10, 20), grids=grids)
    assert res["chosen"] == {"vol_window_days": 20, "vol_premium_kind": "add", "vol_premium": pytest.approx(0.02)}
    row = next(r for r in res["rows"] if r["vol_window_days"] == 20 and r["vol_premium_kind"] == "add")
    assert row["fit"]["worst_median"] == pytest.approx(0.0, abs=1e-9)
    assert row["oos"]["worst_median"] > 0.063 and not row["oos"]["both_within_half_spread"]
    assert row["oos_at_premium_0"]["worst_median"] > row["oos"]["worst_median"]
    assert res["fit_days"] < res["days"]


# --- 27.6 (A13, D102, finding U2-B): SPY starts early enough for the longest volatility window the fit tries ---
# Made-up prices; no fetch, no network. The calendar is the real XNYS one, installed with the project.

def _xnys_sessions(first, last):
    from engine.data import SessionClock
    clock = SessionClock(first=first, last=last)
    assert clock.uses_calendar
    return clock.sessions(first, last)


def test_a13_spy_start_leaves_61_xnys_closes_before_the_first_contracts_first_window_day():
    first_day = fob.window(fob.expiries()[0])[0]
    assert first_day == date(2023, 12, 18)
    before = [d for d in _xnys_sessions(date(2023, 1, 1), first_day) if fob.SPY_START <= d < first_day]
    assert len(before) >= max(fob.FIT_WINDOWS) + 1 == 61
    # the start is the latest that does so, not a margin typed in
    assert len([d for d in before if d > fob.SPY_START]) < 61


def test_a13_the_old_start_left_only_54_closes():
    first_day = fob.window(fob.expiries()[0])[0]
    old = [d for d in _xnys_sessions(date(2023, 1, 1), first_day) if date(2023, 10, 2) <= d < first_day]
    assert len(old) == 54


def test_a13_history_start_counts_closes_back_from_a_day():
    days = _xnys_sessions(date(2023, 1, 1), date(2024, 1, 31))
    for need in (1, 20, 61):
        start = fob.history_start(date(2024, 1, 22), need)
        assert len([d for d in days if start <= d < date(2024, 1, 22)]) == need
        assert start in days
    with pytest.raises(ValueError):
        fob.history_start(date(2024, 1, 22), 0)


def _synthetic_fetched_set(tmp_path, spy_start):
    """A fetched set as run_fetch writes it, for the first contract only, from made-up closes."""
    out = tmp_path / "set"
    out.mkdir()
    days = _xnys_sessions(spy_start, date(2024, 3, 29))
    spy = [fob.Row(d, 470 + 5 * math.sin(i / 3), 471 + 5 * math.sin(i / 3), 469 + 5 * math.sin(i / 3),
                   470 + 5 * math.sin(i / 3), 1e6) for i, d in enumerate(days)]
    fob._write_rows(spy, out / "spy_raw_daily.csv")
    exp = fob.expiries()[0]
    s, t = fob.window(exp)
    sym = fob.occ_symbol("SPY", exp, "C", 470.0)
    fob._write_rows([fob.Row(d, 5.0, 5.5, 4.5, 5.0, 10.0) for d in days if s <= d <= t], out / f"{sym}.csv")
    (out / "meta.json").write_text(json.dumps({"contracts": [
        {"symbol": sym, "expiry": exp.isoformat(), "start": s.isoformat(), "end": t.isoformat()}]}),
        encoding="utf-8")
    return out


def test_a13_fit_windows_keep_every_contract_day_the_20_day_window_keeps(tmp_path):
    out = _synthetic_fetched_set(tmp_path, fob.SPY_START)
    only20 = [o["day"] for o in fob.observations(out, None, (20,))]
    every = [o["day"] for o in fob.observations(out, None, fob.FIT_WINDOWS)]
    assert len(only20) == 20 and every == only20


def test_a13_the_old_start_dropped_contract_days_at_the_longest_window(tmp_path):
    out = _synthetic_fetched_set(tmp_path, date(2023, 10, 2))
    assert len(fob.observations(out, None, (20,))) == 20
    assert len(fob.observations(out, None, fob.FIT_WINDOWS)) == 13


def test_a13_the_fetch_asks_for_spy_from_that_start(tmp_path):
    stock = FakeStock()
    fetch(tmp_path, stock=stock)
    assert stock.calls and stock.calls[0][1] == fob.SPY_START


def test_a13_without_the_calendar_the_start_is_never_later(monkeypatch):
    import engine.data as data
    real = data.SessionClock
    monkeypatch.setattr(data, "SessionClock", lambda first=None, last=None: real(first, last, use_calendar=False))
    day = fob.window(fob.expiries()[0])[0]
    assert fob.history_start(day, 61) <= fob.SPY_START

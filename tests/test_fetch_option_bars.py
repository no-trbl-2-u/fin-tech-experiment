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
from engine.options import bs_price, parse_occ, realised_vol, years_to_expiry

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

    def __init__(self, bias=0.0, late=False, fail=False):
        self.bias, self.late, self.fail, self.calls = bias, late, fail, []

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
                m = bs_price(c.right, SPY[d], c.strike, years_to_expiry(d, c.expiry), 0.0, realised_vol(hist, 20))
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
    assert fob.main(["--compare", "--out", str(tmp_path / "options"), "--json", str(j)]) == 0
    assert json.loads(j.read_text())["median_gap"] == pytest.approx(0.02, abs=1e-6)

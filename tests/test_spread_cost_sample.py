"""Tests for scripts/spread_cost_sample.py (plan 44.6): fake clients only, no network, no keys."""
import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import spread_cost_sample as sample  # noqa: E402
from engine.spreadtrade import config as sc  # noqa: E402

CFG = sc.load()
NOW = datetime(2026, 12, 16, 17, 0, tzinfo=timezone.utc)   # Wednesday 12:00 New York


class FakeStock:
    def __init__(self, prices):
        self.prices = prices

    def get_stock_latest_quote(self, req):
        return {s: NS(bid_price=self.prices[s] - 0.01, ask_price=self.prices[s] + 0.01) for s in req.symbol_or_symbols}


class FakeData:
    """Answers every symbol with a quote `half` either side of 3.00, `age` seconds old; `drop` symbols unanswered."""
    def __init__(self, now, half=0.05, age=1.0, drop=(), crossed=()):
        self.now, self.half, self.age, self.drop, self.crossed = now, half, age, set(drop), set(crossed)
        self.calls = 0

    def get_option_latest_quote(self, req):
        self.calls += 1
        out = {}
        for s in req.symbol_or_symbols:
            if s in self.drop:
                continue
            bid, ask = 3 - self.half, 3 + self.half
            if s in self.crossed:
                bid, ask = ask, bid
            out[s] = NS(bid_price=bid, ask_price=ask, timestamp=self.now - timedelta(seconds=self.age))
        return out


@pytest.fixture(autouse=True)
def _leave_no_alpaca_import():
    """The quote reader imports alpaca-py when called; another test file asserts it is absent from sys.modules."""
    before = set(sys.modules)
    yield
    for m in set(sys.modules) - before:
        if m == "alpaca" or m.startswith("alpaca."):
            del sys.modules[m]


STOCK = FakeStock({"SPY": 720.2, "QQQ": 610.6, "IWM": 250.4})


def reading(now=NOW, **kw):
    return sample.take_reading(STOCK, FakeData(now, **kw), now, CFG)


def test_expiry_is_friday_nearest_30_days():
    assert sample.pick_expiry(date(2026, 12, 16)) == date(2027, 1, 15)   # 30 days out exactly
    for d in range(60):
        day = date(2026, 12, 1) + timedelta(days=d)
        f = sample.pick_expiry(day)
        assert f.weekday() == 4 and 21 <= (f - day).days <= 42


def test_spread_set_is_fixed_and_hand_checked():
    s = sample.spread_set("SPY", 720.2, date(2027, 1, 15))
    assert s == sample.spread_set("SPY", 720.2, date(2027, 1, 15))
    assert len(s) == 12
    by = {x["id"]: x for x in s}
    d = by["SPY-debit-C-720-722"]
    assert (d["long"], d["short"], d["width"]) == ("SPY270115C00720000", "SPY270115C00722000", 2)
    assert by["SPY-debit-P-720-715"]["short"] == "SPY270115P00715000"
    # far put = 720.2 x 0.975 = 702.2 -> 702: sells 702, buys 701
    c = by["SPY-credit-P-701-702"]
    assert (c["long"], c["short"]) == ("SPY270115P00701000", "SPY270115P00702000")
    # far call = 720.2 x 1.025 = 738.2 -> 738: sells 738, buys 743 at width 5
    assert by["SPY-credit-C-743-738"]["long"] == "SPY270115C00743000"


def test_reading_records_legs_net_and_feed():
    r = reading()
    assert r["feed"] == "indicative" and r["date"] == "2026-12-16" and r["time"] == "12:00:00"
    assert r["expiry"] == "2027-01-15" and len(r["spreads"]) == 36 and r["skipped"] == []
    s = r["spreads"][0]
    assert s["long_leg"]["bid"] == "2.95" and s["long_leg"]["width"] == "0.10" and s["long_leg"]["age_s"] == 1.0
    assert float(s["net_mid"]) == 0.0
    assert float(s["net_width"]) == pytest.approx(0.20)
    json.dumps(r)


def test_one_request_for_all_legs():
    d = FakeData(NOW)
    sample.take_reading(STOCK, d, NOW, CFG)
    assert d.calls == 1


def test_refuses_when_market_closed():
    for now in (datetime(2026, 12, 17, 2, 0, tzinfo=timezone.utc),      # night
                datetime(2026, 12, 19, 17, 0, tzinfo=timezone.utc),     # Saturday
                datetime(2026, 12, 16, 14, 0, tzinfo=timezone.utc)):    # 09:00 New York, before the session
        with pytest.raises(sample.SampleError, match="market closed"):
            sample.take_reading(STOCK, FakeData(now), now, CFG)


def test_refuses_stale_quotes_and_writes_nothing(tmp_path, capsys):
    with pytest.raises(sample.SampleError, match="older than"):
        reading(age=CFG.max_quote_age_s + 1)
    code = sample.main(["--read", "--out", str(tmp_path)], stock_client=STOCK,
                       data_client=FakeData(NOW, age=500), now=NOW, cfg=CFG)
    assert code == 2 and "refused" in capsys.readouterr().err and list(tmp_path.iterdir()) == []


def test_main_closed_refuses_before_any_client(tmp_path, capsys):
    closed = datetime(2026, 12, 19, 17, 0, tzinfo=timezone.utc)
    code = sample.main(["--read", "--out", str(tmp_path)], now=closed, cfg=CFG, env={})
    assert code == 2 and "market closed" in capsys.readouterr().err


def test_missing_and_crossed_legs_skip_their_spreads_only():
    base = reading()
    sym = base["spreads"][0]["long"]
    r = reading(drop=[sym])
    assert any(k["reason"] == "quote_missing" for k in r["skipped"]) and len(r["spreads"]) < 36
    r = reading(crossed=[sym])
    assert any(k["reason"] == "quote_crossed" for k in r["skipped"])
    every = [s[k] for s in base["spreads"] for k in ("long", "short")]
    with pytest.raises(sample.SampleError, match="no spread"):
        sample.take_reading(STOCK, FakeData(NOW, drop=every), NOW, CFG)


def test_main_writes_one_file_per_run(tmp_path):
    out = tmp_path / "cs"
    assert sample.main(["--read", "--out", str(out)], stock_client=STOCK, data_client=FakeData(NOW), now=NOW, cfg=CFG) == 0
    assert [p.name for p in out.iterdir()] == ["reading-20261216-120000.json"]
    later = NOW + timedelta(minutes=5)
    assert sample.main(["--read", "--out", str(out)], stock_client=STOCK, data_client=FakeData(later), now=later, cfg=CFG) == 0
    assert len(list(out.iterdir())) == 2
    # the same second twice is refused, not overwritten
    assert sample.main(["--read", "--out", str(out)], stock_client=STOCK, data_client=FakeData(later), now=later, cfg=CFG) == 2


def _write_days(out, days, half=0.05):
    for d in days:
        now = datetime(2026, 12, d, 17, 0, tzinfo=timezone.utc)
        sample.write_reading(sample.take_reading(STOCK, FakeData(now, half=half), now, CFG), out)


def test_summarise_refuses_under_three_days(tmp_path, capsys):
    _write_days(tmp_path, [14, 15])
    with pytest.raises(sample.SampleError, match="2 market day"):
        sample.summarise(tmp_path)
    # two readings on one day are still one day
    now = datetime(2026, 12, 15, 17, 5, tzinfo=timezone.utc)
    sample.write_reading(sample.take_reading(STOCK, FakeData(now), now, CFG), tmp_path)
    assert sample.main(["--summarise", "--out", str(tmp_path)]) == 2
    assert "market day" in capsys.readouterr().err
    assert sample.main(["--summarise", "--out", str(tmp_path / "none")]) == 2


def test_summarise_hand_worked_numbers(tmp_path, capsys):
    _write_days(tmp_path, [14, 15, 16])
    s = sample.summarise(tmp_path)
    assert s["days"] == ["2026-12-14", "2026-12-15", "2026-12-16"] and s["readings"] == 3
    assert s["leg_half_width_usd"] == 0.05           # every leg 2.95 / 3.05
    assert s["leg_half_width_frac"] == round(0.05 / 3, 4)
    assert sample.main(["--summarise", "--out", str(tmp_path)]) == 0
    assert json.loads(capsys.readouterr().out)["leg_half_width_usd"] == 0.05


def test_summarise_refuses_bad_file(tmp_path):
    _write_days(tmp_path, [14, 15, 16])
    (tmp_path / "reading-bad.json").write_text("{}")
    with pytest.raises(sample.SampleError, match="not a usable reading"):
        sample.summarise(tmp_path)


def test_no_order_call_no_config_write_no_forbidden_import():
    src = (ROOT / "scripts" / "spread_cost_sample.py").read_text()
    for word in ("submit_order", "place_order", "cancel_order", "get_option_bars", "get_stock_bars"):
        assert word not in src
    assert "options.yaml" not in src.split('"""', 2)[2]
    assert "ALPACA_API" not in src and "import engine.cryptotrade" not in src and "engine.daytrade" not in src

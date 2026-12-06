"""Cash at the risk-free rate (plan/18 chunk 18.11, acceptance A11).

Off by default: a broker, grid or spec without `cash_rate` gives the numbers it gave before. With it, cash held
overnight earns the day's simple rate from a `date,rf` file (data/long/rf_daily.csv), clamped at the tuning end."""
import json
import os
import sys
from datetime import date, timedelta

import pytest
import yaml

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import run_grid as cli  # noqa: E402

from engine import grid
from engine.broker import BrokerError, Order, SimBroker
from engine.data import DataError, load_rate_csv
from engine.ledger import Ledger
from helpers import COSTS_PATH, costs, relaxed_limits
from synth import make_bars, weekdays, write_csv

D = weekdays(date(2020, 1, 6), 4)


def write_rates(path, dates, rate):
    path.write_text("date,rf\n" + "".join(f"{d.isoformat()},{rate}\n" for d in dates))
    return path


# ---- the rate file --------------------------------------------------------------------------------

def test_load_rate_csv_reads_simple_daily_rates(tmp_path):
    r = load_rate_csv(write_rates(tmp_path / "rf.csv", D, 0.0001))
    assert r == {d: 0.0001 for d in D}


def test_load_rate_csv_never_returns_a_date_after_the_tuning_end(tmp_path):
    ds = [date(2024, 11, 29), date(2024, 12, 2), date(2024, 12, 3), date(2026, 12, 3)]
    r = load_rate_csv(write_rates(tmp_path / "rf.csv", ds, 0.0002))
    assert sorted(r) == ds[:2]


@pytest.mark.parametrize("body", [
    "date,rate\n2020-01-06,0.0001\n",          # header
    "date,rf\n2020-01-06,nan\n",               # not finite
    "date,rf\n2020-01-06,0.5\n",               # not a daily rate
    "date,rf\n2020-01-07,0.0001\n2020-01-06,0.0001\n",   # descending
    "date,rf\n2020-01-06,0.0001\n2020-01-06,0.0001\n",   # duplicate
    "date,rf\n",                               # empty
])
def test_load_rate_csv_fails_closed(tmp_path, body):
    p = tmp_path / "rf.csv"
    p.write_text(body)
    with pytest.raises(DataError):
        load_rate_csv(p)


def test_load_rate_csv_refuses_forward_data(tmp_path):
    p = tmp_path / "data" / "forward" / "rf.csv"
    p.parent.mkdir(parents=True)
    write_rates(p, D, 0.0001)
    with pytest.raises(DataError):
        load_rate_csv(p)


# ---- the broker -----------------------------------------------------------------------------------

def broker(tmp_path, rates=None, cash=10_000):
    return SimBroker(cash, relaxed_limits(), costs(), Ledger(tmp_path / "l.jsonl"), cash_rate=rates)


def test_default_broker_pays_nothing_on_cash(tmp_path):
    b = broker(tmp_path)
    for bar in make_bars(D, [100] * 4):
        b.begin_session(bar); b.mark_close(bar)
    assert b.cash() == 10_000 and b.interest == 0.0
    assert "interest" not in b.tax_report()


def test_cash_held_overnight_earns_the_days_rate(tmp_path):
    b = broker(tmp_path, {d: 0.001 for d in D})
    for bar in make_bars(D, [100] * 4):
        b.begin_session(bar); b.mark_close(bar)
    # no interest on the first session (no cash was held the night before); then three nights
    assert b.cash() == pytest.approx(10_000 * 1.001 ** 3)
    assert b.interest == pytest.approx(10_000 * (1.001 ** 3 - 1))


def test_only_cash_earns_and_a_second_bar_on_the_same_date_pays_nothing_twice(tmp_path):
    b = broker(tmp_path, {d: 0.001 for d in D})
    spy, ief = make_bars(D, [100] * 4), make_bars(D, [50] * 4, symbol="IEF")
    b.begin_session(spy[0]); b.begin_session(ief[0]); b.mark_close(spy[0]); b.mark_close(ief[0])
    b.begin_session(spy[1]); b.begin_session(ief[1])
    assert b.cash() == pytest.approx(10_000 * 1.001)            # once, though two bars began the session
    b.submit(Order("SPY", "buy", 50, est_price=100, signal_date=D[0]))
    cash_after_buy = b.cash()
    b.mark_close(spy[1]); b.mark_close(ief[1])
    b.begin_session(spy[2])
    assert b.cash() == pytest.approx(cash_after_buy * 1.001)    # the shares earn nothing, the cash does


def test_a_session_with_no_rate_fails_closed(tmp_path):
    b = broker(tmp_path, {D[0]: 0.001})
    bars = make_bars(D, [100] * 4)
    b.begin_session(bars[0]); b.mark_close(bars[0])
    with pytest.raises(BrokerError):
        b.begin_session(bars[1])


def test_interest_is_taxed_with_realised_gains(tmp_path):
    b = broker(tmp_path, {d: 0.001 for d in D})
    for bar in make_bars(D, [100] * 4):
        b.begin_session(bar); b.mark_close(bar)
    t = b.tax_report()
    assert t["interest"] == pytest.approx(b.interest)
    assert t["estimated_tax"] == pytest.approx(t["short_term_tax_rate"] * b.interest)


# ---- the grid -------------------------------------------------------------------------------------

@pytest.fixture
def env(tmp_path):
    dates = weekdays(date(2018, 1, 2), 1000)
    closes = [100 + (i % 120) * 0.5 - (i % 37) * 0.8 + i * 0.01 for i in range(len(dates))]   # in and out
    write_csv(tmp_path / "spy.csv", dates, closes)
    write_rates(tmp_path / "rf.csv", dates, 0.0002)
    lim = relaxed_limits()
    (tmp_path / "limits.yaml").write_text(yaml.safe_dump(lim))
    spec = {"symbols": ["SPY"], "csv": str(tmp_path / "spy.csv"),
            "window": {"start": dates[60].isoformat(), "end": dates[-1].isoformat()},
            "strategies": [{"name": "buyhold"}, {"name": "trend_weekly", "weeks": [4]}],
            "dials": {"cost_multiplier": [1]},
            "limits": str(tmp_path / "limits.yaml"), "costs": COSTS_PATH}
    return tmp_path, dates, spec


def test_spec_without_cash_rate_is_unchanged(env):
    t, _, spec = env
    s = grid.load_spec(spec)
    assert s["cash_rate"] is None
    r = grid.run_grid(s)
    assert "cash_rate" not in r["meta"]
    assert all("cash_interest" not in x["metrics"] for x in r["results"])


def test_cash_rate_zero_gives_the_same_numbers_as_none(env):
    t, dates, spec = env
    write_rates(t / "zero.csv", dates, 0.0)
    a = grid.run_grid(grid.load_spec(spec))
    b = grid.run_grid(grid.load_spec({**spec, "cash_rate": str(t / "zero.csv")}))
    for x, y in zip(a["results"], b["results"]):
        for k, v in x["metrics"].items():
            assert y["metrics"][k] == v, k
        assert y["metrics"]["cash_interest"] == 0.0


def test_cash_rate_lifts_a_rule_that_sits_in_cash_and_not_the_benchmark(env):
    t, _, spec = env
    a = grid.run_grid(grid.load_spec(spec))
    b = grid.run_grid(grid.load_spec({**spec, "cash_rate": str(t / "rf.csv")}))
    assert b["meta"]["cash_rate"] == str(t / "rf.csv")
    hold_a, trend_a = a["results"]
    hold_b, trend_b = b["results"]
    assert trend_b["metrics"]["cash_interest"] > 0
    assert trend_b["metrics"]["total_return"] > trend_a["metrics"]["total_return"]
    assert trend_b["metrics"]["benchmark_total_return"] == trend_a["metrics"]["benchmark_total_return"]
    # buy-and-hold is all in after day one: only the cash buffer left over from sizing earns
    assert hold_b["metrics"]["cash_interest"] < trend_b["metrics"]["cash_interest"]
    # the doubled-cost run earns on its cash too
    assert trend_b["stressed"]["total_return"] > trend_a["stressed"]["total_return"]


def test_warmup_bars_before_window_start_feed_the_signal_but_are_not_scored(env, monkeypatch):
    t, dates, spec = env
    seen = []
    real = grid.TrendSMAWeekly.target_weights

    def spy(self, bars, ctx):
        seen.append(len(bars))
        return real(self, bars, ctx)

    monkeypatch.setattr(grid.TrendSMAWeekly, "target_weights", spy)
    r = grid.run_grid(grid.load_spec(spec))
    assert r["results"][1]["metrics"]["start"] == dates[60].isoformat()     # scored from window.start
    assert seen[0] == 61                                     # 60 warmup bars plus the first scored one


def test_a_rate_file_that_misses_a_session_refuses_the_grid(env):
    t, dates, spec = env
    write_rates(t / "short.csv", dates[:300], 0.0002)       # ends before the tuning end
    with pytest.raises(grid.GridError):
        grid.run_grid(grid.load_spec({**spec, "cash_rate": str(t / "short.csv")}))


def test_bad_cash_rate_key_refused(env):
    _, _, spec = env
    with pytest.raises(grid.GridError):
        grid.load_spec({**spec, "cash_rate": 3})


def test_cli_pins_the_rate_file(env):
    t, _, spec = env
    (t / "exp").mkdir()
    (t / "exp" / "0021-x.md").write_text("- id: 0021\n- status: shakedown\n- grid size: 2\n")
    (t / "spec.yaml").write_text(yaml.safe_dump({**spec, "cash_rate": str(t / "rf.csv")}))
    assert cli.main(["--spec", str(t / "spec.yaml"), "--experiment", "0021", "--out", str(t / "g.json"),
                     "--experiments-dir", str(t / "exp")]) == 0
    r = json.loads((t / "g.json").read_text())
    assert str(t / "rf.csv") in r["data_sha256"]


def test_no_test_bar_reaches_the_holdout():
    assert weekdays(date(2018, 1, 2), 1000)[-1] < date(2024, 12, 3)

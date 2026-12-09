"""Four readings of the engine that no spec said, and the Sharpe ratio, pinned (26.25, D85; CR-B to CR-F).

Each test pins what the code does today on made-up data (no number moves), and asserts that the spec file
holds the anchor sentence that says it. The sentences are read with whitespace collapsed, so a line break in
the spec does not matter. Ports of the audit's clean-room proofs `s1_open_mark.py`, `s2_qty_rounding.py`,
`s3_est_price.py` and `s4_tsmom.py` (docs/experiments/analysis-engine-audit-2026-12-08/proofs/cleanroom/).
"""
import math
import random
import statistics
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from engine import metrics
from engine.backtest import run
from engine.broker import Fill, Order, Rejection, SimBroker
from engine.data import Bar
from engine.generator import PERIODS, sharpe as generator_sharpe
from engine.ledger import Ledger
from engine.strategies import TSMOM, BuyAndHold, Context, floor_qty, weights_to_orders
from helpers import costs, relaxed_limits
from synth import make_bars

ROOT = Path(__file__).resolve().parent.parent

# ---- the anchor sentences (one per reading; a file listed for a sentence must hold it) ----------------------
OPEN_MARK = ("A session starts with the day-start equity taken from the previous close's marks and the held "
             "positions then marked at the open, so an overnight gap counts as that day's loss.")
DOUBLE_FLOOR = ("The target quantity is rounded down to 6 decimals, then the difference from the held quantity "
                "is rounded down to 6 decimals again.")
GOVERNOR_PRICE = ("The price handed to the governor is the last close, not the sizing price, so the position "
                  "cap is judged at the last close.")
TSMOM_RULE = ("`TSMOM(symbol, months=12)` holds (1.0) when the latest completed month-end close is strictly "
              "above the close `months` calendar months earlier, else cash (0.0); too few month-ends is cash, "
              "and a calendar month with no bar inside the look-back is cash.")
SHARPE = ("The Sharpe ratio is the mean of the daily returns over their sample standard deviation, times the "
          "square root of the periods a year (252 in the generator's ranking metric), with no risk-free rate "
          "taken off.")
SHARPE_POINTER = ("The Sharpe ratio it ranks by is the one `docs/specs/backtest-metrics.md` defines "
                  "(\"Sharpe ratio\").")


def spec_holds(path, sentence):
    text = " ".join((ROOT / path).read_text(encoding="utf-8").split())
    return " ".join(sentence.split()) in text


# ---- A55 (CR-B): the session start --------------------------------------------------------------------------

D0, D1, D_1 = date(2020, 4, 24), date(2020, 4, 27), date(2020, 4, 23)


def _gap_broker(tmp_path, open_px):
    """Buy 10 QQQ at 100, close the day at 100, then begin the next session at `open_px`. Zero costs, a 3% daily stop."""
    lim = relaxed_limits(daily_loss_stop_pct=3.0)
    lim.pop("daily_loss_stop_usd")
    b = SimBroker(2000.0, lim, costs(), Ledger(tmp_path / "l.jsonl"))
    day0 = make_bars([D0], [100.0], opens=[100.0], symbol="QQQ")[0]
    b.begin_session(day0)
    assert isinstance(b.submit(Order("QQQ", "buy", 10.0, est_price=100, signal_date=D_1)), Fill)
    b.mark_close(day0)
    day1 = make_bars([D1], [open_px], opens=[open_px], symbol="QQQ")[0]
    b.begin_session(day1)
    return b


def test_a55_the_day_starts_from_the_closing_marks_and_the_open_marks_the_holdings_so_a_gap_is_a_loss(tmp_path):
    b = _gap_broker(tmp_path, 93.0)                                    # a 7% gap down on 10 shares
    st = b._gov_state()
    assert st["equity"] == pytest.approx(1000.0 + 10 * 93.0)           # held shares marked at the open
    assert st["today_loss_usd"] == pytest.approx(70.0)                 # from 2,000 at the previous close
    r = b.submit(Order("QQQ", "buy", 5.0, est_price=100, signal_date=D0))
    assert isinstance(r, Rejection) and any("daily loss stop" in x for x in r.reasons)   # 70 > 3% of 1,930
    (tmp_path / "small").mkdir()
    small = _gap_broker(tmp_path / "small", 99.0)
    assert small._gov_state()["today_loss_usd"] == pytest.approx(10.0)                    # 0.5%: under the stop
    assert isinstance(small.submit(Order("QQQ", "buy", 5.0, est_price=100, signal_date=D0)), Fill)
    (tmp_path / "up").mkdir()
    up = _gap_broker(tmp_path / "up", 105.0)
    assert up._gov_state()["today_loss_usd"] == 0.0                                       # a gap up is no loss


def test_a55_the_spec_files_say_it():
    assert spec_holds("docs/specs/sim-broker.md", OPEN_MARK)
    assert spec_holds("docs/specs/governor.md", OPEN_MARK)


# ---- A56 (CR-C): the two roundings -----------------------------------------------------------------------------

def test_a56_the_target_is_floored_to_6_decimals_then_the_difference_is_floored_again():
    held, eq, px = 17.53088, 1956.9239723279536, 111.0
    orders = weights_to_orders({"QQQ": 0.75}, {"QQQ": held}, eq, {"QQQ": px}, date(2016, 2, 19), buffer=0.00515)
    raw = 0.75 * eq / (px * 1.00515)
    want = floor_qty(raw)
    assert want == 13.154712 and floor_qty(abs(raw - held)) == 4.376167      # flooring the difference alone
    assert [(o.side, o.qty) for o in orders] == [("sell", 4.376168)]         # not 4.376167
    assert orders[0].qty == floor_qty(abs(want - held))
    # a buy: floor(target), then floor(target - held)
    buy = weights_to_orders({"QQQ": 0.5}, {"QQQ": 2.123456}, 1000.0, {"QQQ": 7.0}, date(2016, 2, 19), buffer=0.0)
    t = floor_qty(0.5 * 1000.0 / 7.0)
    assert buy[0].side == "buy" and buy[0].qty == floor_qty(t - 2.123456)


def test_a56_the_spec_says_it():
    assert spec_holds("docs/specs/strategies.md", DOUBLE_FLOOR)


# ---- A57 (CR-D): the governor's price ---------------------------------------------------------------------------

def test_a57_the_order_carries_the_last_close_not_the_sizing_price(tmp_path):
    px, buffer = 100.0, 0.00515
    o = weights_to_orders({"QQQ": 1.0}, {}, 2000.0, {"QQQ": px}, D0, buffer=buffer)[0]
    assert o.est_price == px and o.qty == floor_qty(2000.0 / (px * (1 + buffer)))     # sized at 100.515, priced at 100
    # through the runner: the order record of a buy-and-hold run holds the signal bar's close
    ds = [D0 + timedelta(days=i) for i in range(3)]
    bars = make_bars(ds, [100.0, 101.0, 102.0], opens=[100.0, 100.5, 101.5], symbol="QQQ")
    led = Ledger(tmp_path / "l.jsonl")
    run(BuyAndHold("QQQ"), bars, SimBroker(2000.0, relaxed_limits(), costs(), led), led, ds[0], ds[-1])
    sent = [r["payload"]["order"] for r in led if r["kind"] == "order"]
    assert sent and sent[0]["est_price"] == 100.0                                      # the first bar's close, no buffer


def test_a57_the_position_cap_is_judged_at_the_last_close_not_the_sizing_price(tmp_path):
    # s3_est_price.py: 14.9 held at 100, a 0.2% gap down, a vol-target top-up to 100% of equity
    def top_up(est_price, sub):
        (tmp_path / sub).mkdir()
        b = SimBroker(2000.0, relaxed_limits(), costs(), Ledger(tmp_path / sub / "l.jsonl"))
        d0 = make_bars([D0], [100.0], opens=[100.0], symbol="QQQ")[0]
        b.begin_session(d0)
        assert isinstance(b.submit(Order("QQQ", "buy", 14.9, est_price=100, signal_date=D_1)), Fill)
        b.mark_close(d0)
        b.begin_session(make_bars([D1], [99.8], opens=[99.8], symbol="QQQ")[0])
        q = floor_qty(2000 / (100 * 1.00515) - 14.9)
        return b.submit(Order("QQQ", "buy", q, est_price=est_price, signal_date=D0))
    ok = top_up(100.0, "close")                                          # the last close: what the code hands over
    assert isinstance(ok, Fill)
    refused = top_up(100 * 1.00515, "sizing")                            # the sizing price: the cap would refuse
    assert isinstance(refused, Rejection) and any("max_position_pct" in x for x in refused.reasons)


def test_a57_the_spec_files_say_it():
    assert spec_holds("docs/specs/governor.md", GOVERNOR_PRICE)
    assert spec_holds("docs/specs/strategies.md", GOVERNOR_PRICE)


# ---- A58 (CR-E): TSMOM -----------------------------------------------------------------------------------------

def _month_bars(closes_by_month, skip=(), start=(2017, 1)):
    """One bar on the 20th of consecutive months from `start`, leaving out the months whose index is in `skip`."""
    bars = []
    for i, c in enumerate(closes_by_month):
        if i in skip:
            continue
        y, m = start[0] + (start[1] - 1 + i) // 12, (start[1] - 1 + i) % 12 + 1
        d = date(y, m, 20)
        bars.append(Bar("QQQ", d, c, c, c, c, 1e6, datetime(d.year, d.month, d.day, 21, tzinfo=timezone.utc)))
    return bars


def _calendar_reading(bars, months):
    """The rule as the spec words it, written by calendar month: the latest bar's month is the latest
    completed month-end (the call says it is a month-end); hold when its close is strictly above the close of
    the month `months` earlier; cash when any month from that one to the latest has no bar."""
    by_month = {}
    for b in bars:
        by_month[(b.date.year, b.date.month)] = b.close      # bars are in date order: the last of a month wins
    if not by_month:
        return 0.0
    y, m = max(by_month)
    idx = y * 12 + m - 1
    keys = [((idx - k) // 12, (idx - k) % 12 + 1) for k in range(months + 1)]
    if any(k not in by_month for k in keys):
        return 0.0                                           # too few month-ends, or a missing month in the look-back
    return 1.0 if by_month[keys[0]] > by_month[keys[-1]] else 0.0


def test_a58_tsmom_is_strictly_above_the_close_months_calendar_months_earlier_else_cash():
    ctx = Context(datetime(2030, 1, 1, tzinfo=timezone.utc), True, False)
    # s4_tsmom.py: 14 months, June 2017 has no bar, February 2017 is high
    closes = [100 + (30 if i == 1 else i) for i in range(14)]
    full, gap = _month_bars(closes), _month_bars(closes, skip={5})
    assert TSMOM("QQQ", 12).target_weights(full, ctx) == {"QQQ": 0.0}     # 113 against Feb's 131: cash
    assert _calendar_reading(full, 12) == 0.0
    flat_then_up = _month_bars([100.0] * 13 + [101.0])
    assert TSMOM("QQQ", 12).target_weights(flat_then_up, ctx) == {"QQQ": 1.0}
    assert TSMOM("QQQ", 12).target_weights(_month_bars([100.0] * 13 + [100.0]), ctx) == {"QQQ": 0.0}    # equal is cash
    assert TSMOM("QQQ", 12).target_weights(flat_then_up[1:], ctx) == {"QQQ": 1.0}                       # 13 month-ends: enough
    assert TSMOM("QQQ", 12).target_weights(flat_then_up[2:], ctx) == {"QQQ": 0.0}                       # 12: too few, cash
    assert TSMOM("QQQ", 12).target_weights(_month_bars([100.0] * 13 + [101.0], skip={5}), ctx) == {"QQQ": 0.0}
    assert _calendar_reading(_month_bars([100.0] * 13 + [101.0], skip={5}), 12) == 0.0
    assert TSMOM("QQQ", 12).target_weights(gap, ctx) == {"QQQ": _calendar_reading(gap, 12)} == {"QQQ": 0.0}


@pytest.mark.parametrize("months", [1, 3, 12])
def test_a58_the_engine_and_the_calendar_reading_agree_with_and_without_a_missing_month(months):
    rnd = random.Random(2026 + months)
    ctx = Context(datetime(2030, 1, 1, tzinfo=timezone.utc), True, False)
    seen = set()
    for _ in range(300):
        n = rnd.randint(1, months + 6)
        closes = [rnd.choice([90.0, 100.0, 110.0]) for _ in range(n)]
        skip = {i for i in range(n - 1) if rnd.random() < 0.15}          # never the latest month
        bars = _month_bars(closes, skip=skip)
        got = TSMOM("QQQ", months).target_weights(bars, ctx)["QQQ"]
        assert got == _calendar_reading(bars, months), (months, closes, skip)
        seen.add((bool(skip), got))
    assert {(False, 1.0), (False, 0.0), (True, 0.0)} <= seen            # holds, cash, and a gap that forces cash


def test_a58_the_spec_says_it():
    assert spec_holds("docs/specs/strategies.md", TSMOM_RULE)


# ---- A46 (CR-F): the Sharpe ratio ------------------------------------------------------------------------------

def test_a46_the_generators_sharpe_is_the_mean_over_the_sd_times_root_periods_from_the_metrics_volatility():
    rnd = random.Random(46)
    rets = [0.0008 + rnd.gauss(0, 0.01) for _ in range(120)]
    values = [2000.0]
    for r in rets:
        values.append(values[-1] * (1 + r))
    daily = [values[i + 1] / values[i] - 1 for i in range(len(values) - 1)]
    mean, sd = statistics.fmean(daily), statistics.stdev(daily)
    want = mean / sd * math.sqrt(252)                                    # no risk-free rate; sample sd; 252 a year
    assert generator_sharpe(values) == pytest.approx(want, abs=1e-12) and PERIODS == 252
    pts = [(date(2020, 1, 1) + timedelta(days=i), v) for i, v in enumerate(values)]
    vol = metrics.compute(pts, 252)["volatility"]                        # the sample sd of the same returns, x sqrt(252)
    assert vol == pytest.approx(sd * math.sqrt(252), abs=1e-12)
    assert mean * 252 / vol == pytest.approx(want, abs=1e-12)            # engine.metrics' volatility gives the same number
    assert generator_sharpe(values, periods=365) == pytest.approx(mean / sd * math.sqrt(365), abs=1e-12)
    assert generator_sharpe([100.0, 100.0, 100.0]) is None               # no spread: no Sharpe


def test_a46_the_specs_say_it():
    assert spec_holds("docs/specs/backtest-metrics.md", SHARPE)
    assert spec_holds("docs/specs/loop-log.md", SHARPE_POINTER)

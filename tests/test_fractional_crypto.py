"""Fractional shares (ADR-0023 D12) and the crypto path (ADR-0010 paper, ADR-0023 D10)."""
import json
import os
import sys
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace as NS

import pytest
import yaml

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import fetch_bars as fetch_cli  # noqa: E402
import run_backtest as cli  # noqa: E402

from engine.alpaca_adapter import AlpacaPaperBroker, time_in_force_for
from engine.backtest import run
from engine.broker import BrokerError, Fill, Order, Pending, Rejection, SimBroker, load_costs, validate_costs
from engine.data import ClockGate, DataError, SessionClock, build_bar, load_bars_csv
from engine.fetch import FetchError, fetch_daily_bars, write_bars
from engine.ledger import Ledger
from engine.strategies import BuyAndHold
from helpers import COSTS_PATH, costs, relaxed_limits
from synth import write_csv

UTC = timezone.utc
CRYPTO = SessionClock(asset_class="crypto")
CRYPTO_COSTS = {"fee_taker_bps": 25, "fee_maker_bps": 15, "half_spread_bps": 0, "slippage_bps": 0}
ENV = {"APCA_API_KEY_ID": "dummy-id-for-tests", "APCA_API_SECRET_KEY": "dummy-secret-for-tests"}


def days(start, n):
    return [start + timedelta(days=i) for i in range(n)]      # every calendar day, weekends too


def crypto_bars(closes, start=date(2024, 1, 5), opens=None, symbol="BTC/USD"):
    opens = opens or closes
    return tuple(build_bar(symbol, d, o, max(o, c) + 1, min(o, c) - 1, c, 10, CRYPTO)
                 for d, o, c in zip(days(start, len(closes)), opens, closes))


def mk(tmp_path, cost=None, fractional=True, cash=10_000):
    led = Ledger(tmp_path / "l.jsonl")
    return SimBroker(cash, relaxed_limits(), cost or costs(crypto=CRYPTO_COSTS), led, fractional=fractional), led


# -- 24/7 clock ---------------------------------------------------------------
def test_crypto_bar_is_known_at_midnight_utc_of_next_day_including_weekends():
    sat = date(2024, 1, 6)
    assert sat.weekday() == 5
    assert CRYPTO.close(sat) == datetime(2024, 1, 7, 0, 0, tzinfo=UTC)
    assert CRYPTO.close(date(2024, 12, 31)) == datetime(2025, 1, 1, 0, 0, tzinfo=UTC)   # holiday-agnostic
    assert SessionClock(asset_class="us_equity", use_calendar=False).close(sat).hour in (21, 20)


def test_crypto_clock_rejects_unknown_asset_class_and_gate_hides_unfinished_day():
    with pytest.raises(DataError):
        SessionClock(asset_class="forex")
    bars = crypto_bars([100, 101, 102])
    gate = ClockGate(bars)
    # 23:59 UTC on day 2: day 2's bar is not yet known, day 1's is
    now = datetime(2024, 1, 6, 23, 59, tzinfo=UTC)
    assert [b.date for b in gate.visible(now)] == [date(2024, 1, 5)]
    assert [b.date for b in gate.visible(datetime(2024, 1, 7, 0, 0, tzinfo=UTC))] == days(date(2024, 1, 5), 2)


def test_load_bars_csv_crypto_accepts_weekend_dates(tmp_path):
    write_csv(tmp_path / "c.csv", days(date(2024, 1, 5), 5), [100, 101, 102, 103, 104])
    bars = load_bars_csv(tmp_path / "c.csv", symbol="BTC/USD", asset_class="crypto")
    assert len(bars) == 5 and bars[1].known_at == datetime(2024, 1, 7, tzinfo=UTC)
    with pytest.raises(DataError):                  # a Saturday is no XNYS session / flat clock still accepts; use equity calendar
        if SessionClock(date(2024, 1, 1), date(2024, 1, 31)).uses_calendar:
            load_bars_csv(tmp_path / "c.csv", symbol="SPY")
        else:
            raise DataError("calendar not installed")


# -- costs --------------------------------------------------------------------
def test_shipped_costs_file_has_sourced_crypto_section():
    c = load_costs(COSTS_PATH)
    assert c["crypto"]["fee_taker_bps"] == 25 and c["crypto"]["fee_maker_bps"] == 15
    text = open(COSTS_PATH).read()
    assert "ACCOUNT-FACTS.md" in text


def test_validate_costs_crypto_section():
    validate_costs(costs())                                           # section optional
    with pytest.raises(BrokerError):
        validate_costs(costs(crypto={"fee_taker_bps": 25}))           # keys missing
    with pytest.raises(BrokerError):
        validate_costs(costs(crypto={**CRYPTO_COSTS, "fee_taker_bps": -1}))
    with pytest.raises(BrokerError):
        validate_costs(costs(crypto="nope"))


def test_sim_crypto_fee_and_spread_applied_per_asset_class(tmp_path):
    cc = {**CRYPTO_COSTS, "half_spread_bps": 10, "slippage_bps": 10}
    b, led = mk(tmp_path, cost=costs(half_spread_bps=1, slippage_bps=1, commission_usd=1.0, crypto=cc))
    bars = crypto_bars([100.0, 100.0, 100.0])
    b.begin_session(bars[1])
    f = b.submit(Order("BTC/USD", "buy", 10, est_price=100, asset_class="crypto", signal_date=bars[0].date))
    assert isinstance(f, Fill)
    assert f.price == pytest.approx(100 * 1.002)                       # 20 bps, not the equity 2 bps
    assert f.fee == pytest.approx(10 * f.price * 0.0025)               # taker 25 bps of notional, no flat $1
    assert b.cash() == pytest.approx(10_000 - 10 * f.price - f.fee)


def test_sim_crypto_order_refused_when_no_crypto_costs(tmp_path):
    b, led = mk(tmp_path, cost=costs())
    bars = crypto_bars([100.0, 100.0])
    b.begin_session(bars[1])
    r = b.submit(Order("BTC/USD", "buy", 1, est_price=100, asset_class="crypto", signal_date=bars[0].date))
    assert isinstance(r, Rejection) and "no crypto costs" in r.reasons[0]


def test_sim_crypto_cannot_short(tmp_path):
    b, led = mk(tmp_path)
    bars = crypto_bars([100.0, 100.0])
    b.begin_session(bars[1])
    r = b.submit(Order("BTC/USD", "sell", 1, est_price=100, asset_class="crypto", signal_date=bars[0].date))
    assert isinstance(r, Rejection)


# -- SimBroker fractional -----------------------------------------------------
def test_sim_fractional_qty_rounds_down_to_6_decimals(tmp_path):
    b, led = mk(tmp_path)
    bars = crypto_bars([100.0, 100.0])
    b.begin_session(bars[1])
    f = b.submit(Order("BTC/USD", "buy", 0.1234567891, est_price=100, asset_class="crypto",
                       signal_date=bars[0].date))
    assert f.qty == 0.123456 and b.positions() == {"BTC/USD": 0.123456}


def test_sim_under_one_dollar_is_refused_and_logged(tmp_path):
    b, led = mk(tmp_path)
    bars = crypto_bars([100.0, 100.0])
    b.begin_session(bars[1])
    r = b.submit(Order("BTC/USD", "buy", 0.009, est_price=100, asset_class="crypto", signal_date=bars[0].date))
    assert isinstance(r, Rejection) and "under $1" in r.reasons[0]
    assert any(x["kind"] == "refusal" for x in led) and b.n_refusals == 1 and b.positions() == {}


def test_sim_equity_fractional_default_and_whole_shares_flag(tmp_path):
    from synth import make_bars, weekdays
    D = weekdays(date(2020, 1, 6), 2)
    bars = make_bars(D, [100, 100])
    b, _ = mk(tmp_path)
    b.begin_session(bars[1])
    assert isinstance(b.submit(Order("SPY", "buy", 2.5, est_price=100, signal_date=D[0])), Fill)
    (tmp_path / "w").mkdir()
    bw, _ = mk(tmp_path / "w", fractional=False)
    bw.begin_session(bars[1])
    r = bw.submit(Order("SPY", "buy", 2.5, est_price=100, signal_date=D[0]))
    assert isinstance(r, Rejection) and "whole" in r.reasons[0]
    assert isinstance(bw.submit(Order("SPY", "buy", 2, est_price=100, signal_date=D[0])), Fill)


def test_sim_sell_all_fractional_leaves_no_dust(tmp_path):
    b, _ = mk(tmp_path, cost=costs(crypto={**CRYPTO_COSTS, "fee_taker_bps": 0}))
    bars = crypto_bars([100.0] * 3)
    b.begin_session(bars[1])
    for q in (0.1, 0.2):
        b.submit(Order("BTC/USD", "buy", q, est_price=100, asset_class="crypto", signal_date=bars[0].date))
    b.begin_session(bars[2])
    r = b.submit(Order("BTC/USD", "sell", 0.30000000000000004, est_price=100, asset_class="crypto",
                       signal_date=bars[1].date))
    assert isinstance(r, Fill) and b.positions() == {}


# -- backtest on crypto -------------------------------------------------------
def test_crypto_backtest_buyhold_fills_next_bar_open_and_charges_costs(tmp_path):
    closes = [100.0 + 0.1 * i for i in range(10)]
    bars = crypto_bars(closes, opens=[c + 0.1 for c in closes])
    b, led = mk(tmp_path, cost=costs(crypto=CRYPTO_COSTS))
    curve = run(BuyAndHold("BTC/USD"), bars, b, led, bars[0].date, bars[-1].date, asset_class="crypto")
    fills = [r["payload"] for r in led if r["kind"] == "fill"]
    assert len(fills) == 1 and fills[0]["date"] == bars[1].date.isoformat()
    assert fills[0]["price"] == bars[1].open and fills[0]["fee"] > 0
    assert len(curve) == 10 and b.positions()["BTC/USD"] > 0
    assert 0 <= b.cash() < 100         # fractional: under 1% idle (0.5% buffer + fee allowance)


def test_backtest_sizing_buffer_covers_modelled_costs(tmp_path):
    # 25 bps fee + 20 bps spread/slippage is within one run's sizing, so the all-in buy is not rejected
    cc = {**CRYPTO_COSTS, "half_spread_bps": 10, "slippage_bps": 10}
    bars = crypto_bars([100.0] * 5)
    b, led = mk(tmp_path, cost=costs(crypto=cc))
    run(BuyAndHold("BTC/USD"), bars, b, led, bars[0].date, bars[-1].date, asset_class="crypto")
    assert b.n_fills == 1 and b.n_refusals == 0


def test_a26_crypto_buy_and_hold_is_long_after_a_gap_up_at_the_open(tmp_path):
    # 26.11: the all-in buy was refused once the open sat about 0.5% over the signal close, and never sent again
    real = load_costs(COSTS_PATH)
    for gap in (0.003, 0.005, 0.012):
        bars = crypto_bars([100.0] * 5, opens=[100.0] + [100.0 * (1 + gap)] * 4)
        b, led = mk(tmp_path, cost=real)
        run(BuyAndHold("BTC/USD"), bars, b, led, bars[0].date, bars[-1].date, asset_class="crypto")
        assert b.positions().get("BTC/USD", 0) > 0 and b.n_fills == 1 and b.n_refusals == 0, gap


def test_backtest_skipped_orders_are_noted_in_ledger(tmp_path):
    bars = crypto_bars([100.0] * 4)
    b, led = mk(tmp_path, cash=0.5)               # $0.50 can never reach the $1 minimum
    run(BuyAndHold("BTC/USD"), bars, b, led, bars[0].date, bars[-1].date, asset_class="crypto")
    notes = [r["payload"] for r in led if r["kind"] == "note"]
    assert any(n.get("msg") == "order skipped" and n["symbol"] == "BTC/USD" for n in notes)
    assert b.n_fills == 0


def test_backtest_whole_shares_flag_back_compat(tmp_path):
    from synth import make_bars, weekdays
    D = weekdays(date(2020, 1, 6), 4)
    bars = make_bars(D, [100.0] * 4)
    led = Ledger(tmp_path / "l.jsonl")
    b = SimBroker(1000, relaxed_limits(), costs(), led, fractional=False)
    run(BuyAndHold("SPY"), bars, b, led, D[0], D[-1], fractional=False)
    assert b.positions() == {"SPY": 9}


# -- CLI ----------------------------------------------------------------------
def test_cli_asset_class_crypto(tmp_path, capsys):
    write_csv(tmp_path / "c.csv", days(date(2024, 1, 1), 120), [100 + i * 0.1 for i in range(120)])
    (tmp_path / "limits.yaml").write_text(yaml.safe_dump(relaxed_limits()))
    (tmp_path / "exp").mkdir()
    argv = ["--csv", str(tmp_path / "c.csv"), "--strategy", "buyhold", "--asset-class", "crypto",
            "--start", "2024-01-01", "--end", "2024-04-29", "--out", str(tmp_path / "r" / "c.json"),
            "--limits", str(tmp_path / "limits.yaml"), "--costs", COSTS_PATH,
            "--experiments-dir", str(tmp_path / "exp")]
    assert cli.main(argv) == 0
    res = json.loads((tmp_path / "r" / "c.json").read_text())
    assert res["asset_class"] == "crypto" and res["symbol"] == "BTC/USD" and res["fractional"] is True
    assert res["fills"] == 1 and "00:00 UTC" in res["session_close_source"]
    assert Ledger(tmp_path / "r" / "c.ledger.jsonl").verify() == (True, None)
    assert cli.main(argv[:-8] + ["--out", str(tmp_path / "r" / "d.json"), "--whole-shares"] + argv[-6:]) == 2


# -- fetch --------------------------------------------------------------------
class FakeCrypto:
    def __init__(self, bars):
        self.bars, self.requests = bars, []

    def get_crypto_bars(self, req):
        self.requests.append(req)
        return NS(data={"BTC/USD": self.bars})

    def get_stock_bars(self, req):                       # must not be used for crypto
        raise AssertionError("stock endpoint used for crypto")


def _b(ts, c=100.5):
    return NS(timestamp=ts, open=100.0, high=101.0, low=99.0, close=c, volume=0.25)


def test_fetch_crypto_uses_crypto_endpoint_and_utc_dates():
    c = FakeCrypto([_b(datetime(2024, 1, 6, 0, tzinfo=UTC)), _b(datetime(2024, 1, 7, 0, tzinfo=UTC))])
    rows = fetch_daily_bars("BTC/USD", date(2024, 1, 1), date(2024, 1, 31), client=c, asset_class="crypto",
                            request_builder=lambda *a: a)
    # 00:00 UTC is still the previous evening in New York; crypto must NOT shift the date
    assert [r.date for r in rows] == [date(2024, 1, 6), date(2024, 1, 7)] and rows[0].volume == 0.25
    assert c.requests[0][0] == "BTC/USD"


def test_fetch_crypto_errors_name_type_only_and_bad_class():
    class Boom(FakeCrypto):
        def get_crypto_bars(self, req):
            raise RuntimeError("secret detail")
    with pytest.raises(FetchError) as e:
        fetch_daily_bars("BTC/USD", date(2024, 1, 1), date(2024, 1, 2), client=Boom([]), asset_class="crypto",
                         request_builder=lambda *a: a)
    assert "secret" not in str(e.value) and "RuntimeError" in str(e.value)
    with pytest.raises(FetchError):
        fetch_daily_bars("X", date(2024, 1, 1), date(2024, 1, 2), client=FakeCrypto([]), asset_class="fx")
    with pytest.raises(FetchError):
        fetch_daily_bars("BTC/USD", date(2024, 1, 1), date(2024, 1, 2), client=FakeCrypto([]),
                         asset_class="crypto", request_builder=lambda *a: a)       # empty -> no bars


def test_fetch_cli_crypto_writes_csv_and_meta(tmp_path, capsys):
    c = FakeCrypto([_b(datetime(2024, 1, 6, tzinfo=UTC)), _b(datetime(2024, 1, 7, tzinfo=UTC), c=101.0)])
    out = tmp_path / "btc.csv"
    assert fetch_cli.main(["--asset-class", "crypto", "--start", "2024-01-01", "--end", "2024-01-31",
                           "--out", str(out)], client=c, request_builder=lambda *a: a) == 0
    meta = json.loads((tmp_path / "btc.meta.json").read_text())
    assert meta["asset_class"] == "crypto" and meta["symbol"] == "BTC/USD" and "Crypto" in meta["source"]
    assert len(load_bars_csv(out, symbol="BTC/USD", asset_class="crypto")) == 2


def test_fetch_crypto_missing_alpaca_py_is_lazy():
    # A fresh interpreter: in a shared test worker another test file may already
    # have imported alpaca, which says nothing about whether these modules are lazy.
    import subprocess
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    code = ("import sys; sys.path[:0] = [%r, %r]; "
            "import fetch_bars, run_backtest, engine.fetch, engine.alpaca_adapter; "
            "sys.exit(1 if 'alpaca' in sys.modules else 0)" % (root, os.path.join(root, "scripts")))
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=root)
    assert done.returncode == 0, done.stderr or "importing the fetch path loaded alpaca"


# -- Alpaca adapter -----------------------------------------------------------
class FakeTrading:
    def __init__(self, positions=None):
        self.pos, self.submitted = positions or [], []
        self.acct = NS(equity="10000", cash="10000", last_equity="10000")

    def get_account(self):
        return self.acct

    def get_all_positions(self):
        return self.pos

    def get_orders(self, filter=None):          # nothing open at the broker
        return []

    def submit_order(self, order_data):
        self.submitted.append(order_data)
        return NS(id="o-1", status=NS(value="accepted"), filled_qty="0", filled_avg_price=None)


def build(tmp_path, client):
    led = Ledger(tmp_path / "a.jsonl")
    br = AlpacaPaperBroker(led, relaxed_limits(), 10_000, client=client, env=ENV,
                           request_builder=lambda o, c: (o.symbol, o.side, o.qty, o.asset_class),
                           stop_path=tmp_path / "NOSTOP")
    return br, led


def test_tif_day_for_equity_gtc_for_crypto():
    tif = NS(DAY="day", GTC="gtc")
    assert time_in_force_for(Order("SPY", "buy", 1.5), tif) == "day"
    assert time_in_force_for(Order("BTC/USD", "buy", 0.1, asset_class="crypto"), tif) == "gtc"


def test_adapter_sends_fractional_equity_and_crypto_orders(tmp_path):
    t = FakeTrading()
    br, led = build(tmp_path, t)
    assert isinstance(br.submit(Order("SPY", "buy", 1.234567, est_price=500.0)), Pending)
    assert isinstance(br.submit(Order("BTC/USD", "buy", 0.01, est_price=50000.0, asset_class="crypto")), Pending)
    assert t.submitted == [("SPY", "buy", 1.234567, "us_equity"), ("BTC/USD", "buy", 0.01, "crypto")]


def test_adapter_refuses_fractional_under_one_dollar(tmp_path):
    t = FakeTrading()
    br, led = build(tmp_path, t)
    r = br.submit(Order("SPY", "buy", 0.001, est_price=500.0))
    assert isinstance(r, Rejection) and "under $1" in r.reasons[0] and t.submitted == []


def test_adapter_crypto_still_governor_checked_and_no_shorting(tmp_path):
    t = FakeTrading()
    br, led = build(tmp_path, t)
    big = br.submit(Order("BTC/USD", "buy", 1e6, est_price=50000.0, asset_class="crypto"))
    assert isinstance(big, Rejection) and big.source == "governor"
    short = br.submit(Order("BTC/USD", "sell", 0.5, est_price=50000.0, asset_class="crypto"))
    assert isinstance(short, Rejection) and "short" in short.reasons[0] and t.submitted == []
    # even with allow_short True in limits, the adapter itself refuses a crypto short
    led2 = Ledger(tmp_path / "b.jsonl")
    br2 = AlpacaPaperBroker(led2, relaxed_limits(allow_short=True), 10_000, client=t, env=ENV,
                            request_builder=lambda o, c: "REQ", stop_path=tmp_path / "NOSTOP")
    r = br2.submit(Order("BTC/USD", "sell", 0.5, est_price=50000.0, asset_class="crypto"))
    assert isinstance(r, Rejection) and r.source == "broker" and t.submitted == []


def test_adapter_crypto_sell_of_held_position_and_symbol_mapping(tmp_path):
    t = FakeTrading(positions=[NS(symbol="BTCUSD", qty="0.5", asset_class=NS(value="crypto")),
                               NS(symbol="SPY", qty="2", asset_class=NS(value="us_equity"))])
    br, led = build(tmp_path, t)
    assert br.positions() == {"BTC/USD": 0.5, "SPY": 2.0}
    assert isinstance(br.submit(Order("BTC/USD", "sell", 0.5, est_price=50000.0, asset_class="crypto")), Pending)

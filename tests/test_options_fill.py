"""SimBroker fills long calls and puts (plan 05.3, acceptance A2)."""
import copy
import math
import os
from datetime import date

import pytest

from engine.broker import BrokerError, Fill, Order, Rejection, SimBroker
from engine.ledger import Ledger
from engine.options import OPTION_MODEL, fees, fill_price, load_options_config, model_price, parse_occ
from engine.reconcile import reconcile_broker
from helpers import ROOT, costs, relaxed_limits
from synth import make_bars, weekdays

OPTS = load_options_config(os.path.join(ROOT, "config", "options.yaml"))
OPTS["vol_window_days"] = 20          # the synthetic history is 26 sessions; the repo's premium is kept
W, PREM, KIND = OPTS["vol_window_days"], OPTS["vol_premium"], OPTS["vol_premium_kind"]
DAYS = weekdays(date(2024, 1, 2), 26)
CLOSES = [470 + 4 * math.sin(i * 1.3) + 0.3 * i for i in range(26)]
OPENS = [c - 0.5 for c in CLOSES]
BARS = make_bars(DAYS, CLOSES, OPENS)
CALL = "SPY240315C00475000"
PUT = "SPY   240315P00475000"


def opts(**kw):
    d = copy.deepcopy(OPTS)
    d.update(kw)
    return d


def mk(tmp_path, options=OPTS, limits=None, cash=100_000):
    led = Ledger(tmp_path / "l.jsonl")
    return SimBroker(cash, limits or relaxed_limits(), costs(), led, options=options), led


def run_to(b, n):
    """Sessions 0..n-1 opened and closed, then session n begun (its open is the fill price base)."""
    for bar in BARS[:n]:
        b.begin_session(bar)
        b.mark_close(bar)
    b.begin_session(BARS[n])


def expected_mid(sym, n):
    return model_price(parse_occ(sym), BARS[n].open, DAYS[n], CLOSES[:n], 0.0, W, PREM, KIND)


def buy(sym, qty, n):
    return Order(sym, "buy", qty, asset_class="us_option", signal_date=DAYS[n - 1])


def sell(sym, qty, n):
    return Order(sym, "sell", qty, asset_class="us_option", signal_date=DAYS[n - 1])


@pytest.mark.parametrize("sym", [CALL, PUT])
def test_round_trip_at_the_far_side_with_fees_in_the_ledger(tmp_path, sym):
    b, led = mk(tmp_path)
    run_to(b, 22)
    mid = expected_mid(sym, 22)
    f = b.submit(buy(sym, 2, 22))
    assert isinstance(f, Fill)
    assert f.price == pytest.approx(mid * (1 + 0.063))
    assert f.fee == pytest.approx(2 * (0.015 + 0.025 + 0.0003))
    cost = 2 * 100 * f.price + f.fee
    assert b.cash() == pytest.approx(100_000 - cost)
    assert b.positions() == {"".join(sym.split()): 2}      # the compact form is the key (D108)
    b.mark_close(BARS[22])
    b.begin_session(BARS[23])
    mid2 = expected_mid(sym, 23)
    s = b.submit(sell(sym, 2, 23))
    assert isinstance(s, Fill)
    assert s.price == pytest.approx(mid2 * (1 - 0.063))
    assert s.fee == pytest.approx(2 * (0.015 + 0.025 + 0.0003) + 0.0000206 * 2 * 100 * s.price)
    proceeds = 2 * 100 * s.price - s.fee
    assert b.realised_pnl == pytest.approx(proceeds - cost)
    assert b.cash() == pytest.approx(100_000 - cost + proceeds)
    assert b.positions() == {}
    fills = [r["payload"] for r in led if r["kind"] == "fill"]
    assert [p["side"] for p in fills] == ["buy", "sell"]
    assert all(p["asset_class"] == "us_option" and p["multiplier"] == 100 for p in fills)
    assert fills[0]["model_price"] == pytest.approx(mid) and fills[0]["fill_point"] == "far"
    assert "order" in [r["kind"] for r in led]
    assert reconcile_broker(led, b, tolerance=1e-6).ok        # reconcile counts the x100


@pytest.mark.parametrize("fp,move", [("far", 0.063), ("half", 0.0315), ("mid", 0.0)])
def test_each_fill_point(tmp_path, fp, move):
    b, _ = mk(tmp_path, options=opts(fill_point=fp))
    run_to(b, 22)
    mid = expected_mid(CALL, 22)
    f = b.submit(buy(CALL, 1, 22))
    assert f.price == pytest.approx(mid * (1 + move))
    b.mark_close(BARS[22]); b.begin_session(BARS[23])
    mid2 = expected_mid(CALL, 23)
    s = b.submit(sell(CALL, 1, 23))
    assert s.price == pytest.approx(mid2 * (1 - move))
    assert fill_price(10.0, "buy", fp, 0.063) == pytest.approx(10 * (1 + move))


def test_an_option_on_a_blocked_symbol_is_refused_by_the_governor(tmp_path):
    # ADR-0061: nothing real is blocked; the test blocks the made-up ZZZT through the limits dict
    b, led = mk(tmp_path, limits=relaxed_limits(blocked_symbols=["ZZZT"]))
    run_to(b, 22)
    for sym in ("ZZZT240315C00100000", "ZZZT  240315P00100000"):
        r = b.submit(Order(sym, "buy", 1, est_price=1.0, asset_class="us_option", signal_date=DAYS[21]))
        assert isinstance(r, Rejection) and r.source == "governor"
        assert any("blocked" in x for x in r.reasons)
    assert b.positions() == {} and b.cash() == 100_000


def test_a_fraction_of_a_contract_is_refused(tmp_path):
    b, led = mk(tmp_path)
    run_to(b, 22)
    r = b.submit(buy(CALL, 1.5, 22))
    assert isinstance(r, Rejection) and r.source == "broker" and "whole" in r.reasons[0]
    assert b.positions() == {}
    assert [x["kind"] for x in led][-1] == "refusal"


def test_selling_more_contracts_than_held_is_refused(tmp_path):
    b, _ = mk(tmp_path)
    run_to(b, 22)
    b.submit(buy(CALL, 1, 22))
    b.mark_close(BARS[22]); b.begin_session(BARS[23])
    r = b.submit(sell(CALL, 2, 23))
    assert isinstance(r, Rejection)
    assert b.positions() == {CALL: 1}
    r2 = b.submit(sell(PUT, 1, 23))                           # never held
    assert isinstance(r2, Rejection)


def test_no_options_config_refuses_option_orders(tmp_path):
    b, _ = mk(tmp_path, options=None)
    run_to(b, 22)
    r = b.submit(buy(CALL, 1, 22))
    assert isinstance(r, Rejection) and r.reasons == ("no options config",)
    with pytest.raises(BrokerError):
        mk(tmp_path, options=opts(fill_point="bid"))


def test_not_enough_underlying_history_is_refused(tmp_path):
    b, _ = mk(tmp_path)
    run_to(b, 10)                                             # 10 closes, a 20-day volatility needs 21
    r = b.submit(buy(CALL, 1, 10))
    assert isinstance(r, Rejection)
    assert b.positions() == {}


def test_the_governor_prices_a_contract_at_100_times_the_premium(tmp_path):
    mid = expected_mid(CALL, 22)
    cap = 100 * mid * 1.5                                     # one contract fits, two do not
    b, _ = mk(tmp_path, limits=relaxed_limits(max_order_usd=cap))
    run_to(b, 22)
    r = b.submit(buy(CALL, 2, 22))
    assert isinstance(r, Rejection) and r.source == "governor"
    assert isinstance(b.submit(buy(CALL, 1, 22)), Fill)


def test_equity_marks_the_option_at_the_model_price(tmp_path):
    b, _ = mk(tmp_path)
    run_to(b, 22)
    f = b.submit(buy(CALL, 3, 22))
    mid_open = expected_mid(CALL, 22)
    assert b.equity() == pytest.approx(b.cash() + 3 * 100 * mid_open)
    b.mark_close(BARS[22])
    mid_close = model_price(parse_occ(CALL), BARS[22].close, DAYS[22], CLOSES[:22], 0.0, W, PREM, KIND)
    assert b.equity() == pytest.approx(b.cash() + 3 * 100 * mid_close)
    assert b.equity() < 100_000                               # the far side and fees cost something at once
    assert f.price > mid_open


def test_rate_comes_from_the_cash_rate_when_the_run_has_one(tmp_path):
    led = Ledger(tmp_path / "l.jsonl")
    rate = {d: 0.0002 for d in DAYS}
    b = SimBroker(100_000, relaxed_limits(), costs(), led, cash_rate=rate, options=opts(fill_point="mid"))
    run_to(b, 22)
    f = b.submit(buy(CALL, 1, 22))
    want = model_price(parse_occ(CALL), BARS[22].open, DAYS[22], CLOSES[:22], 252 * math.log1p(0.0002), W, PREM,
                       KIND)
    assert f.price == pytest.approx(want)
    assert f.price > expected_mid(CALL, 22)                   # a call is worth more with a positive rate


@pytest.mark.parametrize("kind,premium", [("mult", 0.2), ("add", 0.03)])
def test_the_volatility_premium_raises_the_fill(tmp_path, kind, premium):
    """Plan 05.6: the broker prices at the config's volatility premium; 0 is realised volatility itself."""
    got = {}
    for p in (0.0, premium):
        (tmp_path / str(p)).mkdir()
        b, _ = mk(tmp_path / str(p), options=opts(fill_point="mid", vol_premium=p, vol_premium_kind=kind))
        run_to(b, 22)
        got[p] = b.submit(buy(CALL, 1, 22)).price
    assert got[0.0] == pytest.approx(model_price(parse_occ(CALL), BARS[22].open, DAYS[22], CLOSES[:22], 0.0, 20))
    assert got[premium] > got[0.0]


def test_an_expired_contract_cannot_be_bought(tmp_path):
    b, _ = mk(tmp_path)
    run_to(b, 22)
    r = b.submit(buy("SPY240105C00475000", 1, 22))
    assert isinstance(r, Rejection)


def test_option_model_version_and_fee_helper():
    assert OPTION_MODEL == 2          # plan 05.6 added the volatility premium
    cfg = OPTS["fees"]
    assert fees("buy", 3, 5.0, cfg) == pytest.approx(3 * 0.0403)
    assert fees("sell", 3, 5.0, cfg) == pytest.approx(3 * 0.0403 + 0.0000206 * 3 * 100 * 5.0)


# -- 27.11 (A20): three spellings of one contract are one position -------------------------------
PADDED = "SPY   240315C00475000"
SPELLINGS = ("SPY240315C00475000", "SPY 240315C00475000", PADDED, "spy240315c00475000")


def test_padded_buy_can_be_sold_in_the_compact_form(tmp_path):
    b, led = mk(tmp_path)
    run_to(b, 22)
    assert isinstance(b.submit(buy(PADDED, 2, 22)), Fill)
    assert b.positions() == {"SPY240315C00475000": 2}
    b.mark_close(BARS[22])
    b.begin_session(BARS[23])
    r = b.submit(sell(CALL, 2, 23))
    assert isinstance(r, Fill), r
    assert b.positions() == {}
    assert {r["payload"]["symbol"] for r in led if r["kind"] == "fill"} == {"SPY240315C00475000"}


def test_spellings_are_one_position_and_one_cap(tmp_path):
    b, _ = mk(tmp_path)
    run_to(b, 22)
    for s in SPELLINGS:
        assert isinstance(b.submit(buy(s, 1, 22)), Fill)
    assert b.positions() == {"SPY240315C00475000": 4}


def test_position_cap_sees_the_contract_across_spellings(tmp_path):
    lim = relaxed_limits(allowed_asset_classes=["us_equity", "us_option"], max_position_pct=1)
    b, _ = mk(tmp_path, limits=lim)
    run_to(b, 22)
    eq = b.equity()
    mid = expected_mid(CALL, 22)
    fit = int(eq * 0.01 / (mid * 100))
    assert fit >= 1
    assert isinstance(b.submit(buy(PADDED, fit, 22)), Fill)
    r = b.submit(buy(CALL, fit, 22))
    assert isinstance(r, Rejection) and "resulting position exceeds max_position_pct of equity" in r.reasons


def test_padded_position_settles_at_expiry_once(tmp_path):
    b, led = mk(tmp_path)
    exp = DAYS[23].strftime("%y%m%d")
    padded, compact = f"SPY   {exp}C00475000", f"SPY{exp}C00475000"
    run_to(b, 22)
    assert isinstance(b.submit(buy(padded, 1, 22)), Fill)
    for i in range(22, 24):
        b.mark_close(BARS[i])
        b.begin_session(BARS[i + 1])
    assert b.positions() == {}
    sett = [r["payload"] for r in led if r["kind"] == "fill" and r["payload"].get("settlement")]
    assert [p["symbol"] for p in sett] == [compact]


# -- 32.7 (A8): the severity 3 survivors of 32.6's run in engine/options.py ---------------------------------------
def test_mu3_options_106_160_the_sell_regulatory_fee_is_added_per_contract():
    # The repo's taf_per_contract_sell is 0.0, so no test saw the line. With 0.01 a contract, a sell of 3
    # contracts costs 3 * 0.01 = 0.03 more than the same sell with the fee at 0 (a buy never pays it).
    # #106 (-=) gives -0.03; #160 (/ contracts) gives 0.01 / 3 = 0.00333.
    cfg = dict(OPTS["fees"], taf_per_contract_sell=0.0)
    with_taf = dict(cfg, taf_per_contract_sell=0.01)
    assert fees("sell", 3, 5.0, with_taf) - fees("sell", 3, 5.0, cfg) == pytest.approx(0.03, abs=1e-12)
    assert fees("buy", 3, 5.0, with_taf) == fees("buy", 3, 5.0, cfg)

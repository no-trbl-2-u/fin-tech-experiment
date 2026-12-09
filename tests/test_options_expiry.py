"""An option held to expiry settles in cash (plan 05.4, acceptance A4)."""
import math
import os
from datetime import date, timedelta

import pytest

from engine.broker import Fill, Order, Rejection, SimBroker
from engine.ledger import Ledger
from engine.options import OptionsError, load_options_config, require_unadjusted, underlying_is_unadjusted
from engine.reconcile import reconcile_broker
from helpers import ROOT, costs, relaxed_limits
from synth import make_bars, weekdays

OPTS = load_options_config(os.path.join(ROOT, "config", "options.yaml"))
OPTS["vol_window_days"] = 20          # the synthetic history is 30 sessions
DAYS = weekdays(date(2024, 1, 2), 30)
EXP_I = 25                                            # the contracts expire on DAYS[25]
CLOSES = [470 + 4 * math.sin(i * 1.3) + 0.3 * i for i in range(30)]
CLOSES[EXP_I] = 480.0                                 # the underlying's close on the expiry date
BARS = make_bars(DAYS, CLOSES, [c - 0.5 for c in CLOSES])


def sym(right, strike, expiry=DAYS[EXP_I]):
    return f"SPY{expiry:%y%m%d}{right}{round(strike * 1000):08d}"


def held_to_expiry(tmp_path, symbol, qty=2, last=EXP_I + 1):
    led = Ledger(tmp_path / "l.jsonl")
    b = SimBroker(100_000, relaxed_limits(), costs(), led, options=OPTS)
    for bar in BARS[:22]:
        b.begin_session(bar); b.mark_close(bar)
    b.begin_session(BARS[22])
    f = b.submit(Order(symbol, "buy", qty, asset_class="us_option", signal_date=DAYS[21]))
    assert isinstance(f, Fill)
    b.mark_close(BARS[22])
    for bar in BARS[23:last]:
        b.begin_session(bar); b.mark_close(bar)
    return b, led, f


def settlements(led):
    return [r["payload"] for r in led if r["kind"] == "fill" and r["payload"].get("settlement")]


@pytest.mark.parametrize("right,strike,pays", [
    ("C", 470.0, 10.0),     # call in the money: 480 - 470
    ("C", 480.0, 0.0),      # at the money
    ("C", 490.0, 0.0),      # out of the money
    ("P", 495.5, 15.5),     # put in the money: 495.5 - 480
    ("P", 480.0, 0.0),
    ("P", 470.0, 0.0),
])
def test_settles_at_the_difference_or_zero(tmp_path, right, strike, pays):
    s = sym(right, strike)
    b, led, f = held_to_expiry(tmp_path, s)
    assert b.positions() == {s: 2} and settlements(led) == []     # nothing settles on the expiry date itself
    cash = b.cash()
    b.begin_session(BARS[EXP_I + 1])                               # the first session after expiry
    assert b.positions() == {}
    assert b.cash() == pytest.approx(cash + pays * 100 * 2)
    cost = 2 * 100 * f.price + f.fee
    assert b.realised_pnl == pytest.approx(pays * 100 * 2 - cost)
    (p,) = settlements(led)
    assert p["symbol"] == s and p["side"] == "sell" and p["qty"] == 2 and p["fee"] == 0.0
    assert p["price"] == pytest.approx(pays) and p["multiplier"] == 100 and p["asset_class"] == "us_option"
    assert p["date"] == DAYS[EXP_I + 1].isoformat() and p["expiry"] == DAYS[EXP_I].isoformat()
    assert p["underlying_close"] == 480.0 and p["underlying_close_date"] == DAYS[EXP_I].isoformat()
    assert p["realised_pnl"] == pytest.approx(pays * 200 - cost)
    assert reconcile_broker(led, b, tolerance=1e-6).ok
    b.begin_session(BARS[EXP_I + 2])
    assert len(settlements(led)) == 1                              # settled once


def test_settlement_is_not_an_order_and_not_a_refusal(tmp_path):
    b, led, _ = held_to_expiry(tmp_path, sym("C", 470.0))
    kinds_before = [r["kind"] for r in led]
    b.begin_session(BARS[EXP_I + 1])
    new = [r["kind"] for r in led][len(kinds_before):]
    assert new == ["fill"]


def test_expiry_on_a_day_with_no_session_uses_the_last_close_before_it(tmp_path):
    sat = DAYS[EXP_I] + timedelta(days=(5 - DAYS[EXP_I].weekday()) % 7 or 7)    # the Saturday after DAYS[25]
    s = sym("C", 470.0, expiry=sat)
    nxt = next(i for i, d in enumerate(DAYS) if d > sat)
    b, led, _ = held_to_expiry(tmp_path, s, last=nxt)
    assert settlements(led) == []
    last_close_i = max(i for i, d in enumerate(DAYS) if d <= sat)
    b.begin_session(BARS[nxt])
    (p,) = settlements(led)
    assert p["underlying_close_date"] == DAYS[last_close_i].isoformat()
    assert p["price"] == pytest.approx(max(CLOSES[last_close_i] - 470.0, 0))


def test_a_settled_contract_can_no_longer_be_bought_or_marked(tmp_path):
    s = sym("C", 470.0)
    b, led, _ = held_to_expiry(tmp_path, s)
    b.begin_session(BARS[EXP_I + 1])
    assert b.equity() == pytest.approx(b.cash())                   # nothing left to mark
    r = b.submit(Order(s, "buy", 1, asset_class="us_option", signal_date=DAYS[EXP_I]))
    assert not isinstance(r, Fill)


# -- 24.26: no option is bought for nothing on its expiry day (A48, S6-G; proofs s6-opus/opt_check.py, s6-sonnet/opt_t.py) --

def warmed(tmp_path, upto):
    led = Ledger(tmp_path / "l.jsonl")
    b = SimBroker(100_000, relaxed_limits(), costs(), led, options=OPTS)
    for bar in BARS[:upto]:
        b.begin_session(bar); b.mark_close(bar)
    return b, led


def fills(led):
    return [r for r in led if r["kind"] == "fill"]


def test_a_buy_on_the_expiry_date_is_refused_and_leaves_no_fill(tmp_path):
    s = sym("C", 470.0)                                        # in the money: intrinsic value at the open is not 0
    b, led = warmed(tmp_path, EXP_I)
    b.begin_session(BARS[EXP_I])                               # the session dated the expiry date
    r = b.submit(Order(s, "buy", 1, asset_class="us_option", signal_date=DAYS[EXP_I - 1]))
    assert isinstance(r, Rejection) and any("expir" in x for x in r.reasons)
    assert fills(led) == [] and b.positions() == {}


def test_a_buy_the_day_before_expiry_still_fills(tmp_path):
    b, led = warmed(tmp_path, EXP_I - 1)
    b.begin_session(BARS[EXP_I - 1])
    r = b.submit(Order(sym("C", 470.0), "buy", 1, asset_class="us_option", signal_date=DAYS[EXP_I - 2]))
    assert isinstance(r, Fill)


def test_a_buy_after_the_expiry_date_is_still_refused(tmp_path):
    b, led = warmed(tmp_path, EXP_I + 1)
    b.begin_session(BARS[EXP_I + 1])
    r = b.submit(Order(sym("C", 470.0), "buy", 1, asset_class="us_option", signal_date=DAYS[EXP_I]))
    assert isinstance(r, Rejection) and fills(led) == []


def test_a_sell_on_the_expiry_date_is_unchanged(tmp_path):
    s = sym("C", 470.0)
    b, led, f = held_to_expiry(tmp_path, s, last=EXP_I)
    b.begin_session(BARS[EXP_I])
    r = b.submit(Order(s, "sell", 2, asset_class="us_option", signal_date=DAYS[EXP_I - 1]))
    assert isinstance(r, Fill) and r.side == "sell"
    assert b.positions() == {}


def test_a_far_out_of_the_money_buy_that_prices_at_zero_is_refused(tmp_path):
    s = sym("C", 20000.0, expiry=DAYS[EXP_I + 3])              # strike far above spot: the model price underflows to 0
    b, led = warmed(tmp_path, 22)
    b.begin_session(BARS[22])
    r = b.submit(Order(s, "buy", 1, asset_class="us_option", signal_date=DAYS[21], est_price=1.0))   # a valid est_price: the governor passes
    assert isinstance(r, Rejection) and fills(led) == []
    assert r.source == "broker" and any("price" in x for x in r.reasons)


def test_a_far_out_of_the_money_buy_the_day_before_expiry_is_refused_under_one_tick(tmp_path):
    s = sym("C", 560.0)                                        # far out of the money, one session before it expires
    b, led = warmed(tmp_path, EXP_I - 1)
    b.begin_session(BARS[EXP_I - 1])
    r = b.submit(Order(s, "buy", 10, asset_class="us_option", signal_date=DAYS[EXP_I - 2], est_price=1.0))
    assert isinstance(r, Rejection) and fills(led) == []
    assert r.source == "broker" and any("tick" in x for x in r.reasons)


@pytest.mark.parametrize("px", [0.0, -0.01, float("nan")])
def test_a_buy_filled_at_zero_or_less_is_refused_by_the_broker_itself(tmp_path, monkeypatch, px):
    import engine.options as o
    monkeypatch.setattr(o, "fill_price", lambda *a, **k: px)       # the governor priced it from the mid, so it passes
    b, led = warmed(tmp_path, 22)
    b.begin_session(BARS[22])
    r = b.submit(Order(sym("C", 470.0), "buy", 1, asset_class="us_option", signal_date=DAYS[21]))
    assert isinstance(r, Rejection) and fills(led) == []
    assert r.source == "broker" and any("price" in x for x in r.reasons)


# -- 24.26: option runs can refuse adjusted bars (A49, S6-H) ------------------------------------------

def test_only_a_raw_meta_is_unadjusted():
    assert underlying_is_unadjusted({"adjustment": "raw"}) is True
    for bad in ("all", "split", "dividend"):
        assert underlying_is_unadjusted({"adjustment": bad}) is False


@pytest.mark.parametrize("meta", [None, {}, [], "raw", {"adjustment": None}, {"adjustment": ""}, {"adjustment": "RAW"},
                                  {"adjustment": 0}, {"adjustment": ["raw"]}, {"Adjustment": "raw"}])
def test_an_unknown_or_malformed_meta_is_not_unadjusted(meta):
    assert underlying_is_unadjusted(meta) is False
    with pytest.raises(OptionsError):
        require_unadjusted(meta)


def test_require_unadjusted_refuses_adjusted_naming_it_and_passes_raw():
    require_unadjusted({"adjustment": "raw", "symbol": "SPY"})
    with pytest.raises(OptionsError, match="all"):
        require_unadjusted({"adjustment": "all"})

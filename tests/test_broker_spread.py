"""SimBroker fills a two-leg spread as one order (plan 44, chunk 44.4, acceptance A4). Setup and the numbers: tests/spread_helpers.py."""
import pytest

from engine.broker import Fill, Order, Rejection, SimBroker, SpreadFill
from engine.governor import spread_key
from engine.ledger import Ledger
from helpers import costs, relaxed_limits
from spread_helpers import (CENT, CREDIT_KEY, DAYS, DEBIT_KEY, EXPIRY, SETTLE, LC, LP, OPTS, SC, SP, SPREAD_LIMITS, books,
                            credit, debit, mid, mk, next_day, refusals, run_to)
from synth import make_bars


def assert_nothing_filled(b, led, cash=10_000):
    assert b.cash() == cash and b.positions() == {} and b.spreads() == {} and b.n_fills == 0
    assert not [r for r in led if r["kind"] in ("fill", "order")]


# ---------------------------------------------------------------- a debit call spread
# ---------------------------------------------------------------- a debit call spread
def test_debit_open_fills_one_order_two_legs_and_the_books_balance(tmp_path):
    b, led, bs = mk(tmp_path)
    run_to(b, bs, 62)
    f = b.submit_spread(debit("open", 62))
    assert isinstance(f, SpreadFill) and f.unit == DEBIT_KEY and f.intent == "open" and f.net_side == "debit"
    long_leg, short_leg = f.legs
    assert (long_leg.symbol, long_leg.side, long_leg.qty) == (LC, "buy", 2)
    assert (short_leg.symbol, short_leg.side, short_leg.qty) == (SC, "sell", 2)
    assert long_leg.price == pytest.approx(2.0490 * 1.063, abs=1e-3) and long_leg.price == pytest.approx(2.1781, abs=1e-4)
    assert short_leg.price == pytest.approx(0.0719, abs=1e-4)
    assert f.net_price == pytest.approx(long_leg.price - short_leg.price) and f.net_price == pytest.approx(2.1062, abs=1e-4)
    assert long_leg.fee == pytest.approx(0.0806, abs=1e-6)
    assert short_leg.fee == pytest.approx(0.0806 + 0.0000206 * 2 * 100 * short_leg.price, abs=1e-6)
    assert f.fee == pytest.approx(0.1615, abs=1e-4)
    # 10000 - (2 x 100 x 2.1781 + 0.0806) + (2 x 100 x 0.0719 - 0.0809) = 9578.60
    assert b.cash() == pytest.approx(9578.60, abs=CENT)
    assert b.positions() == {LC: 2, SC: -2}
    assert b.spreads() == {DEBIT_KEY: 2}
    assert b.held_back_cash() == 0 and b.free_cash() == pytest.approx(b.cash())
    assert b.open_spread_risk_usd() == pytest.approx(2 * 100 * f.net_price)       # 421.24: a debit risks what it paid
    assert b.open_spread_risk_usd() == pytest.approx(421.24, abs=CENT)
    assert b.equity() == pytest.approx(9973.05, abs=CENT)
    assert b.n_fills == 2 and b.n_refusals == 0
    books(b, led, bs, 62)


def test_debit_ledger_records_carry_the_unit_the_intent_and_both_legs(tmp_path):
    b, led, bs = mk(tmp_path)
    run_to(b, bs, 62)
    b.submit_spread(debit("open", 62))
    fills = [r["payload"] for r in led if r["kind"] == "fill"]
    assert [(p["symbol"], p["side"], p["qty"]) for p in fills] == [(LC, "buy", 2), (SC, "sell", 2)]
    for p in fills:
        assert p["unit"] == DEBIT_KEY and p["intent"] == "open" and p["spread"] is True
        assert p["asset_class"] == "us_option" and p["multiplier"] == 100 and p["net_side"] == "debit"
        assert p["date"] == "2024-04-02" and p["signal_date"] == "2024-04-01"
    orders = [r["payload"] for r in led if r["kind"] == "order"]
    assert len(orders) == 1
    o = orders[0]["order"]
    assert o["kind"] == "spread" and o["unit"] == DEBIT_KEY and o["net_side"] == "debit" and o["qty"] == 2
    assert o["net_price"] == pytest.approx(2.1062, abs=1e-4)
    assert [(g["symbol"], g["side"]) for g in o["legs"]] == [(LC, "buy"), (SC, "sell")]


def test_debit_marked_for_days_equity_is_cash_plus_marked_legs(tmp_path):
    b, led, bs = mk(tmp_path)
    run_to(b, bs, 62)
    b.submit_spread(debit("open", 62))
    for n, eq in ((62, 9973.05), (63, 10471.74), (64, 11024.29)):
        if n > 62:
            next_day(b, bs, n - 1)
        assert b.equity() == pytest.approx(eq, abs=CENT)
        assert b.free_cash() == pytest.approx(9578.60, abs=CENT)
        books(b, led, bs, n)
    # the sold leg is a liability: equity = cash + 2 x 100 x (mid long - mid short), the short at minus its mid
    assert b.equity() == pytest.approx(b.cash() + 200 * mid(LC, 64, bs) - 200 * mid(SC, 64, bs), abs=1e-6)


def test_debit_closed_early_reverses_both_legs_at_once(tmp_path):
    b, led, bs = mk(tmp_path)
    run_to(b, bs, 62)
    b.submit_spread(debit("open", 62))
    next_day(b, bs, 62)
    next_day(b, bs, 63)
    f = b.submit_spread(debit("close", 64))
    long_leg, short_leg = f.legs
    assert (long_leg.symbol, long_leg.side) == (LC, "sell") and (short_leg.symbol, short_leg.side) == (SC, "buy")
    assert long_leg.price == pytest.approx(7.2196, abs=1e-4) and short_leg.price == pytest.approx(0.5066, abs=1e-4)
    assert f.net_price == pytest.approx(6.7130, abs=1e-4)       # received on a debit close
    # 9578.60 + (2 x 100 x 7.2196 - 0.1103) - (2 x 100 x 0.5066 + 0.0806) = 10921.02
    assert b.cash() == pytest.approx(10921.02, abs=CENT)
    assert f.realised_pnl == pytest.approx(921.02, abs=CENT) and b.realised_pnl == pytest.approx(921.02, abs=CENT)
    assert long_leg.realised_pnl == pytest.approx(1008.11, abs=CENT) and short_leg.realised_pnl == pytest.approx(-87.10, abs=CENT)
    assert b.positions() == {} and b.spreads() == {} and b.open_spread_risk_usd() == 0
    assert b.equity() == pytest.approx(b.cash())
    fills = [r["payload"] for r in led if r["kind"] == "fill"][2:]
    assert all(p["intent"] == "close" and p["unit"] == DEBIT_KEY and p["spread"] is True for p in fills)
    books(b, led, bs, 64)


def test_credit_open_holds_back_cash_and_marks_the_sold_leg(tmp_path):
    b, led, bs = mk(tmp_path)
    run_to(b, bs, 62)
    f = b.submit_spread(credit("open", 62))
    long_leg, short_leg = f.legs
    assert (long_leg.symbol, long_leg.side) == (LP, "buy") and (short_leg.symbol, short_leg.side) == (SP, "sell")
    assert long_leg.price == pytest.approx(0.1066, abs=1e-4) and short_leg.price == pytest.approx(2.3233, abs=1e-4)
    assert f.net_price == pytest.approx(short_leg.price - long_leg.price) and f.net_price == pytest.approx(2.2167, abs=1e-4)
    # 10000 + (2 x 100 x 2.3233 - 0.0902) - (2 x 100 x 0.1066 + 0.0806) = 10443.16
    assert b.cash() == pytest.approx(10443.16, abs=CENT)
    assert b.positions() == {LP: 2, SP: -2} and b.spreads() == {CREDIT_KEY: 2}
    assert b.held_back_cash() == 2 * 10 * 100            # width 10 x 100 x 2 contracts
    assert b.free_cash() == pytest.approx(8443.16, abs=CENT)
    assert b.open_spread_risk_usd() == pytest.approx(2 * 100 * (10 - f.net_price)) and \
        b.open_spread_risk_usd() == pytest.approx(1556.67, abs=CENT)
    assert b.equity() == pytest.approx(9967.32, abs=CENT)
    books(b, led, bs, 62)


def test_credit_closed_early_releases_the_held_back_cash(tmp_path):
    b, led, bs = mk(tmp_path)
    run_to(b, bs, 62)
    b.submit_spread(credit("open", 62))
    next_day(b, bs, 62)
    assert b.equity() == pytest.approx(10353.73, abs=CENT)
    assert b.free_cash() == pytest.approx(8443.16, abs=CENT)
    books(b, led, bs, 63)
    f = b.submit_spread(credit("close", 63))
    long_leg, short_leg = f.legs
    assert (long_leg.symbol, long_leg.side) == (LP, "sell") and (short_leg.symbol, short_leg.side) == (SP, "buy")
    assert long_leg.price == pytest.approx(0.0011, abs=1e-4) and short_leg.price == pytest.approx(0.4766, abs=1e-4)
    assert f.net_price == pytest.approx(0.4755, abs=1e-4)       # paid on a credit close
    # 10443.16 + (2 x 100 x 0.0011 - 0.0806) - (2 x 100 x 0.4766 + 0.0806) = 10347.91
    assert b.cash() == pytest.approx(10347.91, abs=CENT)
    assert f.realised_pnl == pytest.approx(347.91, abs=CENT) and b.realised_pnl == pytest.approx(347.91, abs=CENT)
    assert short_leg.realised_pnl == pytest.approx(369.17, abs=CENT) and long_leg.realised_pnl == pytest.approx(-21.26, abs=CENT)
    assert b.positions() == {} and b.spreads() == {} and b.held_back_cash() == 0
    assert b.free_cash() == pytest.approx(10347.91, abs=CENT)
    books(b, led, bs, 63)


def test_two_opens_and_a_partial_close_keep_the_unit_counts_and_risk(tmp_path):
    b, led, bs = mk(tmp_path)
    run_to(b, bs, 62)
    f1 = b.submit_spread(debit("open", 62, q=1))
    next_day(b, bs, 62)
    f2 = b.submit_spread(debit("open", 63, q=2))
    assert b.spreads() == {DEBIT_KEY: 3} and b.positions() == {LC: 3, SC: -3}
    assert b.open_spread_risk_usd() == pytest.approx(100 * (f1.net_price + 2 * f2.net_price))
    u = b.spread_units()[DEBIT_KEY]
    assert u["entry_net"] == pytest.approx((f1.net_price + 2 * f2.net_price) / 3)
    assert (u["contracts"], u["width"], u["net_side"], u["right"], u["expiry"]) == (3, 10, "debit", "call", "2024-04-05")
    assert (u["long_symbol"], u["short_symbol"], u["long_strike"], u["short_strike"]) == (LC, SC, 485, 495)
    books(b, led, bs, 63)
    next_day(b, bs, 63)
    f3 = b.submit_spread(debit("close", 64, q=1))
    assert b.spreads() == {DEBIT_KEY: 2} and b.positions() == {LC: 2, SC: -2}
    assert b.open_spread_risk_usd() == pytest.approx(2 * 100 * (f1.net_price + 2 * f2.net_price) / 3)
    # the unit's realised P&L is the sum of its legs, each against the average cost of the three contracts
    avg_long = (f1.legs[0].price * 100 + f1.legs[0].fee + 2 * f2.legs[0].price * 100 + f2.legs[0].fee) / 3
    avg_short = (f1.legs[1].price * 100 - f1.legs[1].fee + 2 * f2.legs[1].price * 100 - f2.legs[1].fee) / 3
    want = (f3.legs[0].price * 100 - f3.legs[0].fee - avg_long) + (avg_short - f3.legs[1].price * 100 - f3.legs[1].fee)
    assert f3.realised_pnl == pytest.approx(want)
    books(b, led, bs, 64)
    f4 = b.submit_spread(debit("close", 64, q=2))
    assert b.spreads() == {} and b.positions() == {} and b.realised_pnl == pytest.approx(b.cash() - 10_000)
    assert f4.qty == 2


def test_governor_room_refuses_the_open_and_nothing_fills(tmp_path):
    b, led, bs = mk(tmp_path, limits=relaxed_limits(spread_max_loss_pct=1, spread_open_risk_pct=100))
    run_to(b, bs, 62)
    r = b.submit_spread(debit("open", 62))
    assert isinstance(r, Rejection) and r.source == "governor"
    assert any("spread_max_loss_pct" in x for x in r.reasons)
    assert_nothing_filled(b, led)
    assert b.n_refusals == 1 and refusals(led)[0]["source"] == "governor"
    assert refusals(led)[0]["order"]["kind"] == "spread"


def test_governor_open_risk_room_counts_the_units_already_open(tmp_path):
    b, led, bs = mk(tmp_path, limits=relaxed_limits(spread_max_loss_pct=100, spread_open_risk_pct=5))
    run_to(b, bs, 62)
    assert isinstance(b.submit_spread(debit("open", 62, q=2)), SpreadFill)       # 421 of the 500 allowed
    r = b.submit_spread(credit("open", 62, q=1))
    assert isinstance(r, Rejection) and any("spread_open_risk_pct" in x for x in r.reasons)
    assert b.spreads() == {DEBIT_KEY: 2}


def test_governor_free_cash_refuses_the_open(tmp_path):
    b, led, bs = mk(tmp_path, cash=300)
    run_to(b, bs, 62)
    r = b.submit_spread(debit("open", 62))        # most possible loss about 394.4 against 300 free
    assert isinstance(r, Rejection) and r.source == "governor" and any("free cash" in x for x in r.reasons)
    assert_nothing_filled(b, led, 300)


def test_governor_day_stop_refuses_the_second_open_of_the_day(tmp_path):
    b, led, bs = mk(tmp_path, limits=relaxed_limits(daily_loss_stop_usd=1.0, **SPREAD_LIMITS))
    run_to(b, bs, 62)
    assert isinstance(b.submit_spread(debit("open", 62, q=1)), SpreadFill)
    r = b.submit_spread(credit("open", 62, q=1))      # the first fill's far-side cost is already over the 1 dollar stop
    assert isinstance(r, Rejection) and any("daily loss stop" in x for x in r.reasons)
    assert b.spreads() == {DEBIT_KEY: 1}


def test_held_back_cash_counts_in_the_governors_free_cash(tmp_path):
    # 8500 cash: the first credit (1556.67 risk, 1000 held back) leaves 7943 free; two more would not fit the 5000 room
    b, led, bs = mk(tmp_path, cash=1100)
    run_to(b, bs, 62)
    assert isinstance(b.submit_spread(credit("open", 62, q=1)), SpreadFill)      # free cash 1100 + 221 - 1000 = 321
    assert b.free_cash() == pytest.approx(321.0, abs=1.0)
    r = b.submit_spread(credit("open", 62, q=1))
    assert isinstance(r, Rejection) and any("free cash" in x for x in r.reasons)


def test_broker_refuses_a_credit_whose_far_side_fill_needs_more_free_cash_than_the_estimate(tmp_path):
    # estimate: 100 x (10 - 2.3792) = 762.08 passes the governor's 770; the fill (net 2.2167, fees) needs 778.4
    b, led, bs = mk(tmp_path, cash=770)
    run_to(b, bs, 62)
    r = b.submit_spread(credit("open", 62, q=1))
    assert isinstance(r, Rejection) and r.source == "broker" and r.reasons == ("insufficient free cash",)
    assert_nothing_filled(b, led, 770)


def test_broker_refuses_a_debit_the_cash_cannot_pay(tmp_path):
    b, led, bs = mk(tmp_path, cash=200)       # estimate 197.2 passes; the fill pays 210.6 + fees
    run_to(b, bs, 62)
    r = b.submit_spread(debit("open", 62, q=1))
    assert isinstance(r, Rejection) and r.source == "broker" and r.reasons == ("insufficient free cash",)
    assert_nothing_filled(b, led, 200)


def test_a_credit_that_fits_exactly_is_filled(tmp_path):
    b, led, bs = mk(tmp_path, cash=790)       # 790 + 221.67 - fees - 1000 = 11.6 free
    run_to(b, bs, 62)
    assert isinstance(b.submit_spread(credit("open", 62, q=1)), SpreadFill)
    assert b.free_cash() == pytest.approx(11.58, abs=CENT)


def test_net_fill_at_or_over_the_width_is_refused(tmp_path):
    b, led, bs = mk(tmp_path)
    run_to(b, bs, 62)
    big = dict(long_symbol="SPY240405C00470000", short_symbol="SPY240405C00480000", long_strike=470, short_strike=480)
    r = b.submit_spread(debit("open", 62, q=1, **big))     # in the money: mid net about 9.7, far-side net about 10.9 over the width of 10
    assert isinstance(r, Rejection) and r.source == "broker" and "outside 0 and the width" in r.reasons[0]
    assert_nothing_filled(b, led)


def test_net_fill_at_or_under_zero_is_refused(tmp_path):
    b, led, bs = mk(tmp_path)
    run_to(b, bs, 62)
    tight = dict(right="call", long_symbol="SPY240405C00476000", short_symbol="SPY240405C00475000",
                 long_strike=476, short_strike=475)
    r = b.submit_spread(credit("open", 62, q=1, **tight))   # mid credit about 0.98, far-side credit about -0.2
    assert isinstance(r, Rejection) and r.source == "broker" and "outside 0 and the width" in r.reasons[0]
    assert_nothing_filled(b, led)


def test_a_bought_leg_under_one_tick_is_refused(tmp_path):
    b, led, bs = mk(tmp_path, cash=100_000)
    run_to(b, bs, 62)
    far = dict(right="call", long_symbol="SPY240405C00700000", short_symbol=SC, long_strike=700, short_strike=495)
    r = b.submit_spread(credit("open", 62, q=1, **far))        # the long leg's buy price is nil
    assert isinstance(r, Rejection) and r.source == "broker" and "under one tick" in r.reasons[0]
    assert_nothing_filled(b, led, 100_000)


def test_closing_a_credit_whose_bought_back_leg_is_under_one_tick_is_refused(tmp_path):
    b, led, bs = mk(tmp_path)
    run_to(b, bs, 62)
    b.submit_spread(credit("open", 62, q=1))
    next_day(b, bs, 62)
    next_day(b, bs, 63)      # session 64: the sold 485 put is worth 0.0105, bought back at 0.0112 (fine)
    next_day(b, bs, 64)      # session 65, the expiry day: it is worth nothing
    r = b.submit_spread(credit("close", 65, q=1))
    assert isinstance(r, Rejection) and "under one tick" in r.reasons[0]
    assert b.spreads() == {CREDIT_KEY: 1}


def test_an_expired_leg_and_an_open_on_the_expiry_day_are_refused(tmp_path):
    b, led, bs = mk(tmp_path)
    run_to(b, bs, EXPIRY)
    r = b.submit_spread(debit("open", EXPIRY))
    assert isinstance(r, Rejection) and r.source == "broker" and "no spread opened on or after" in r.reasons[0]
    next_day(b, bs, EXPIRY)
    r = b.submit_spread(debit("open", SETTLE))
    assert isinstance(r, Rejection) and r.source == "broker" and "expired" in r.reasons[0]
    assert_nothing_filled(b, led)


def test_the_fill_bar_must_be_later_than_the_signal_bar_and_a_signal_is_needed(tmp_path):
    b, led, bs = mk(tmp_path)
    run_to(b, bs, 62)
    for sig in (DAYS[62], None):
        r = b.submit_spread(debit("open", 62, signal_date=sig))
        assert isinstance(r, Rejection) and r.reasons == ("fill bar must be later than the signal bar",)
    assert_nothing_filled(b, led)


def test_no_options_config_and_no_session_refuse_every_spread(tmp_path):
    b, led, bs = mk(tmp_path, options=None)
    run_to(b, bs, 62)
    r = b.submit_spread(debit("open", 62))
    assert isinstance(r, Rejection) and r.reasons == ("no options config",)
    b2 = SimBroker(10_000, relaxed_limits(**SPREAD_LIMITS), costs(), Ledger(tmp_path / "m.jsonl"), options=OPTS)
    r = b2.submit_spread(debit("open", 62))
    assert isinstance(r, Rejection) and r.reasons == ("no session in progress for this symbol",)


def test_no_mark_for_the_underlying_is_a_refusal_not_a_crash(tmp_path):
    b, led, bs = mk(tmp_path)
    b.begin_session(make_bars(DAYS[:1], [100.0], [100.0], symbol="QQQ")[0])
    r = b.submit_spread(debit("open", 62))
    assert isinstance(r, Rejection) and r.source == "governor"


def test_a_net_side_that_does_not_match_the_model_net_mid_is_refused(tmp_path):
    b, led, bs = mk(tmp_path)
    run_to(b, bs, 62)
    wrong = dict(long_symbol=SC, short_symbol=LC, long_strike=495, short_strike=485)    # a debit with the cheaper leg bought
    r = b.submit_spread(debit("open", 62, **wrong))
    assert isinstance(r, Rejection) and r.source == "broker" and "does not match a debit spread" in r.reasons[0]
    assert_nothing_filled(b, led)


def test_a_close_needs_a_held_unit_and_no_more_than_held(tmp_path):
    b, led, bs = mk(tmp_path)
    run_to(b, bs, 62)
    r = b.submit_spread(debit("close", 62, q=1))
    assert isinstance(r, Rejection) and r.source == "governor" and any("no held unit" in x for x in r.reasons)
    b.submit_spread(debit("open", 62, q=1))
    r = b.submit_spread(debit("close", 62, q=2))
    assert isinstance(r, Rejection) and any("exceeds the contracts held" in x for x in r.reasons)
    assert b.spreads() == {DEBIT_KEY: 1}


def test_a_credit_closes_on_the_cash_it_released(tmp_path):
    # 790 start: after the open cash is 1011.58 with 1000 held back; the close pays about 95 and releases the 1000
    b, led, bs = mk(tmp_path, cash=790)
    run_to(b, bs, 62)
    b.submit_spread(credit("open", 62, q=1))
    next_day(b, bs, 62)
    f = b.submit_spread(credit("close", 63, q=1))
    assert isinstance(f, SpreadFill) and b.held_back_cash() == 0 and b.free_cash() == b.cash()
    books(b, led, bs, 63)


def test_a_leg_held_the_other_way_blocks_the_open(tmp_path):
    b, led, bs = mk(tmp_path)
    run_to(b, bs, 62)
    assert isinstance(b.submit(Order(SC, "buy", 1, asset_class="us_option", signal_date=DAYS[61])), Fill)
    r = b.submit_spread(debit("open", 62, q=1))      # the sold leg's symbol is held long: they would net away
    assert isinstance(r, Rejection) and r.reasons == ("a leg of this spread is already held the other way",)
    assert b.positions() == {SC: 1}


def test_the_bought_leg_held_short_blocks_the_open(tmp_path):
    b, led, bs = mk(tmp_path)
    run_to(b, bs, 62)
    b.submit_spread(debit("open", 62, q=1))            # SC is now sold
    other = dict(long_symbol=SC, short_symbol="SPY240405C00500000", long_strike=495, short_strike=500)
    r = b.submit_spread(debit("open", 62, q=1, **other))
    assert isinstance(r, Rejection) and r.reasons == ("a leg of this spread is already held the other way",)


# ---------------------------------------------------------------- a sold option with no covering leg
def test_an_uncovered_sold_option_is_still_refused(tmp_path):
    b, led, bs = mk(tmp_path)
    run_to(b, bs, 62)
    r = b.submit(Order(SC, "sell", 1, asset_class="us_option", signal_date=DAYS[61]))
    assert isinstance(r, Rejection) and r.source == "governor" and "shorting not allowed" in r.reasons[0]
    assert b.positions() == {} and b.n_fills == 0 and b.n_refusals == 1


def test_a_single_sell_of_the_sold_leg_is_refused_exactly_as_before(tmp_path):
    b, led, bs = mk(tmp_path)
    run_to(b, bs, 62)
    b.submit_spread(debit("open", 62, q=1))
    r = b.submit(Order(SC, "sell", 1, asset_class="us_option", signal_date=DAYS[61]))
    assert isinstance(r, Rejection) and r.source == "governor" and "shorting not allowed" in r.reasons[0]
    assert b.positions() == {LC: 1, SC: -1}


def test_a_single_buy_of_a_sold_leg_is_refused_while_the_unit_is_open(tmp_path):
    b, led, bs = mk(tmp_path)
    run_to(b, bs, 62)
    b.submit_spread(debit("open", 62, q=1))
    cash = b.cash()
    r = b.submit(Order(SC, "buy", 1, asset_class="us_option", signal_date=DAYS[61]))
    assert isinstance(r, Rejection) and r.source == "broker" and "no buy of a sold leg" in r.reasons[0]
    assert b.positions() == {LC: 1, SC: -1} and b.cash() == cash


def test_a_single_sell_of_the_bought_leg_of_an_open_unit_is_refused_but_the_excess_may_go(tmp_path):
    b, led, bs = mk(tmp_path)
    run_to(b, bs, 62)
    b.submit_spread(debit("open", 62, q=2))
    r = b.submit(Order(LC, "sell", 1, asset_class="us_option", signal_date=DAYS[61]))
    assert isinstance(r, Rejection) and r.source == "broker" and "covers its sold leg" in r.reasons[0]
    assert b.positions() == {LC: 2, SC: -2}
    assert isinstance(b.submit(Order(LC, "buy", 3, asset_class="us_option", signal_date=DAYS[61])), Fill)    # 5 held, 2 covered
    r = b.submit(Order(LC, "sell", 4, asset_class="us_option", signal_date=DAYS[61]))
    assert isinstance(r, Rejection) and r.source == "broker"
    assert isinstance(b.submit(Order(LC, "sell", 3, asset_class="us_option", signal_date=DAYS[61])), Fill)
    assert b.positions() == {LC: 2, SC: -2}
    books(b, led, bs, 62)


def test_after_the_unit_closes_its_bought_leg_sells_as_any_option(tmp_path):
    b, led, bs = mk(tmp_path)
    run_to(b, bs, 62)
    b.submit_spread(debit("open", 62, q=1))
    b.submit_spread(debit("close", 62, q=1))
    assert b.positions() == {} and b.spreads() == {}
    r = b.submit(Order(LC, "sell", 1, asset_class="us_option", signal_date=DAYS[61]))
    assert isinstance(r, Rejection) and r.source == "governor"


def test_the_governor_state_of_an_account_with_no_spread_is_unchanged(tmp_path):
    b, led, bs = mk(tmp_path)
    run_to(b, bs, 62)
    st = b._gov_state()
    assert set(st) == {"equity", "cash", "positions", "cumulative_loss_usd", "today_loss_usd", "orders_today"}
    assert b.free_cash() == b.cash() and b.spreads() == {} and b.open_spread_risk_usd() == 0


def test_spread_order_payload_and_key(tmp_path):
    o = debit("open", 62)
    p = o.to_payload()
    assert p["kind"] == "spread" and p["signal_date"] == "2024-04-01" and p["qty"] == 2
    assert spread_key(o.to_governor(1.0)) == DEBIT_KEY
    assert debit("open", 62, signal_date=None).to_payload()["signal_date"] is None

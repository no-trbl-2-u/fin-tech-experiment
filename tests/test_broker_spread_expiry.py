"""Both legs of a spread settle at expiry; equity, positions and the reconcile count a sold leg (plan 44, chunk 44.5, acceptance A5). Setup and the numbers: tests/spread_helpers.py."""
import pytest

from engine.broker import Fill, Order
from engine.options import intrinsic
from spread_helpers import (CENT, CREDIT_KEY, DAYS, DEBIT_KEY, EXPIRY, LC, LP, SC, SETTLE, SP, books, credit, debit, mk,
                            next_day, run_to)


@pytest.mark.parametrize("x, cash, pnl", [(500, 11578.60, 1578.60),     # both strikes in the money: 2 x 100 x (15 - 5)
                                          (490, 10578.60, 578.60),      # between: 2 x 100 x 5 - 0
                                          (470, 9578.60, -421.40)])     # out of the money: both worthless
def test_debit_held_to_expiry_settles_both_legs(tmp_path, x, cash, pnl):
    b, led, bs = mk(tmp_path, expiry_close=x)
    run_to(b, bs, 62)
    b.submit_spread(debit("open", 62))
    for n in range(62, EXPIRY):
        next_day(b, bs, n)
    # on the expiry day the legs mark at intrinsic value
    marks = 200 * intrinsic("C", bs[EXPIRY].open, 485) - 200 * intrinsic("C", bs[EXPIRY].open, 495)
    assert b.equity() == pytest.approx(9578.60 + marks, abs=CENT)
    assert b.positions() == {LC: 2, SC: -2}
    books(b, led, bs, EXPIRY)
    b.mark_close(bs[EXPIRY])
    b.begin_session(bs[SETTLE])
    assert b.cash() == pytest.approx(cash, abs=CENT)
    assert b.realised_pnl == pytest.approx(pnl, abs=CENT)
    assert b.positions() == {} and b.spreads() == {} and b.open_spread_risk_usd() == 0
    assert b.equity() == pytest.approx(cash, abs=CENT)
    st = [r["payload"] for r in led if r["kind"] == "fill" and r["payload"].get("settlement")]
    assert [(p["symbol"], p["side"], p["qty"]) for p in st] == [(LC, "sell", 2), (SC, "buy", 2)]
    assert all(p["fee"] == 0.0 and p["units"] == [DEBIT_KEY] and p["spread"] is True and p["date"] == "2024-04-08"
               and p["underlying_close"] == x and p["underlying_close_date"] == "2024-04-05" for p in st)
    assert st[0]["price"] == intrinsic("C", x, 485) and st[1]["price"] == intrinsic("C", x, 495)
    books(b, led, bs, SETTLE)


# ---------------------------------------------------------------- a credit put spread
@pytest.mark.parametrize("x, cash, pnl", [(470, 8443.16, -1556.84),    # both in the money: -2 x 100 x 15 + 2 x 100 x 5
                                          (480, 9443.16, 443.16 - 1000),    # between: the sold leg pays 2 x 100 x 5
                                          (495, 10443.16, 443.16)])         # out of the money: the credit is kept
def test_credit_held_to_expiry_settles_both_legs_and_releases_the_cash(tmp_path, x, cash, pnl):
    b, led, bs = mk(tmp_path, expiry_close=x)
    run_to(b, bs, 62)
    b.submit_spread(credit("open", 62))
    for n in range(62, EXPIRY):
        next_day(b, bs, n)
        assert b.free_cash() == pytest.approx(8443.16, abs=CENT)      # held back until it settles
        books(b, led, bs, n + 1)
    b.mark_close(bs[EXPIRY])
    b.begin_session(bs[SETTLE])
    assert b.cash() == pytest.approx(cash, abs=CENT)
    assert b.realised_pnl == pytest.approx(pnl, abs=CENT)
    assert b.positions() == {} and b.spreads() == {} and b.held_back_cash() == 0
    assert b.free_cash() == pytest.approx(cash, abs=CENT) and b.equity() == pytest.approx(cash, abs=CENT)
    st = [r["payload"] for r in led if r["kind"] == "fill" and r["payload"].get("settlement")]
    assert len(st) == 2
    by = {p["symbol"]: p for p in st}
    assert by[LP]["side"] == "sell" and by[SP]["side"] == "buy" and by[SP]["qty"] == 2
    assert by[SP]["price"] == intrinsic("P", x, 485) and by[LP]["price"] == intrinsic("P", x, 475)
    books(b, led, bs, SETTLE)


# ---------------------------------------------------------------- the same unit more than once
def test_a_credit_and_a_debit_unit_together_settle_and_reconcile(tmp_path):
    b, led, bs = mk(tmp_path, expiry_close=480)
    run_to(b, bs, 62)
    b.submit_spread(debit("open", 62, q=1))
    b.submit_spread(credit("open", 62, q=1))
    assert b.spreads() == {DEBIT_KEY: 1, CREDIT_KEY: 1}
    assert b.held_back_cash() == 1000
    assert b.free_cash() == pytest.approx(b.cash() - 1000)
    books(b, led, bs, 62)
    for n in range(62, EXPIRY):
        next_day(b, bs, n)
    b.mark_close(bs[EXPIRY])
    b.begin_session(bs[SETTLE])
    assert b.positions() == {} and b.spreads() == {} and b.free_cash() == pytest.approx(b.cash())
    assert b.realised_pnl == pytest.approx(b.cash() - 10_000)
    books(b, led, bs, SETTLE)


# ---------------------------------------------------------------- refusals
def assert_nothing_filled(b, led, cash=10_000):
    assert b.cash() == cash and b.positions() == {} and b.spreads() == {} and b.n_fills == 0
    assert not [r for r in led if r["kind"] in ("fill", "order")]


def test_a_single_long_option_and_its_settlement_behave_as_before(tmp_path):
    b, led, bs = mk(tmp_path, expiry_close=500)
    run_to(b, bs, 62)
    f = b.submit(Order(LC, "buy", 1, asset_class="us_option", signal_date=DAYS[61]))
    assert isinstance(f, Fill) and b.positions() == {LC: 1} and b.spreads() == {} and b.free_cash() == b.cash()
    for n in range(62, EXPIRY):
        next_day(b, bs, n)
    b.mark_close(bs[EXPIRY])
    b.begin_session(bs[SETTLE])
    assert b.positions() == {}
    assert b.cash() == pytest.approx(10_000 - (100 * f.price + f.fee) + 1500, abs=1e-6)
    st = [r["payload"] for r in led if r["kind"] == "fill" and r["payload"].get("settlement")]
    assert len(st) == 1 and "spread" not in st[0] and "units" not in st[0]
    books(b, led, bs, SETTLE)



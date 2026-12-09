"""Chunk 24.6 (S5-A, measurement): the virtual $2,000 slice, from the ledger's own fills. Fakes only."""
from engine.slice import slice_state


def fill(side, qty, price, symbol="SPY", broker="alpaca_paper"):
    return {"kind": "fill", "payload": {"symbol": symbol, "side": side, "qty": qty, "price": price,
                                        "broker": broker}}


def test_empty_ledger_is_two_thousand_whatever_the_account_holds():
    s = slice_state([], {}, {"SPY": 500.0})
    assert (s["cash"], s["equity"], s["total_loss_usd"], s["ok"]) == (2000.0, 2000.0, 0.0, True)


def test_a_thousand_dollar_loss_reads_as_a_thousand_loss():
    # proof s5-sonnet/t1_scale.py: the account-based loss reads 0 on a $100,000 account; the slice's is 1,000
    s = slice_state([fill("buy", 4, 500.0)], {"SPY": 4.0}, {"SPY": 250.0}, symbols=("SPY",))
    assert s["cash"] == 0.0 and s["positions"] == {"SPY": 4.0}
    assert (s["equity"], s["pnl_usd"], s["total_loss_usd"]) == (1000.0, -1000.0, 1000.0)


def test_a_total_loss_is_two_thousand_and_a_gain_is_no_loss():
    assert slice_state([fill("buy", 4, 500.0)], {"SPY": 4.0}, {"SPY": 0.0})["total_loss_usd"] == 2000.0
    g = slice_state([fill("buy", 4, 500.0)], {"SPY": 4.0}, {"SPY": 600.0})
    assert (g["equity"], g["total_loss_usd"]) == (2400.0, 0.0)


def test_a_sell_returns_cash_and_a_fee_costs_it():
    rs = [fill("buy", 4, 500.0), fill("sell", 4, 450.0)]
    rs[1]["payload"]["fee"] = 1.5
    s = slice_state(rs, {}, {"SPY": 450.0}, symbols=("SPY",))
    assert s["positions"] == {} and s["cash"] == 1798.5 and s["equity"] == 1798.5


def test_other_brokers_fills_are_not_the_slices():
    s = slice_state([fill("buy", 4, 500.0, broker="sim")], {}, {})
    assert s["equity"] == 2000.0


def test_missing_price_falls_back_to_the_last_fill_price():
    assert slice_state([fill("buy", 2, 500.0)], {"SPY": 2.0}, {})["equity"] == 2000.0


def test_fails_closed_when_the_ledger_and_the_broker_disagree():
    s = slice_state([fill("buy", 4, 500.0)], {"SPY": 3.0}, {"SPY": 250.0})
    assert s["ok"] is False and s["equity"] is None and s["total_loss_usd"] is None
    assert s["differences"][0]["item"] == "position:SPY"
    # a position the ledger never saw, in a symbol the run trades
    assert slice_state([], {"SPY": 1.0}, {}, symbols=("SPY",))["ok"] is False
    # but one the run does not trade is the account's, not the slice's
    assert slice_state([], {"QQQ": 1.0}, {}, symbols=("SPY",))["ok"] is True

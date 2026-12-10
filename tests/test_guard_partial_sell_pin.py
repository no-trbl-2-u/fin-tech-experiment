"""Guard for footgun mutation-partial-sell-needs-two-sells: the broker's average cost after a partial sell.

A test of one buy and one full sell never reads the average cost after a partial sell, so a broker that
drops or mis-blends the cost passes it. The hand-figure pins in tests/test_broker.py sell in two parts. This
file runs those pins against two broken copies of SimBroker (in memory, nothing on disk changes) and fails if
a pin does not catch them, and shows that a one-buy-one-full-sell test cannot. Made-up bars, no network."""
import pytest

import test_broker as tb
from engine.broker import Order, SimBroker

PINS = ["test_mu_r_partial_sells_book_on_the_average_cost_and_a_buy_blends_it", "_mu_r_blend"]


def _drop_cost_after_a_partial_sell(real):
    def submit(self, order, *a, **kw):
        r = real(self, order, *a, **kw)
        if order.side == "sell":
            self._avg.pop(order.symbol, None)           # the trap: the cost goes with the first sell
        return r
    return submit


def _forget_the_held_shares_on_a_buy(real):
    def submit(self, order, *a, **kw):
        held = self._pos.get(order.symbol, 0.0)
        r = real(self, order, *a, **kw)
        if order.side == "buy" and held > 0 and order.symbol in self._avg:
            # the new buy's cost alone, not blended with the shares already held
            self._avg[order.symbol] = r.price + (r.fee / order.qty if order.qty else 0.0)
        return r
    return submit


MUTANTS = {"drops the cost on a partial sell": _drop_cost_after_a_partial_sell,
           "does not blend the held shares into a new buy": _forget_the_held_shares_on_a_buy}


def _one_buy_one_full_sell(tmp_path):
    """The shape of test the footgun warns about: it reads no average cost after a partial sell."""
    b, bars = tb._mu_r_broker(tmp_path, [100, 100, 110])
    tb._mu_r_trade(b, bars, 1, "buy", 10)
    s = tb._mu_r_trade(b, bars, 2, "sell", 10)
    assert s.realised_pnl == pytest.approx(10 * 108.9 - 1 - (10 * 101 + 1))
    assert b.positions() == {}


def test_the_pins_exist_and_sell_in_two_parts():
    for name in PINS:
        fn = getattr(tb, name, None)
        assert callable(fn), f"{name} is gone from tests/test_broker.py: the partial-sell pin is unguarded"
    src = open(tb.__file__, encoding="utf-8").read()
    assert '"sell", 4)' in src and '"sell", 6)' in src and '"sell", 8)' in src     # two or more sells per holding


@pytest.mark.parametrize("name", PINS)
def test_the_pins_pass_on_the_real_broker(tmp_path, name):
    getattr(tb, name)(tmp_path)


def test_a_one_buy_one_full_sell_test_cannot_see_the_trap(tmp_path, monkeypatch):
    # the cost dropped on a sell is never read again after a full sell: this passes on the broken broker
    monkeypatch.setattr(SimBroker, "submit", _drop_cost_after_a_partial_sell(SimBroker.submit))
    _one_buy_one_full_sell(tmp_path)


@pytest.mark.parametrize("label", sorted(MUTANTS))
def test_some_pin_fails_on_each_broken_broker(tmp_path_factory, monkeypatch, label):
    monkeypatch.setattr(SimBroker, "submit", MUTANTS[label](SimBroker.submit))
    caught = 0
    for i, name in enumerate(PINS):
        try:
            getattr(tb, name)(tmp_path_factory.mktemp(f"p{i}"))
        except Exception:                                  # AssertionError, or the KeyError of a dropped cost
            caught += 1
    assert caught, f"no partial-sell pin caught a broker that {label}: add a test that sells in two parts"

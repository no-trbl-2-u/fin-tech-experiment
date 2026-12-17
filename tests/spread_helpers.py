"""Shared setup of tests/test_broker_spread.py (44.4) and tests/test_broker_spread_expiry.py (44.5).

One fixed closes series and the shipped config/options.yaml (60-day window, premium 0.01425 added). Sessions are the
XNYS (or weekday) sessions from 2024-01-02; session 62 is 2024-04-02 (SPY open 484.57), the contracts expire on
Friday 2024-04-05 (session 65), settlement is on session 66. Only the close of session 65 changes between the
settlement cases. Leg prices below were worked from the model once (mid x 1.063 to buy, x 0.937 to sell, at 4
decimals) and the cash lines from them by hand: q x 100 x price, less the per-leg fees (0.0403 a contract bought,
0.0403 + 0.0000206 x 100 x price a contract sold). Cash is compared to the cent.
"""
import math
import os
from datetime import date

import pytest

from engine.broker import SimBroker, SpreadOrder
from engine.ledger import Ledger
from engine.options import load_options_config, model_price, parse_occ
from engine.reconcile import reconcile_broker
from helpers import ROOT, costs, relaxed_limits
from synth import make_bars, weekdays

OPTS = load_options_config(os.path.join(ROOT, "config", "options.yaml"))
DAYS = weekdays(date(2024, 1, 2), 70)
CLOSES = [470 + 4 * math.sin(i * 1.3) + 0.3 * i for i in range(70)]
EXPIRY, SETTLE = 65, 66
CENT = 0.005
SPREAD_LIMITS = {"spread_max_loss_pct": 100, "spread_open_risk_pct": 100}
LC, SC = "SPY240405C00485000", "SPY240405C00495000"       # debit call spread 485/495 (long 485, short 495)
LP, SP = "SPY240405P00475000", "SPY240405P00485000"       # credit put spread 475/485 (long 475, short 485)
DEBIT_KEY, CREDIT_KEY = "SPY|2024-04-05|call|485|495", "SPY|2024-04-05|put|475|485"


def bars(expiry_close=None):
    c = list(CLOSES)
    if expiry_close is not None:
        c[EXPIRY] = expiry_close
    return make_bars(DAYS, c, [v - 0.5 for v in c]), c


def mk(tmp_path, expiry_close=None, cash=10_000, limits=None, options=OPTS):
    led = Ledger(tmp_path / "l.jsonl")
    lim = limits or relaxed_limits(**SPREAD_LIMITS)
    return SimBroker(cash, lim, costs(), led, options=options), led, bars(expiry_close)[0]


def run_to(b, bs, n):
    """Sessions 0..n-1 opened and closed, then session n begun."""
    for bar in bs[:n]:
        b.begin_session(bar)
        b.mark_close(bar)
    b.begin_session(bs[n])


def next_day(b, bs, n):
    b.mark_close(bs[n])
    b.begin_session(bs[n + 1])


def debit(intent, n, q=2, **kw):
    d = dict(intent=intent, underlying="SPY", expiry="2024-04-05", right="call", long_symbol=LC, short_symbol=SC,
             long_strike=485, short_strike=495, qty=q, net_side="debit", signal_date=DAYS[n - 1])
    d.update(kw)
    return SpreadOrder(**d)


def credit(intent, n, q=2, **kw):
    d = dict(intent=intent, underlying="SPY", expiry="2024-04-05", right="put", long_symbol=LP, short_symbol=SP,
             long_strike=475, short_strike=485, qty=q, net_side="credit", signal_date=DAYS[n - 1])
    d.update(kw)
    return SpreadOrder(**d)


def mid(sym, n, bs):
    c = parse_occ(sym)
    closes = [x.close for x in bs[:n]]
    return model_price(c, bs[n].open, DAYS[n], closes, 0.0, OPTS["vol_window_days"], OPTS["vol_premium"],
                       OPTS["vol_premium_kind"])


def books(b, led, bs, n):
    """Equity is cash plus the marked legs (a sold leg negative), and the ledger rebuilds the positions and cash."""
    marked = sum(q * 100 * mid(s, n, bs) for s, q in b.positions().items())
    assert b.equity() == pytest.approx(b.cash() + marked, abs=1e-6)
    rep = reconcile_broker(led, b, 0.005, record=False)
    assert rep.ok, rep.differences
    assert rep.ledger_positions == b.positions()






def refusals(led):
    return [r["payload"] for r in led if r["kind"] == "refusal"]

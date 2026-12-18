"""The net-price spread fill, its fees and model version 3 (plan 44, chunk 44.7, acceptance A7).

The rule switches on only when config/options.yaml carries `spread: {leg_half_width_usd, leg_half_width_frac}` (44.6
writes them); every test here injects made-up numbers into a copy of the config, never the real file. Setup and the
model mids: tests/spread_helpers.py, session 62 (2024-04-02) to open, session 63 to close. Mids worked once from the
model (6 decimals):
  call 485 2.049004, call 495 0.076752   -> debit net mid 1.972252
  put 475 0.100291, put 485 2.479488     -> credit net mid 2.379198
  close on session 63: call 485 4.715753, call 495 0.250072 -> debit net mid 4.465681
                       put 475 0.001184, put 485 0.448336   -> credit net mid 0.447152
A leg's half-width is the larger of the dollar floor and frac x its mid, times the cost multiple.
"""
import os

import pytest

import engine.options as opt
from engine.broker import BrokerError, SimBroker, SpreadFill
from engine.ledger import Ledger
from engine.options import OptionsError, load_options_config, validate_options_config
from helpers import ROOT, costs, relaxed_limits
from spread_helpers import (CENT, LC, LP, OPTS, SC, SP, SPREAD_LIMITS, bars, books, credit, debit, mid, mk, next_day,
                            refusals, run_to)

TOL = 2e-6


def cfg(usd, frac):
    return dict(OPTS, spread={"leg_half_width_usd": usd, "leg_half_width_frac": frac})


def mkc(tmp_path, usd, frac, multiple=1.0, **kw):
    led = Ledger(tmp_path / "l.jsonl")
    bs = bars()[0]
    b = SimBroker(10_000, relaxed_limits(**SPREAD_LIMITS), costs(), led, options=cfg(usd, frac),
                  spread_cost_multiple=multiple, **kw)
    return b, led, bs


# ---------------------------------------------------------------- the helpers and the switch
def test_the_repo_config_carries_no_spread_numbers_so_the_rule_is_off():
    real = load_options_config(os.path.join(ROOT, "config", "options.yaml"))
    assert opt.spread_costs(real) is None and opt.model_version(real) == opt.OPTION_MODEL == 2


def test_model_version_is_3_only_with_both_numbers():
    assert opt.model_version(cfg(0.05, 0.02)) == opt.OPTION_MODEL_SPREAD == 3
    assert opt.model_version(dict(OPTS, spread=None)) == 2
    assert opt.spread_costs(cfg(0.05, 0.02)) == (0.05, 0.02)


def test_leg_half_width_is_the_larger_of_floor_and_share_times_the_multiple():
    assert opt.leg_half_width(2.0, 0.05, 0.01) == pytest.approx(0.05)        # floor binds (0.02 < 0.05)
    assert opt.leg_half_width(2.0, 0.01, 0.03) == pytest.approx(0.06)        # share binds
    assert opt.leg_half_width(2.0, 0.05, 0.01, 2) == pytest.approx(0.10)
    assert opt.leg_half_width(2.0, 0.01, 0.03, 2) == pytest.approx(0.12)


@pytest.mark.parametrize("sp", [{"leg_half_width_usd": 0.05}, {"leg_half_width_frac": 0.02}, {},
                                {"leg_half_width_usd": -1, "leg_half_width_frac": 0.02},
                                {"leg_half_width_usd": 0.05, "leg_half_width_frac": 1.0},
                                {"leg_half_width_usd": float("nan"), "leg_half_width_frac": 0.02},
                                {"leg_half_width_usd": True, "leg_half_width_frac": 0.02}, "x"])
def test_a_partial_or_bad_spread_block_is_refused(sp):
    with pytest.raises(OptionsError):
        validate_options_config(dict(OPTS, spread=sp))


def test_a_bad_cost_multiple_is_refused(tmp_path):
    for m in (-1, float("nan"), True, "2"):
        with pytest.raises(BrokerError):
            SimBroker(1000, relaxed_limits(), costs(), Ledger(tmp_path / "x.jsonl"), options=OPTS,
                      spread_cost_multiple=m)


# ---------------------------------------------------------------- absent keys: today's interim rule
@pytest.mark.parametrize("options", [OPTS, dict(OPTS, spread=None)])
def test_absent_numbers_fill_exactly_as_the_interim_rule(tmp_path, options):
    b, led, bs = mk(tmp_path, options=options)
    run_to(b, bs, 62)
    f = b.submit_spread(debit("open", 62))
    assert f.net_price == pytest.approx(2.1062, abs=1e-4)                    # as tests/test_broker_spread.py pins it
    assert f.legs[0].price == pytest.approx(2.049004 * 1.063, abs=1e-5)
    assert f.legs[1].price == pytest.approx(0.076752 * 0.937, abs=1e-5)
    assert b.cash() == pytest.approx(9578.60, abs=CENT)
    p = [r["payload"] for r in led if r["kind"] == "fill"][0]
    assert "option_model" not in p and "cost_multiple" not in p
    assert opt.model_version(options) == 2


def test_the_multiple_changes_nothing_while_the_rule_is_off(tmp_path):
    b, _, bs = mk(tmp_path)
    b2 = SimBroker(10_000, relaxed_limits(**SPREAD_LIMITS), costs(), Ledger(tmp_path / "m.jsonl"), options=OPTS,
                   spread_cost_multiple=2.0)
    for br in (b, b2):
        run_to(br, bs, 62)
    assert b.submit_spread(debit("open", 62)).net_price == b2.submit_spread(debit("open", 62)).net_price


# ---------------------------------------------------------------- debit, floor binding, 1x and 2x
def test_debit_open_floor_binds_1x(tmp_path):
    b, led, bs = mkc(tmp_path, 0.05, 0.02)
    run_to(b, bs, 62)
    f = b.submit_spread(debit("open", 62))
    assert isinstance(f, SpreadFill)
    lpx, spx = 2.049004 + 0.05, 0.076752 - 0.05                              # both floors bind: 0.02 x 2.049 = 0.041
    assert f.legs[0].price == pytest.approx(lpx, abs=TOL) and f.legs[1].price == pytest.approx(spx, abs=TOL)
    assert f.net_price == pytest.approx(1.972252 + 0.10, abs=TOL)            # net mid + both half-widths = 2.072252
    # fees as before, per leg: 0.0403 a contract on each, plus 0.0000206 x value on the sale
    assert f.legs[0].fee == pytest.approx(2 * 0.0403, abs=1e-6)
    assert f.legs[1].fee == pytest.approx(2 * 0.0403 + 0.0000206 * 200 * spx, abs=1e-6)
    cash = 10_000 - 200 * lpx - 0.0806 + 200 * spx - f.legs[1].fee
    assert b.cash() == pytest.approx(cash, abs=CENT) and b.cash() == pytest.approx(9585.39, abs=0.005)    # 10000 - 419.8008 - 0.0806 + 5.3504 - 0.0807
    assert b.open_spread_risk_usd() == pytest.approx(200 * 2.072252, abs=1e-3)
    books(b, led, bs, 62)


def test_debit_open_floor_binds_2x_doubles_the_move_not_the_fees(tmp_path):
    b, led, bs = mkc(tmp_path, 0.05, 0.02, 2.0)
    run_to(b, bs, 62)
    f = b.submit_spread(debit("open", 62))
    assert f.net_price == pytest.approx(1.972252 + 0.20, abs=TOL)            # 2.172252, even with the sold leg floored at 0
    assert f.legs[1].price == 0.0                                            # 0.076752 - 0.10 < 0: floored, shortfall to the bought leg
    assert f.legs[0].price == pytest.approx(2.149004 + 0.023248, abs=TOL)
    assert f.legs[0].fee == pytest.approx(0.0806, abs=1e-6) and f.legs[1].fee == pytest.approx(0.0806, abs=1e-6)
    books(b, led, bs, 62)


# ---------------------------------------------------------------- debit, share binding
def test_debit_open_share_binds_on_the_dear_leg_and_floor_on_the_cheap_one(tmp_path):
    b, led, bs = mkc(tmp_path, 0.01, 0.03)
    run_to(b, bs, 62)
    f = b.submit_spread(debit("open", 62))
    lhw, shw = 0.03 * 2.049004, 0.01            # 0.061470 (share); 0.03 x 0.076752 = 0.0023 < 0.01 (floor)
    assert f.legs[0].price == pytest.approx(2.049004 + lhw, abs=TOL)
    assert f.legs[1].price == pytest.approx(0.076752 - shw, abs=TOL)
    assert f.net_price == pytest.approx(1.972252 + 0.061470 + 0.01, abs=TOL)  # 2.043722


def test_debit_close_receives_the_net_mid_less_both_half_widths(tmp_path):
    b, led, bs = mkc(tmp_path, 0.05, 0.02)
    run_to(b, bs, 62)
    b.submit_spread(debit("open", 62))
    next_day(b, bs, 62)
    f = b.submit_spread(debit("close", 63))
    # session 63: 0.02 x 4.715753 = 0.094315 (share) on the long leg; 0.05 floor on the short (0.02 x 0.250 = 0.005)
    assert f.legs[0].side == "sell" and f.legs[1].side == "buy"
    assert f.legs[0].price == pytest.approx(4.715753 - 0.094315, abs=TOL)
    assert f.legs[1].price == pytest.approx(0.250072 + 0.05, abs=TOL)
    assert f.net_price == pytest.approx(4.465681 - 0.144315, abs=TOL)         # 4.321366 received
    books(b, led, bs, 63)


# ---------------------------------------------------------------- credit
def test_credit_open_1x_floor_and_share(tmp_path):
    b, led, bs = mkc(tmp_path, 0.01, 0.03)
    run_to(b, bs, 62)
    f = b.submit_spread(credit("open", 62))
    # long put 475 (bought): 0.03 x 0.100291 = 0.003 < 0.01, floor; short put 485 (sold): 0.03 x 2.479488 = 0.074385
    assert f.legs[0].price == pytest.approx(0.100291 + 0.01, abs=TOL)
    assert f.legs[1].price == pytest.approx(2.479488 - 0.074385, abs=TOL)
    assert f.net_price == pytest.approx(2.379198 - 0.084385, abs=TOL)         # 2.294813 received
    assert b.held_back_cash() == pytest.approx(2 * 100 * 10)                  # width 10 x 100 x 2, unchanged by the fill rule
    assert b.open_spread_risk_usd() == pytest.approx(200 * (10 - 2.294813), abs=1e-3)
    books(b, led, bs, 62)


def test_credit_open_2x_and_close_2x(tmp_path):
    b, led, bs = mkc(tmp_path, 0.05, 0.02, 2.0)
    run_to(b, bs, 62)
    f = b.submit_spread(credit("open", 62))
    # 2x: floors 0.10; share 0.04 x 2.479488 = 0.099180 < 0.10 so the floor binds on both legs
    assert f.net_price == pytest.approx(2.379198 - 0.20, abs=TOL)
    next_day(b, bs, 62)
    c = b.submit_spread(credit("close", 63))
    # a credit close pays the net mid plus both half-widths: 0.447152 + 0.10 + 0.10
    assert c.net_price == pytest.approx(0.447152 + 0.20, abs=TOL)
    assert c.legs[0].side == "sell" and c.legs[0].price == 0.0              # long put 0.001184 - 0.10 < 0: floored at 0
    assert c.legs[1].price == pytest.approx(0.448336 + 0.10 + (0.10 - 0.001184), abs=TOL)
    assert b.held_back_cash() == 0 and b.spreads() == {}
    books(b, led, bs, 63)


def test_1x_and_2x_differ_by_one_extra_half_width_each_way(tmp_path):
    nets = {}
    for m in (1.0, 2.0):
        sub = tmp_path / str(m)
        sub.mkdir()
        b, _, bs = mkc(sub, 0.05, 0.02, m)
        run_to(b, bs, 62)
        nets[m] = b.submit_spread(debit("open", 62)).net_price
    assert nets[2.0] - nets[1.0] == pytest.approx(0.10, abs=TOL)


# ---------------------------------------------------------------- ledger and refusals
def test_ledger_records_the_model_version_and_multiple_when_on(tmp_path):
    b, led, bs = mkc(tmp_path, 0.05, 0.02, 2.0)
    run_to(b, bs, 62)
    b.submit_spread(debit("open", 62))
    fills = [r["payload"] for r in led if r["kind"] == "fill"]
    assert len(fills) == 2 and all(p["option_model"] == 3 and p["cost_multiple"] == 2.0 for p in fills)
    o = [r["payload"] for r in led if r["kind"] == "order"][0]["order"]
    assert o["option_model"] == 3 and o["net_price"] == pytest.approx(2.172252, abs=TOL)


def test_a_single_option_fill_does_not_read_the_spread_block():
    # fill_price and fees take no spread numbers: a single option's price and fees are the same with the rule on
    assert opt.fill_price(2.0, "buy", "far", 0.063) == pytest.approx(2.126)
    assert opt.fill_price(2.0, "sell", "far", 0.063) == pytest.approx(1.874)
    assert opt.fees("sell", 2, 2.0, OPTS["fees"]) == pytest.approx(2 * 0.0403 + 0.0000206 * 2 * 100 * 2.0)


def test_a_net_price_at_or_over_the_width_is_still_refused(tmp_path):
    b, led, bs = mkc(tmp_path, 6.0, 0.02)          # absurd floor: the debit would cost 1.97 + 12 over the 10 width
    run_to(b, bs, 62)
    r = b.submit_spread(debit("open", 62))
    assert not isinstance(r, SpreadFill)
    assert b.cash() == 10_000 and b.positions() == {}
    assert any("outside 0 and the width" in x for p in refusals(led) for x in p.get("reasons", []))

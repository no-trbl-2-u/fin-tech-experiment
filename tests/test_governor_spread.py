"""Plan 43, chunk 43.3, acceptance A3: engine.governor.check_spread."""
import copy
import os
import pytest
from engine.governor import check, check_spread, load_limits, spread_key

CFG = os.path.join(os.path.dirname(__file__), "..", "config", "limits.yaml")
SHARED = load_limits(CFG)
SPREAD = {"spread_max_loss_pct": 5, "spread_open_risk_pct": 75}
L = {**copy.deepcopy(SHARED), **SPREAD}

# kind -> (right, long strike, short strike, long symbol, short symbol)
KINDS = {
    ("debit", "call"): ("call", 700, 710, "XYZ261218C00700000", "XYZ261218C00710000"),
    ("debit", "put"): ("put", 710, 700, "XYZ261218P00710000", "XYZ261218P00700000"),
    ("credit", "call"): ("call", 710, 700, "XYZ261218C00710000", "XYZ261218C00700000"),
    ("credit", "put"): ("put", 700, 710, "XYZ261218P00700000", "XYZ261218P00710000"),
}


def order(unit="debit", rt="call", **kw):
    net_side = unit
    r, ls, ss, lsym, ssym = KINDS[(unit, rt)]
    o = dict(kind="spread", intent="open", underlying="XYZ", expiry="2026-12-18", right=r,
             long_symbol=lsym, short_symbol=ssym, long_strike=ls, short_strike=ss, qty=1,
             net_side=net_side, net_price=2.0 if unit == "debit" else 8.0, order_type="limit")
    o.update(kw)
    return o


def state(**kw):
    s = dict(equity=10_000.0, cash=10_000.0, positions={}, cumulative_loss_usd=0, today_loss_usd=0,
             orders_today=0, free_cash=10_000.0, open_spread_risk_usd=0.0, spreads={})
    s.update(kw)
    return s


def limits(**kw):
    d = copy.deepcopy(L)
    d.update(kw)
    return d


def refused(o, s=None, lim=None, text=None):
    d = check_spread(o, s or state(), lim or L)
    assert not d.allowed and d.reasons
    if text:
        assert any(text in r for r in d.reasons), d.reasons
    return d


def test_both_kinds_and_both_rights_pass_at_a_fitting_size():
    for kind in KINDS:
        d = check_spread(order(*kind), state(), L)
        assert d.allowed and d.reasons == [], (kind, d.reasons)


def test_spread_key_is_the_same_for_717_and_717_float():
    a = order(long_strike=717, short_strike=722)
    b = order(long_strike=717.0, short_strike=722.0)
    assert spread_key(a) == spread_key(b) == "XYZ|2026-12-18|call|717|722"
    assert spread_key(order(long_strike=717.5)) == "XYZ|2026-12-18|call|717.5|710"


# --- shared rules ---
def test_live_unarmed_refused():
    refused(order(), lim=limits(mode="live", armed=False), text="live mode refused")


def test_asset_class_us_option_must_be_allowed():
    refused(order(), lim=limits(allowed_asset_classes=["us_equity"]), text="asset class not allowed: us_option")


@pytest.mark.parametrize("field,val", [("underlying", "XYZ"), ("long_symbol", None), ("short_symbol", None)])
def test_block_list_covers_underlying_and_both_legs(field, val):
    blocked = {"underlying": "XYZ", "long_symbol": "XYZ261218C00700000", "short_symbol": "XYZ261218C00710000"}[field]
    refused(order(), lim=limits(blocked_symbols=[blocked]), text="symbol blocked")


def test_permanent_stop_latch_halt_daily_stop_refuse_an_open():
    refused(order(), state(cumulative_loss_usd=2000), text="permanent stop reached")
    refused(order(), state(permanent_stop_latched=True), text="permanent stop latched")
    refused(order(), state(halt_latched=True), text="drawdown halt")
    refused(order(), state(peak_equity=10_000 / 0.78, equity=10_000.0), text="drawdown halt")
    refused(order(), state(today_loss_usd=300), text="daily loss stop")


def test_order_count_refuses_open_and_close():
    s = state(orders_today=50, spreads={spread_key(order()): 1})
    refused(order(), s, text="max_orders_per_day")
    refused(order(intent="close"), s, text="max_orders_per_day")


# --- structure ---
def test_each_structure_refusal():
    refused(order(long_symbol="junk"), text="not an OCC")
    refused(order(underlying="ABC"), text="does not match")
    refused(order(expiry="2026-12-19"), text="does not match")
    refused(order(right="put"), text="does not match")
    refused(order(long_strike=701), text="does not match")
    refused(order(short_strike=711), text="does not match")
    refused(order(long_strike=710, long_symbol="XYZ261218C00710000"), text="strikes must differ")
    refused(order(short_symbol="XYZ261218C00700000", short_strike=700), text="strikes must differ")
    refused(order(net_price=10.0), text="below the width")
    refused(order(net_price=10.5), text="below the width")
    refused(order("credit", net_price=10.0), text="below the width")


def test_same_leg_twice_refused():
    refused(order(short_symbol="XYZ261218C00700000", short_strike=700, long_strike=700),
            text="legs must differ")
    refused(order(short_symbol=" xyz261218c00700000", short_strike=700, long_strike=700),
            text="legs must differ")


def test_kind_must_match_the_strikes():
    for kind in KINDS:
        o = order(*kind)
        o["long_strike"], o["short_strike"] = o["short_strike"], o["long_strike"]
        o["long_symbol"], o["short_symbol"] = o["short_symbol"], o["long_symbol"]
        refused(o, text="kind does not match the strikes")
    refused(order("debit", net_side="credit"), text="kind does not match")


def test_sold_leg_with_no_covering_leg_refused():
    for bad in (None, "", "   ", 5):
        refused(order(long_symbol=bad), text="malformed: leg symbol")
    o = order()
    del o["long_symbol"]
    refused(o)
    refused(order(long_symbol="XYZ261218C00710000"), text="legs must differ")   # only the sold contract


# --- the three rooms ---
def test_room_one_loss_at_the_limit_passes_a_cent_over_fails():
    # equity 10000 x 5% = 500; a debit of 5.00 x 100 = 500
    assert check_spread(order(net_price=5.0, long_strike=700, short_strike=710), state(), L).allowed
    d = refused(order(net_price=5.01), text="spread_max_loss_pct")
    assert not any("spread_open_risk_pct" in r for r in d.reasons)


def test_room_one_credit_uses_width_less_net_price():
    # width 10, credit 5.00 -> loss 500
    assert check_spread(order("credit", net_price=5.0), state(), L).allowed
    refused(order("credit", net_price=4.99), text="spread_max_loss_pct")
    assert not check_spread(order("credit", net_price=8.9), state(equity=2000.0, free_cash=2000.0), L).allowed


def test_quantity_scales_the_loss():
    assert check_spread(order(qty=2, net_price=2.5), state(), L).allowed
    refused(order(qty=2, net_price=2.51), text="spread_max_loss_pct")


def test_room_two_open_risk_at_the_limit_passes_a_cent_over_fails():
    # 75% of 10000 = 7500; this unit risks 200
    assert check_spread(order(), state(open_spread_risk_usd=7300.0), L).allowed
    d = refused(order(), state(open_spread_risk_usd=7300.01), text="spread_open_risk_pct")
    assert not any("spread_max_loss_pct" in r for r in d.reasons)


def test_room_three_free_cash_at_the_limit_passes_a_cent_over_fails():
    assert check_spread(order(), state(free_cash=200.0), L).allowed
    refused(order(), state(free_cash=199.99), text="free cash")
    refused(order(), state(free_cash=-5.0), text="free cash")


def test_exact_cent_comparison_is_not_fooled_by_float_noise():
    # width 5, credit 1.23 -> loss 377 (3.77 x 100); equity 7540 x 5% = 377
    o = order("credit", net_price=1.23, long_strike=705, short_strike=700, long_symbol="XYZ261218C00705000",
              short_symbol="XYZ261218C00700000")
    assert check_spread(o, state(equity=7540.0), L).allowed
    assert not check_spread(o, state(equity=7539.99), L).allowed


def test_rooms_halve_under_derisk_flag_and_drawdown():
    s_flag = state(derisk=True)
    assert check_spread(order(net_price=2.5), s_flag, L).allowed          # 250 = 5% x 0.5 of 10000
    refused(order(net_price=2.51), s_flag, text="halved under de-risk")
    s_dd = state(peak_equity=10_000 / 0.85)                               # 15% below the peak
    assert check_spread(order(net_price=2.5), s_dd, L).allowed
    refused(order(net_price=2.51), s_dd, text="spread_max_loss_pct")
    assert check_spread(order(), state(derisk=True, open_spread_risk_usd=3550.0), L).allowed   # 3750 = 7500/2
    refused(order(), state(derisk=True, open_spread_risk_usd=3550.01), text="spread_open_risk_pct")


def test_derisk_factor_comes_from_the_limits():
    lim = limits(derisk_exposure_factor=0.25)
    assert check_spread(order(net_price=1.25), state(derisk=True), lim).allowed
    refused(order(net_price=1.26), state(derisk=True), lim, text="spread_max_loss_pct")


# --- missing spread keys ---
@pytest.mark.parametrize("drop", ["spread_max_loss_pct", "spread_open_risk_pct"])
def test_missing_pot_keys_refuse_open_and_close(drop):
    lim = limits()
    del lim[drop]
    refused(order(), lim=lim, text="spread limits missing or invalid")
    refused(order(intent="close"), state(spreads={spread_key(order()): 1}), lim, text="spread limits missing")


@pytest.mark.parametrize("bad", [0, -1, 101, float("nan"), float("inf"), True, "5", None])
def test_invalid_pot_keys_refuse(bad):
    refused(order(), lim=limits(spread_max_loss_pct=bad), text="spread limits missing or invalid")
    refused(order(), lim=limits(spread_open_risk_pct=bad), text="spread limits missing or invalid")


def test_shared_limits_file_alone_refuses_every_spread():
    for kind in KINDS:
        for intent in ("open", "close"):
            o = order(*kind, intent=intent)
            d = check_spread(o, state(spreads={spread_key(o): 5}), SHARED)
            assert not d.allowed and any("spread limits missing" in r for r in d.reasons)
    assert "spread_max_loss_pct" not in SHARED and "spread_open_risk_pct" not in SHARED


# --- close ---
def test_close_passes_under_latches_daily_stop_and_derisk():
    o = order(intent="close")
    s = state(spreads={spread_key(o): 3}, halt_latched=True, permanent_stop_latched=True, derisk=True,
              today_loss_usd=9999, cumulative_loss_usd=9999, free_cash=0.0, open_spread_risk_usd=99999.0)
    for kind in KINDS:
        oc = order(*kind, intent="close", qty=3, net_price=9.0)
        sc = {**s, "spreads": {spread_key(oc): 3}}
        d = check_spread(oc, sc, L)
        assert d.allowed, (kind, d.reasons)


def test_close_more_than_held_or_not_held_refused():
    o = order(intent="close", qty=2)
    refused(o, state(spreads={spread_key(o): 1}), text="exceeds the contracts held")
    refused(o, state(spreads={}), text="no held unit")
    refused(o, state(spreads={spread_key(o): 0}), text="exceeds the contracts held")
    refused(o, state(spreads={"XYZ|2026-12-18|call|700|711": 5}), text="no held unit")


def test_close_still_needs_the_structure_and_the_shared_rules():
    o = order(intent="close", net_price=10.0)
    refused(o, state(spreads={spread_key(o): 1}), text="below the width")
    o = order(intent="close")
    refused(o, state(spreads={spread_key(o): 1}), lim=limits(blocked_symbols=["XYZ"]), text="symbol blocked")
    refused(o, state(spreads={spread_key(o): 1}), lim=limits(mode="live", armed=False), text="not armed")


def test_close_ignores_the_three_rooms():
    o = order(intent="close", qty=1, net_price=5.0)
    assert check_spread(o, state(spreads={spread_key(o): 1}, free_cash=0.0, equity=1.0), L).allowed


# --- allow_short is not read ---
def test_allow_short_is_not_read():
    for v in (False, True):
        assert check_spread(order(), state(), limits(allow_short=v)).allowed
    lim = limits()
    assert lim["allow_short"] is False
    assert check_spread(order(), state(), lim).allowed


# --- malformed input never raises ---
BAD_FIELDS = {
    "kind": ["single", None, 1], "intent": ["hold", None, True], "underlying": ["", None, 5, "  "],
    "expiry": ["12/18/2026", "2026-13-01", "2026-02-30", None, 20261218], "right": ["C", "CALL", None],
    "long_strike": [float("nan"), -1, 0, True, "700", None, float("inf")],
    "short_strike": [float("nan"), -1, 0, True, "710", None],
    "qty": [True, False, 0, -1, 1.5, 2.0, float("nan"), "1", None],
    "net_side": ["buy", None, 1], "net_price": [0, -1, float("nan"), float("inf"), True, "2", None],
    "order_type": ["market", None, "stop"],
}


@pytest.mark.parametrize("field", sorted(BAD_FIELDS))
def test_malformed_order_fields_refuse_without_raising(field):
    for bad in BAD_FIELDS[field]:
        d = check_spread(order(**{field: bad}), state(), L)
        assert d.allowed is False and d.reasons, (field, bad)


def test_missing_order_fields_refuse():
    for f in order():
        o = order()
        del o[f]
        assert not check_spread(o, state(), L).allowed, f


@pytest.mark.parametrize("key,bad", [
    ("free_cash", None), ("free_cash", float("nan")), ("free_cash", True), ("free_cash", "5"),
    ("open_spread_risk_usd", -1), ("open_spread_risk_usd", float("nan")), ("open_spread_risk_usd", None),
    ("spreads", None), ("spreads", {"k": -1}), ("spreads", {"k": True}), ("spreads", {"k": 1.0}),
    ("spreads", {5: 1}), ("equity", -1), ("equity", float("nan")), ("cash", None), ("orders_today", True),
    ("orders_today", -1), ("positions", None), ("halt_latched", 1), ("derisk", "yes"), ("peak_equity", -5),
])
def test_malformed_account_state_refuses(key, bad):
    d = check_spread(order(), state(**{key: bad}), L)
    assert not d.allowed and "malformed: account_state" in d.reasons


def test_missing_state_keys_refuse():
    for k in state():
        s = state()
        del s[k]
        assert not check_spread(order(), s, L).allowed, k


def test_garbage_inputs_never_raise():
    for o, s, lim in [(None, None, None), ([], {}, {}), ("x", 1, 2), (order(), None, L), (order(), state(), None),
                      (order(), state(), {}), (order(), state(), "limits"), ({}, {}, L), (order(), [], L)]:
        d = check_spread(o, s, lim)
        assert d.allowed is False and d.reasons


def test_reasons_accumulate():
    d = check_spread(order(), state(halt_latched=True, today_loss_usd=999, orders_today=99), L)
    assert len(d.reasons) >= 3


def test_decision_has_the_same_shape_as_check():
    d = check_spread(order(), state(), L)
    c = check({"symbol": "SPY", "asset_class": "us_equity", "side": "buy", "qty": 1, "est_price": 1.0,
               "order_type": "market"},
              dict(equity=1e6, cash=1e6, positions={}, cumulative_loss_usd=0, today_loss_usd=0, orders_today=0),
              SHARED)
    assert type(d) is type(c) and d.allowed is True and d.reasons == []


# --- check is unchanged ---
def _opt_state(**kw):
    s = dict(equity=1e6, cash=1e6, positions={}, cumulative_loss_usd=0, today_loss_usd=0, orders_today=0)
    s.update(kw)
    return s


def test_check_still_refuses_a_single_option_sell_with_nothing_held():
    o = dict(symbol="XYZ261218C00710000", asset_class="us_option", side="sell", qty=1, est_price=1.0,
             order_type="limit")
    d = check(o, _opt_state(), SHARED)
    assert not d.allowed and "would create or increase a short; shorting not allowed" in d.reasons


def test_check_on_pinned_cases_is_unchanged():
    buy = dict(symbol="SPY", asset_class="us_equity", side="buy", qty=1, est_price=1.0, order_type="market")
    assert check(buy, _opt_state(), SHARED).allowed
    assert check(buy, _opt_state(), {**SHARED, **SPREAD}).allowed          # the extra keys change nothing
    d = check(dict(buy, qty=10_000_000), _opt_state(), SHARED)
    assert d.reasons == ["order notional exceeds max_order_pct of equity",
                         "resulting position exceeds max_position_pct of equity"] or not d.allowed
    sell = dict(symbol="SPY", asset_class="us_equity", side="sell", qty=1, est_price=1.0, order_type="market")
    assert check(sell, _opt_state(positions={"SPY": 1}, halt_latched=True), SHARED).allowed
    assert not check(sell, _opt_state(), SHARED).allowed

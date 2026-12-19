"""Plan 42.2, acceptance A2: Decision.facts says what each numeric rule measured, from the limits it was handed."""
import ast
import copy
import os
import yaml
import pytest
from engine import governor
from engine.governor import check, check_spread, load_limits, Decision

ROOT = os.path.join(os.path.dirname(__file__), "..")
CFG = os.path.join(ROOT, "config", "limits.yaml")
L = load_limits(CFG)
SPREAD = {"spread_max_loss_pct": 5, "spread_open_risk_pct": 75}
KEYS = {"code", "rule", "limit_key", "limit", "cap", "measured", "unit"}


def order(**kw):
    o = dict(symbol="ZZZ", asset_class="us_equity", side="buy", qty=1, est_price=10.0, order_type="market")
    o.update(kw)
    return o


def state(**kw):
    s = dict(equity=10_000.0, cash=10_000.0, positions={}, cumulative_loss_usd=0, today_loss_usd=0, orders_today=0)
    s.update(kw)
    return s


def limits(**kw):
    d = copy.deepcopy(L)
    if "max_order_usd" in kw:
        d.pop("max_order_pct", None)
    if "daily_loss_stop_usd" in kw:
        d.pop("daily_loss_stop_pct", None)
    d.update(kw)
    return d


def one(d, code):
    got = [f for f in d.facts if f["code"] == code]
    assert len(got) == 1, d.facts
    return got[0]


def test_decision_keeps_its_fields_and_defaults_to_no_facts():
    d = Decision(True, [])
    assert (d.allowed, d.reasons, d.facts) == (True, [], ())
    ok = check(order(), state(), L)
    assert ok.allowed and ok.facts == ()


def test_every_fact_has_the_shape_and_one_per_reason_here():
    d = check(order(qty=10_000), state(orders_today=10**6), L)
    assert not d.allowed and d.facts
    for f in d.facts:
        assert set(f) == KEYS and f["unit"] in governor.FACT_UNITS


def test_max_orders_per_day():
    d = check(order(), state(orders_today=L["max_orders_per_day"]), L)
    f = one(d, "max_orders_per_day")
    assert (f["limit_key"], f["limit"], f["cap"], f["measured"], f["unit"]) == (
        "max_orders_per_day", L["max_orders_per_day"], L["max_orders_per_day"], L["max_orders_per_day"], "count")


def test_max_order_dollar_and_percent_caps():
    lu = limits(max_order_usd=200)
    f = one(check(order(qty=30), state(), lu), "max_order")
    assert (f["limit_key"], f["limit"], f["cap"], f["measured"], f["unit"]) == ("max_order_usd", 200, 200, 300.0, "usd")
    lp = limits(max_order_pct=2)
    f = one(check(order(qty=30), state(), lp), "max_order")
    assert (f["limit_key"], f["limit"], f["cap"], f["measured"]) == ("max_order_pct", 2, 200.0, 300.0)


def test_max_position():
    f = one(check(order(qty=300), state(), L), "max_position")
    cap = 10_000 * L["max_position_pct"] / 100
    assert (f["limit_key"], f["limit"], f["cap"], f["measured"], f["unit"]) == (
        "max_position_pct", L["max_position_pct"], cap, 3000.0, "usd")
    f = one(check(order(qty=300), state(positions={"ZZZ": 100}), limits(max_position_pct=10)), "max_position")
    assert (f["limit"], f["cap"], f["measured"]) == (10, 1000.0, 4000.0)


def test_derisk_uses_the_factor_it_was_handed():
    lim = limits(derisk_exposure_factor=0.4)
    d = check(order(qty=200), state(derisk=True), lim)
    f = one(d, "derisk")
    cap = 10_000 * lim["max_position_pct"] / 100 * 0.4
    assert (f["limit_key"], f["limit"], f["cap"], f["measured"]) == ("derisk_exposure_factor", 0.4, cap, 2000.0)


def test_daily_loss_stop_pct_and_usd():
    f = one(check(order(), state(today_loss_usd=400), L), "daily_loss_stop")
    assert (f["limit_key"], f["limit"], f["cap"], f["measured"]) == (
        "daily_loss_stop_pct", L["daily_loss_stop_pct"], 10_000 * L["daily_loss_stop_pct"] / 100, 400)
    f = one(check(order(), state(today_loss_usd=50), limits(daily_loss_stop_usd=25)), "daily_loss_stop")
    assert (f["limit_key"], f["limit"], f["cap"], f["measured"]) == ("daily_loss_stop_usd", 25, 25, 50)


def test_permanent_stop_and_latch():
    f = one(check(order(), state(cumulative_loss_usd=2500), L), "permanent_stop")
    assert (f["limit_key"], f["limit"], f["measured"], f["unit"]) == (
        "permanent_stop_usd", L["permanent_stop_usd"], 2500, "usd")
    f = one(check(order(), state(permanent_stop_latched=True), L), "permanent_stop")
    assert (f["limit"], f["cap"], f["measured"]) == (None, None, None)


def test_drawdown_halt_measured_is_the_percent_below_peak():
    lim = limits(halt_drawdown_pct=30)
    f = one(check(order(), state(equity=6000.0, peak_equity=10_000.0), lim), "drawdown_halt")
    assert (f["limit_key"], f["limit"], f["cap"], f["measured"], f["unit"]) == (
        "halt_drawdown_pct", 30, 30, 40.0, "pct")


def test_risk_per_trade():
    f = one(check(order(qty=100, stop_price=9.0), state(), L), "risk_per_trade")
    assert (f["limit_key"], f["limit"], f["cap"], f["measured"]) == (
        "risk_per_trade_pct", L["risk_per_trade_pct"], 10_000 * L["risk_per_trade_pct"] / 100, 100.0)


def test_rules_without_a_number():
    lim = limits(blocked_symbols=["ZZZ"], mode="live", armed=False, allowed_asset_classes=["us_equity"])
    d = check(order(asset_class="crypto"), state(), lim)
    for code in ("blocked_symbol", "not_armed", "asset_class"):
        f = one(d, code)
        assert (f["limit"], f["cap"], f["measured"]) == (None, None, None)
    d = check(order(side="sell"), state(), L)
    f = one(d, "short")
    assert (f["limit"], f["cap"], f["measured"], f["unit"]) == (None, 0, 1, "shares")


def test_governor_error_keeps_the_facts_so_far():
    d = check(order(), "not a dict", L)
    assert not d.allowed and d.facts == ()


# --- spreads -------------------------------------------------------------------------------------------------
def sorder(**kw):
    o = dict(kind="spread", intent="open", underlying="XYZ", expiry="2026-12-18", right="call",
             long_symbol="XYZ261218C00700000", short_symbol="XYZ261218C00710000", long_strike=700, short_strike=710,
             qty=1, net_side="debit", net_price=2.0, order_type="limit")
    o.update(kw)
    return o


def sstate(**kw):
    s = state(free_cash=10_000.0, open_spread_risk_usd=0.0, spreads={})
    s.update(kw)
    return s


def slimits(**kw):
    return {**limits(), **SPREAD, **kw}


def test_spread_rooms_carry_limit_cap_and_measured():
    lim = slimits(spread_max_loss_pct=1, spread_open_risk_pct=2)
    d = check_spread(sorder(net_price=2.0), sstate(open_spread_risk_usd=150.0, free_cash=100.0), lim)
    f = one(d, "spread_max_loss")
    assert (f["limit_key"], f["limit"], f["cap"], f["measured"], f["unit"]) == ("spread_max_loss_pct", 1, 100.0, 200.0, "usd")
    f = one(d, "spread_open_risk")
    assert (f["limit_key"], f["limit"], f["cap"], f["measured"]) == ("spread_open_risk_pct", 2, 200.0, 350.0)
    f = one(d, "free_cash")
    assert (f["limit_key"], f["limit"], f["cap"], f["measured"]) == (None, None, 100.0, 200.0)


def test_spread_derisk_halving_shows_in_the_cap_not_the_limit():
    lim = slimits(spread_max_loss_pct=4)
    d = check_spread(sorder(net_price=2.5), sstate(derisk=True), lim)
    f = one(d, "spread_max_loss")
    assert f["limit"] == 4 and f["cap"] == round(10_000 * 4 / 100 * L["derisk_exposure_factor"], 9)
    assert "halved" in f["rule"]


def test_spread_shared_rules():
    d = check_spread(sorder(), sstate(today_loss_usd=1000, orders_today=L["max_orders_per_day"],
                                      cumulative_loss_usd=5000), slimits())
    assert one(d, "daily_loss_stop")["cap"] == 10_000 * L["daily_loss_stop_pct"] / 100
    assert one(d, "max_orders_per_day")["measured"] == L["max_orders_per_day"]
    assert one(d, "permanent_stop")["limit"] == L["permanent_stop_usd"]
    d = check_spread(sorder(), sstate(equity=5000.0, peak_equity=10_000.0), slimits())
    assert one(d, "drawdown_halt")["measured"] == 50.0


def test_spread_allowed_and_close_have_no_facts():
    assert check_spread(sorder(), sstate(), slimits()).facts == ()
    d = check_spread(sorder(intent="close"), sstate(), slimits())
    assert d.reasons and d.facts == ()


def test_allowed_and_reasons_do_not_depend_on_facts():
    d = check(order(qty=10_000), state(orders_today=10**6), L)
    assert len(d.reasons) >= len(d.facts) >= 1


def test_no_limit_number_is_typed_into_the_governor():
    """No numeric literal in engine/governor.py equals a number the limits file holds, except the ADR-0038
    defaults table (DRAWDOWN_DEFAULTS, which is a documented fallback) and the percent base 100."""
    cfg = yaml.safe_load(open(CFG))
    nums = {v for v in cfg.values() if isinstance(v, (int, float)) and not isinstance(v, bool)}
    nums.discard(100)
    tree = ast.parse(open(os.path.join(ROOT, "engine", "governor.py")).read())
    skip = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Assign) and any(getattr(t, "id", "") == "DRAWDOWN_DEFAULTS" for t in n.targets):
            skip |= {id(c) for c in ast.walk(n)}
    hits = [c.value for c in ast.walk(tree) if isinstance(c, ast.Constant) and id(c) not in skip
            and isinstance(c.value, (int, float)) and not isinstance(c.value, bool) and c.value in nums]
    assert hits == []

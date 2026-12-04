import copy
import os
import pytest
from engine.governor import check, load_limits, LimitsError, REQUIRED

CFG = os.path.join(os.path.dirname(__file__), "..", "config", "limits.yaml")
L = load_limits(CFG)
SYM = "SPY"


def order(**kw):
    o = dict(symbol=SYM, asset_class=L["allowed_asset_classes"][0], side="buy",
             qty=1, est_price=1.0, order_type="market")
    o.update(kw)
    return o


def state(**kw):
    s = dict(equity=1_000_000.0, cash=1_000_000.0, positions={}, cumulative_loss_usd=0,
             today_loss_usd=0, orders_today=0)
    s.update(kw)
    return s


def limits(**kw):
    d = copy.deepcopy(L)
    if "max_order_usd" in kw:           # exactly one order-cap key allowed (ADR-0027)
        d.pop("max_order_pct", None)
    if "max_order_pct" in kw:
        d.pop("max_order_usd", None)
    d.update(kw)
    return d


LU = limits(max_order_usd=200)          # dollar-cap variant for the dollar-cap tests


def test_baseline_allowed():
    d = check(order(), state(), L)
    assert d.allowed and d.reasons == []


def test_config_values_per_adrs():
    assert L["permanent_stop_usd"] == 2000 and L["mode"] == "paper" and L["armed"] is False
    assert L["allow_short"] is False
    assert set(L["allowed_asset_classes"]) == {"us_equity", "crypto", "us_option"}


def test_live_requires_armed():
    assert not check(order(), state(), limits(mode="live", armed=False)).allowed
    assert check(order(), state(), limits(mode="live", armed=True)).allowed
    assert not check(order(), state(), limits(mode="live", armed="true")).allowed  # not a bool: invalid limits


def test_asset_class_not_allowed():
    assert not check(order(asset_class="forex"), state(), L).allowed
    assert not check(order(), state(), limits(allowed_asset_classes=["crypto"])).allowed or \
        L["allowed_asset_classes"][0] == "crypto"


def test_short_refused_unless_allowed():
    assert not check(order(side="sell"), state(), L).allowed
    assert not check(order(side="sell", qty=3), state(positions={SYM: 2}), L).allowed
    assert check(order(side="sell", qty=2), state(positions={SYM: 2}), L).allowed
    assert check(order(side="sell"), state(), limits(allow_short=True)).allowed


def test_permanent_stop_blocks_buys_allows_reducing_sells():
    st = state(cumulative_loss_usd=L["permanent_stop_usd"], positions={SYM: 5})
    assert not check(order(), st, L).allowed
    assert not check(order(side="sell", qty=6), st, L).allowed
    assert check(order(side="sell", qty=5), st, L).allowed
    just_under = state(cumulative_loss_usd=L["permanent_stop_usd"] - 0.01)
    assert check(order(), just_under, L).allowed


def test_max_order_usd():
    over = LU["max_order_usd"] / 1.0 + 1
    assert not check(order(qty=over), state(), LU).allowed
    assert check(order(qty=LU["max_order_usd"]), state(), LU).allowed


def test_config_order_cap_is_100_pct_of_equity():
    assert L["max_order_pct"] == 100 and "max_order_usd" not in L          # ADR-0027
    assert check(order(qty=2000), state(equity=2000.0), L).allowed
    assert not check(order(qty=2001), state(equity=2000.0), L).allowed
    assert check(order(qty=2600), state(equity=2600.0), L).allowed           # grows with the account


def test_both_or_neither_order_cap_key_refused():
    both = limits(max_order_pct=100)
    both["max_order_usd"] = 2000
    assert not check(order(), state(), both).allowed
    neither = limits()
    neither.pop("max_order_pct")
    assert not check(order(), state(), neither).allowed


def test_option_multiplier():
    qty = LU["max_order_usd"] / 100 + 1  # price 1.0 x100 multiplier exceeds cap
    assert not check(order(asset_class="us_option", qty=qty), state(), LU).allowed


def test_max_position_pct():
    eq = 10_000.0
    cap = eq * L["max_position_pct"] / 100
    lim = limits(max_order_usd=10 * eq)
    X = "AAPL"   # not an index ETF (SPY is exempt, see ADR-0017 test)
    assert check(order(symbol=X, qty=cap), state(equity=eq), lim).allowed
    assert not check(order(symbol=X, qty=cap + 1), state(equity=eq), lim).allowed
    assert not check(order(symbol=X, qty=1), state(equity=eq, positions={X: cap}), lim).allowed  # increase
    assert not check(order(), state(equity=0), L).allowed


def test_daily_loss_stop_pct():
    eq = 10_000.0
    stop = eq * L["daily_loss_stop_pct"] / 100
    st = state(equity=eq, today_loss_usd=stop, positions={SYM: 1})
    assert not check(order(), st, L).allowed
    assert check(order(side="sell", qty=1), st, L).allowed  # reducing allowed
    assert check(order(), state(equity=eq, today_loss_usd=stop - 0.01), L).allowed


def test_daily_loss_stop_legacy_usd_only():
    lim = {k: v for k, v in L.items() if k != "daily_loss_stop_pct"}
    lim["daily_loss_stop_usd"] = 50
    assert not check(order(), state(today_loss_usd=50), lim).allowed
    assert check(order(), state(today_loss_usd=49.99), lim).allowed


def test_both_or_neither_daily_stop_key_refused(tmp_path):
    import yaml
    both = dict(L, daily_loss_stop_usd=50)
    neither = {k: v for k, v in L.items() if k != "daily_loss_stop_pct"}
    for d in (both, neither):
        p = tmp_path / "l.yaml"
        p.write_text(yaml.safe_dump(d))
        with pytest.raises(LimitsError):
            load_limits(p)
        assert not check(order(), state(), d).allowed


def test_shakedown_limits_still_load():
    sd = load_limits(os.path.join(os.path.dirname(CFG), "limits.shakedown.yaml"))
    assert sd["max_position_pct"] == 100 and sd["mode"] == "paper"
    assert ("daily_loss_stop_pct" in sd) != ("daily_loss_stop_usd" in sd)
    assert check(order(), state(), sd).allowed


def test_index_etf_exempt_from_position_cap_but_not_others():
    eq = 10_000.0
    lim = limits(max_order_usd=10 * eq)
    pct = L["max_position_pct"]
    assert pct < 100
    for etf in L["index_etf_symbols"]:
        assert check(order(symbol=etf, qty=eq), state(equity=eq), lim).allowed          # 100%
        assert not check(order(symbol=etf, qty=eq + 1), state(equity=eq), lim).allowed  # >100%
    ac = "us_equity"
    assert check(order(symbol="AAPL", asset_class=ac, qty=eq * pct / 100), state(equity=eq), lim).allowed
    assert not check(order(symbol="AAPL", asset_class=ac, qty=eq * pct / 100 + 1), state(equity=eq), lim).allowed
    # crypto and options never get the exemption, even under an ETF symbol
    assert not check(order(symbol=L["index_etf_symbols"][0], asset_class="crypto", qty=eq * pct / 100 + 1),
                     state(equity=eq), lim).allowed
    assert not check(order(symbol="DOGE/USD", asset_class="crypto", qty=eq * pct / 100 + 1),
                     state(equity=eq), lim).allowed


def test_crypto_exempt_symbols_only_for_crypto():
    eq = 10_000.0
    lim = limits(max_order_usd=10 * eq)
    pct = L["max_position_pct"]
    for coin in L["crypto_exempt_symbols"]:                                              # ADR-0029
        assert check(order(symbol=coin, asset_class="crypto", qty=eq), state(equity=eq), lim).allowed
        assert not check(order(symbol=coin, asset_class="crypto", qty=eq + 1), state(equity=eq), lim).allowed
        assert not check(order(symbol=coin, asset_class="us_equity", qty=eq * pct / 100 + 1),
                         state(equity=eq), lim).allowed



def test_risk_per_trade():
    eq = 100_000.0
    cap = eq * L["risk_per_trade_pct"] / 100
    lim = limits(max_order_usd=1e9, max_position_pct=100)
    o = dict(symbol="AAPL", asset_class="us_equity", qty=100, est_price=100.0)
    # risk per share 1 -> risk = qty
    assert check(order(**{**o, "qty": cap, "stop_price": 99.0}), state(equity=eq), lim).allowed
    d = check(order(**{**o, "qty": cap + 1, "stop_price": 99.0}), state(equity=eq), lim)
    assert not d.allowed and any("risk_per_trade" in r for r in d.reasons)
    # no stop_price: rule not applied
    assert check(order(**{**o, "qty": cap + 1}), state(equity=eq), lim).allowed
    # reducing sell with a wide stop is not risk-checked
    assert check(order(**{**o, "side": "sell", "qty": cap + 1, "stop_price": 1.0}),
                 state(equity=eq, positions={"AAPL": cap + 1}), lim).allowed


@pytest.mark.parametrize("sp", [0, -1, None, "99", float("nan"), float("inf"), True])
def test_bad_stop_price_refused(sp):
    d = check(order(stop_price=sp), state(), L)
    assert not d.allowed and any("stop_price" in r for r in d.reasons)


def test_orders_per_day():
    n = L["max_orders_per_day"]
    assert not check(order(), state(orders_today=n), L).allowed
    assert check(order(), state(orders_today=n - 1), L).allowed


def test_blocklist_case_insensitive():
    for s in L["blocked_symbols"]:
        for v in (s, s.lower(), " " + s + " "):
            d = check(order(symbol=v), state(positions={v: 5}), L)
            assert not d.allowed and any("blocked" in r for r in d.reasons)
        assert not check(order(symbol=s, side="sell"), state(positions={s: 5}), L).allowed


@pytest.mark.parametrize("kw", [
    dict(qty=0), dict(qty=-1), dict(qty=None), dict(qty="1"), dict(qty=float("nan")),
    dict(qty=True), dict(est_price=None), dict(est_price=0), dict(est_price=-5),
    dict(est_price=float("inf")), dict(side="hold"), dict(side=None), dict(symbol=""),
    dict(symbol=None), dict(asset_class=None), dict(order_type="weird"), dict(order_type=None),
])
def test_bad_order_fails_closed(kw):
    assert not check(order(**kw), state(), L).allowed


def test_missing_order_fields_fail_closed():
    for k in order():
        o = order()
        del o[k]
        assert not check(o, state(), L).allowed


@pytest.mark.parametrize("kw", [
    dict(equity=None), dict(equity=float("nan")), dict(cash="x"), dict(positions=None),
    dict(positions={"A": "1"}), dict(cumulative_loss_usd=None), dict(today_loss_usd=None),
    dict(orders_today=None), dict(orders_today=-1), dict(orders_today=1.5),
])
def test_bad_state_fails_closed(kw):
    assert not check(order(), state(**kw), L).allowed


def test_missing_state_keys_fail_closed():
    for k in state():
        s = state()
        del s[k]
        assert not check(order(), s, L).allowed


def test_garbage_inputs_never_raise():
    for o, s, l in [(None, None, None), ([], {}, L), (order(), [], L), (order(), state(), None),
                    (order(), state(), {}), ("x", "y", "z")]:
        d = check(o, s, l)
        assert d.allowed is False and d.reasons


def test_invalid_limits_fail_closed_in_check():
    for k in REQUIRED:
        bad = copy.deepcopy(L)
        del bad[k]
        assert not check(order(), state(), bad).allowed


def test_load_limits_fail_closed(tmp_path):
    with pytest.raises(LimitsError):
        load_limits(tmp_path / "nope.yaml")
    p = tmp_path / "bad.yaml"
    p.write_text(":\n  - [unclosed")
    with pytest.raises(LimitsError):
        load_limits(p)
    p.write_text("[1, 2]")
    with pytest.raises(LimitsError):
        load_limits(p)
    for k in REQUIRED:
        d = {kk: vv for kk, vv in L.items() if kk != k}
        import yaml
        p.write_text(yaml.safe_dump(d))
        with pytest.raises(LimitsError):
            load_limits(p)
    for k, v in [("max_order_usd", "TBD-round-3"), ("mode", "yolo"), ("armed", "false"),
                 ("permanent_stop_usd", None), ("max_orders_per_day", -1),
                 ("max_position_pct", 500), ("blocked_symbols", "ANTH"),
                 ("risk_per_trade_pct", 0), ("daily_loss_stop_pct", 101), ("index_etf_symbols", "SPY"),
                 ("crypto_exempt_symbols", "BTC/USD")]:
        import yaml
        d = dict(L); d[k] = v
        p.write_text(yaml.safe_dump(d))
        with pytest.raises(LimitsError):
            load_limits(p)


def test_reasons_accumulate():
    d = check(order(asset_class="forex", symbol=L["blocked_symbols"][0]), state(), L)
    assert len(d.reasons) >= 2


def test_blocklist_covers_options_on_blocked_underlying():
    root = L["blocked_symbols"][0].upper()
    d = check(order(asset_class="us_option", symbol=f"{root}261218C00100000"), state(), L)
    assert not d.allowed and any("blocked" in r for r in d.reasons)


def test_blocklist_does_not_catch_longer_tickers():
    root = L["blocked_symbols"][0].upper()
    d = check(order(symbol=root + "X"), state(), L)
    assert not any("blocked" in r for r in d.reasons)


def test_reducing_sell_is_exempt_from_max_order_usd():
    # ADR-0027: a position that grew past the cap can still be closed in one order.
    big = LU["max_order_usd"] * 3
    held = state(positions={SYM: big})
    assert check(order(side="sell", qty=big), held, LU).allowed
    eq_held = state(equity=2000.0, positions={SYM: 2600})                    # pct cap: same exemption
    assert check(order(side="sell", qty=2600), eq_held, L).allowed


def test_buy_over_max_order_usd_still_refused_when_holding():
    big = LU["max_order_usd"] * 3
    held = state(positions={SYM: big})
    assert not check(order(side="buy", qty=LU["max_order_usd"] + 1), held, LU).allowed

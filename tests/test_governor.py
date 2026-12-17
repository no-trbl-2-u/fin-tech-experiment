import copy
import os
import pytest
from engine import governor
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
BLK = "ZZZT"                            # made-up ticker the tests block themselves (ADR-0061: nothing real is blocked)
LB = limits(blocked_symbols=[BLK])      # the real limits, plus one blocked symbol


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
    d = check(order(asset_class="us_option", symbol="SPY261218C00100000", qty=qty), state(), LU)
    assert not d.allowed and d.reasons == ["order notional exceeds max_order_usd"]
    assert check(order(asset_class="us_option", symbol="SPY261218C00100000", qty=qty - 1), state(), LU).allowed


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
    for s in LB["blocked_symbols"]:
        for v in (s, s.lower(), " " + s + " "):
            d = check(order(symbol=v), state(positions={v: 5}), LB)
            assert not d.allowed and any("blocked" in r for r in d.reasons)
        assert not check(order(symbol=s, side="sell"), state(positions={s: 5}), LB).allowed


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
    d = check(order(asset_class="forex", symbol=BLK), state(), LB)
    assert len(d.reasons) >= 2


def test_blocklist_covers_options_on_blocked_underlying():
    root = LB["blocked_symbols"][0].upper()
    d = check(order(asset_class="us_option", symbol=f"{root}261218C00100000"), state(), LB)
    assert not d.allowed and any("blocked" in r for r in d.reasons)


def test_blocklist_does_not_catch_longer_tickers():
    root = LB["blocked_symbols"][0].upper()
    d = check(order(symbol=root + "X"), state(), LB)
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


# --- 02.4: the block-list mechanism (CHARTER.md s2; ADR-0003 held ANT, ADR-0061 emptied the list) ---

SHAKEDOWN = os.path.join(os.path.dirname(__file__), "..", "config", "limits.shakedown.yaml")
OPT = "261218C00100000"                 # expiry, call, strike: the tail of an OCC contract symbol

BLOCKED_FORMS = [
    "ZZZT", "zzzt", "Zzzt", "zZzT", "ZZZT ", " ZZZT", "  ZZZT  ", "\tZZZT", "ZZZT\t", "\tzzzt\n", "Z ZZT",
    "ZZZT" + OPT,                       # compact OCC form
    "ZZZT  " + OPT,                     # OCC padded form: root padded with spaces to six characters
    "zzzt  " + OPT, "Zzzt  261218c00100000", "zzzt" + OPT.lower(),
    "  ZZZT  " + OPT, "\tZZZT  " + OPT + " ", "ZZZT\t" + OPT, "ZZZT " + OPT, "ZZZT     " + OPT,
    "ZZZT  261218P00100000", "ZZZT  " + OPT,
    "ZZZT 261218 C 00100000",
    "ZZZT261218C100", "ZZZT_" + OPT, "ZZZT-" + OPT, "ZZZT.W", "ZZZT/USD", "ZZZT\u200b",   # not OCC, still ZZZT first
]


def _blocked(d):
    return not d.allowed and any("blocked" in r for r in d.reasons)


def test_real_limits_file_blocks_nothing_adr_0061():
    # ADR-0061 (supersedes ADR-0003): ANT trades like any other stock; the mechanism stays, the lists are empty
    real = load_limits(CFG)             # the real file, through the governor's own loader; read only
    assert real["blocked_symbols"] == []
    assert governor.ALWAYS_BLOCKED == frozenset()
    assert not _blocked(check(order(symbol="ANT"), state(), real))
    assert not _blocked(check(order(symbol="ANT", side="sell"), state(positions={"ANT": 5}), real))
    opt = check(order(symbol="ANT   " + OPT, asset_class="us_option"), state(), real)
    assert not _blocked(opt)            # other reasons (an asset class the file does not allow) may still apply


def test_shakedown_limits_file_blocks_nothing_adr_0061():
    real = load_limits(SHAKEDOWN)
    assert real["blocked_symbols"] == []
    assert governor.ALWAYS_BLOCKED == frozenset()
    assert not _blocked(check(order(symbol="ANT"), state(), real))
    assert not _blocked(check(order(symbol="ANT   " + OPT, asset_class="us_option"), state(), real))


@pytest.mark.parametrize("sym", BLOCKED_FORMS)
@pytest.mark.parametrize("ac", ["us_equity", "us_option", "crypto"])
def test_listed_symbol_refused_however_it_is_written(sym, ac):
    assert _blocked(check(order(symbol=sym, asset_class=ac), state(), LB))
    # a reducing sell is refused too
    assert _blocked(check(order(symbol=sym, asset_class=ac, side="sell"), state(positions={sym: 5}), LB))


@pytest.mark.parametrize("sym", BLOCKED_FORMS)
@pytest.mark.parametrize("listed", [[], ["SPY"], ["ZZZTX"]])
def test_always_blocked_refused_even_when_the_block_list_lacks_it(sym, listed, monkeypatch):
    monkeypatch.setattr(governor, "ALWAYS_BLOCKED", frozenset({BLK}))
    lim = limits(blocked_symbols=listed)
    assert _blocked(check(order(symbol=sym), state(), lim))
    assert _blocked(check(order(symbol=sym, asset_class="us_option"), state(), lim))


@pytest.mark.parametrize("sym", ["QQQ   " + OPT, "qqq   " + OPT, " QQQ" + OPT, "QQQ\t" + OPT, "QQQ", " qqq "])
@pytest.mark.parametrize("entry", ["QQQ", "qqq", " Qqq "])
def test_padded_option_on_a_listed_symbol_is_blocked(sym, entry):
    # the list path on its own, with a symbol the built-in block does not name
    assert _blocked(check(order(symbol=sym, asset_class="us_option"), state(), limits(blocked_symbols=[entry])))


@pytest.mark.parametrize("sym", ["ZZZTX", "ZZZTH", "XZZZT", "WZZZT", "PLZZZT", "ZZZTS" + OPT, "ZZZTS " + OPT,
                                 "XZZZT " + OPT, "SPY", "BTC/USD"])
def test_block_does_not_catch_other_tickers(sym, monkeypatch):
    monkeypatch.setattr(governor, "ALWAYS_BLOCKED", frozenset({BLK}))
    for ac in ("us_equity", "us_option"):
        assert not any("blocked" in r for r in check(order(symbol=sym, asset_class=ac), state(), LB).reasons)


@pytest.mark.parametrize("sym", ["SPY   " + OPT, "SPY" + OPT, " spy   " + OPT, "BRK.B " + OPT, "F     " + OPT])
def test_padded_option_on_an_unblocked_symbol_still_passes(sym):
    d = check(order(symbol=sym, asset_class="us_option"), state(), L)
    assert d.allowed and d.reasons == []
    # the qty held is still found under the symbol as written, so a reducing sell stays one
    d = check(order(symbol=sym, asset_class="us_option", side="sell", qty=5), state(positions={sym: 5}), L)
    assert d.allowed and d.reasons == []
    assert not check(order(symbol=sym, asset_class="us_option", side="sell", qty=6), state(positions={sym: 5}), L).allowed


@pytest.mark.parametrize("sym", ["SPY", "SPY261218C100", "SPY 261218X00100000", "SPY_" + OPT, "O:SPY" + OPT,
                                 "TOOLONG" + OPT, "261218C00100000", "SPY2612180C00100000", "???"])
def test_option_whose_underlying_cannot_be_worked_out_is_refused(sym):
    d = check(order(symbol=sym, asset_class="us_option"), state(), L)
    assert not d.allowed and any("option symbol not recognised" in r for r in d.reasons)


def test_stock_orders_are_not_asked_for_an_option_symbol():
    for sym in ("SPY", "BRK.B", "SPY" + OPT):
        assert not any("option symbol" in r for r in check(order(symbol=sym), state(), L).reasons)


def test_real_limits_file_daily_loss_stop_is_3_percent_adr_0038():
    """ADR-0038 (2026-12-06): the owner's value, read from the real file so an edit cannot go unnoticed."""
    real = load_limits(CFG)
    assert real["daily_loss_stop_pct"] == 3 and "daily_loss_stop_usd" not in real
    eq = 10_000.0
    held = {SYM: 5}
    lost_3 = state(equity=eq, positions=held, today_loss_usd=eq * 3 / 100)       # 3% of equity lost today
    d = check(order(), lost_3, real)
    assert not d.allowed and d.reasons == ["daily loss stop reached: opening orders refused"]
    assert check(order(side="sell", qty=5), lost_3, real).allowed                # a sell that reduces passes
    just_under = state(equity=eq, positions=held, today_loss_usd=eq * 3 / 100 - 0.01)
    assert check(order(), just_under, real).allowed                              # 2.9999% does not trip it
    assert not check(order(), state(equity=eq, today_loss_usd=eq * 0.04), real).allowed


# --- spec 28.4: the order cap as a share of equity, the position cap for an option (MU-V, MU-Z) ---
# The dial is set inside each test (D112); config/limits.yaml is not read for it and does not change.
MU_OPT = "SPY261218C00100000"


def test_mu_v_max_order_pct_refuses_over_5_percent_of_equity():
    lim = limits(max_order_pct=5, max_position_pct=100)
    eq = 10_000.0                                   # cap = 10,000 * 5 / 100 = 500
    d = check(order(qty=600), state(equity=eq), lim)
    assert not d.allowed and d.reasons == ["order notional exceeds max_order_pct of equity"]
    assert check(order(qty=500), state(equity=eq), lim).allowed
    assert check(order(qty=501), state(equity=eq), lim).allowed is False


def test_mu_v_a_sell_that_only_reduces_is_not_held_to_the_order_cap():
    lim = limits(max_order_pct=5, max_position_pct=100)
    d = check(order(side="sell", qty=600), state(equity=10_000.0, positions={SYM: 600}), lim)
    assert d.allowed and d.reasons == []


# An option counts x100. Equity 10,000, max_position_pct 50 -> cap 5,000; price 1.0.
#   51 contracts = 5,100 refused; 50 = 5,000 allowed; 49 = 4,900 allowed.
#   30 held + 21 = 51 contracts = 5,100 refused; 30 held + 19 = 49 = 4,900 allowed.
def _opt_limits(**kw):
    return limits(max_order_usd=1e9, max_position_pct=50, **kw)


def test_mu_z_option_position_cap_counts_the_multiplier():
    lim, eq = _opt_limits(), 10_000.0
    d = check(order(asset_class="us_option", symbol=MU_OPT, qty=51), state(equity=eq), lim)
    assert not d.allowed and d.reasons == ["resulting position exceeds max_position_pct of equity"]
    assert check(order(asset_class="us_option", symbol=MU_OPT, qty=50), state(equity=eq), lim).allowed
    assert check(order(asset_class="us_option", symbol=MU_OPT, qty=49), state(equity=eq), lim).allowed


def test_mu_z_option_position_cap_counts_what_is_held():
    lim, eq = _opt_limits(), 10_000.0
    held = {MU_OPT: 30}
    d = check(order(asset_class="us_option", symbol=MU_OPT, qty=21), state(equity=eq, positions=held), lim)
    assert not d.allowed and d.reasons == ["resulting position exceeds max_position_pct of equity"]
    assert check(order(asset_class="us_option", symbol=MU_OPT, qty=19), state(equity=eq, positions=held), lim).allowed


def test_mu_z_an_account_of_one_dollar_can_buy_ten_cents():
    # 1 contract x 0.001 x 100 = 0.10 dollars against a cap of 1 * 100% = 1 dollar: allowed.
    # `eq <= 1` for `eq <= 0` would refuse it; an account of 0 is refused.
    lim = limits(max_order_usd=1e9, max_position_pct=100)
    o = order(asset_class="us_option", symbol=MU_OPT, qty=1, est_price=0.001)
    assert check(o, state(equity=1.0, cash=1.0), lim).allowed
    assert not check(o, state(equity=0.0, cash=0.0), lim).allowed


# ---- 26.24 (X-D, D88, A54): an exact fall to the cent reads as exact ----------------------------------

from engine.governor import drawdown_pct  # noqa: E402


def _held_halt(peak, equity):
    return check(order(), state(equity=equity, peak_equity=peak), L)


def test_a54_the_proof_case_peak_1003_50_equity_782_73_is_22_and_halts():
    assert drawdown_pct(782.73, 1003.5) == 22.0                      # 21.999999999999996 before 26.24
    d = _held_halt(1003.5, 782.73)
    assert not d.allowed and any("drawdown halt" in r for r in d.reasons)


def test_a54_one_cent_above_the_22_percent_bar_is_allowed():
    assert drawdown_pct(782.74, 1003.5) < 22.0
    assert _held_halt(1003.5, 782.74).allowed


@pytest.mark.parametrize("peak,at_22,at_15", [(1003.5, 782.73, None), (1003.0, 782.34, 852.55), (2303.0, 1796.34, 1957.55)])
def test_a54_peaks_in_cents_read_exact_at_both_bars(peak, at_22, at_15):
    assert drawdown_pct(at_22, peak) == 22.0
    assert drawdown_pct(round(at_22 + 0.01, 2), peak) < 22.0
    assert not _held_halt(peak, at_22).allowed and _held_halt(peak, round(at_22 + 0.01, 2)).allowed
    if at_15 is not None:
        assert drawdown_pct(at_15, peak) == 15.0
        assert drawdown_pct(round(at_15 + 0.01, 2), peak) < 15.0


def test_a54_the_15_percent_bar_derisks_at_the_exact_fall_and_not_a_cent_above():
    peak, bar = 2303.0, 1957.55
    big_buy = order(symbol="SPY", qty=1, est_price=0.6 * bar)                     # 60% of equity: over the 50% de-risk cap
    d = check(big_buy, state(equity=bar, peak_equity=peak), L)
    assert not d.allowed and any("de-risk" in r for r in d.reasons)
    assert check(big_buy, state(equity=round(bar + 0.01, 2), peak_equity=peak), L).allowed


def test_a54_every_exact_fall_to_the_cent_reads_exact_and_a_cent_above_does_not():
    """Peaks in whole cents for which 22% (every 50 cents) or 15% (every 20 cents) of the peak is a whole cent."""
    for cents in range(100_000, 1_000_000, 50):
        peak, eq = cents / 100, cents * 78 // 100 / 100
        assert drawdown_pct(eq, peak) >= 22.0, (peak, eq)
        assert drawdown_pct(eq + 0.01, peak) < 22.0, (peak, eq)
    for cents in range(100_000, 1_000_000, 20):
        peak, eq = cents / 100, cents * 85 // 100 / 100
        assert drawdown_pct(eq, peak) >= 15.0, (peak, eq)
        assert drawdown_pct(eq + 0.01, peak) < 15.0, (peak, eq)


def test_a54_drawdown_pct_keeps_its_other_readings():
    assert drawdown_pct(10_000, 10_000) == 0.0 and drawdown_pct(11_000, 10_000) == 0.0       # at or above the peak
    assert drawdown_pct(7_800, 10_000) == 22.0
    assert drawdown_pct(5_000, None) == 0.0 and drawdown_pct(5_000, 0) == 0.0 and drawdown_pct(5_000, -1) == 0.0
    assert drawdown_pct(None, 10_000) == 0.0 and drawdown_pct(float("nan"), 10_000) == 0.0
    assert drawdown_pct(1, 3) == 66.666666667                                                 # worked to 9 decimals


# -- 27.11 (A21): one option contract is one position, whatever its spelling --------------------
def test_held_option_quantity_counts_every_spelling_of_the_contract():
    padded, compact = "SPY   261218C00100000", "SPY261218C00100000"
    big = limits(max_order_usd=1e9)
    # a padded holding is what a compact sell reduces: no short
    d = check(order(asset_class="us_option", symbol=compact, side="sell", qty=2),
              state(positions={padded: 2}), big)
    assert d.allowed, d.reasons
    # and selling more than held across spellings is still a short
    d = check(order(asset_class="us_option", symbol=compact, side="sell", qty=3),
              state(positions={padded: 2}), big)
    assert not d.allowed and any("short" in r for r in d.reasons)


def test_position_cap_counts_every_spelling_of_the_contract():
    padded, compact = "SPY   261218C00100000", "SPY261218C00100000"
    eq = 10_000.0
    lim = limits(max_order_usd=1e9)
    cap = eq * lim["max_position_pct"] / 100
    px = 1.0
    n = int(cap / (px * 100))                      # contracts that just fit the cap
    ok = check(order(asset_class="us_option", symbol=compact, qty=n, est_price=px), state(equity=eq), lim)
    assert ok.allowed, ok.reasons
    # the same contract already held under another spelling counts toward the cap
    d = check(order(asset_class="us_option", symbol=compact, qty=n, est_price=px),
              state(equity=eq, positions={padded: n}), lim)
    assert not d.allowed and "resulting position exceeds max_position_pct of equity" in d.reasons


# ---- 26.22 (MU-E, MU-F) -----------------------------------------------------------------------------------------

def test_mu_e_planned_loss_is_quantity_times_the_distance_to_the_stop():
    eq = 100_000.0
    cap = eq * L["risk_per_trade_pct"] / 100                      # dollars at risk
    lim = limits(max_order_usd=1e9, max_position_pct=100)
    o = dict(symbol="AAPL", asset_class="us_equity", qty=1, est_price=100.0)
    half = cap / 2                                                # a stop 2 below: each share risks 2
    assert check(order(**{**o, "qty": half, "stop_price": 98.0}), state(equity=eq), lim).allowed
    d = check(order(**{**o, "qty": half + 1, "stop_price": 98.0}), state(equity=eq), lim)
    assert not d.allowed and any("risk_per_trade" in r for r in d.reasons)
    # a stop 0.5 below: each share risks half a dollar, twice the shares fit
    assert check(order(**{**o, "qty": cap * 2, "stop_price": 99.5}), state(equity=eq), lim).allowed
    assert not check(order(**{**o, "qty": cap * 2 + 1, "stop_price": 99.5}), state(equity=eq), lim).allowed
    # a stop above the price counts the distance too
    assert not check(order(**{**o, "qty": half + 1, "stop_price": 102.0}), state(equity=eq), lim).allowed


def test_mu_f_the_derisk_cap_counts_an_option_contract_as_100_shares():
    opt = dict(symbol="SPY261218C00100000", asset_class="us_option", est_price=1.0)   # a premium of 1.00: 100 a contract
    eq = 10_000.0
    lim = limits(max_order_usd=1e9, max_position_pct=100)
    st = state(equity=eq, cash=eq, peak_equity=eq, derisk=True)
    assert check(order(**opt, qty=50), st, lim).allowed                  # 50 x 100 = 5,000: half of equity
    d = check(order(**opt, qty=51), st, lim)                             # 5,100: over the half
    assert not d.allowed and any("de-risk" in r for r in d.reasons)
    d = check(order(**opt, qty=101), state(equity=eq, cash=eq), lim)     # not de-risked: the plain cap, 10,100 > 10,000
    assert not d.allowed and any("max_position_pct" in r for r in d.reasons)


# --- 32.5 (severity 3 pins; green on today's code) ---

@pytest.mark.parametrize("key", ["derisk_drawdown_pct", "derisk_resume_pct", "halt_drawdown_pct",
                                 "derisk_exposure_factor"])
@pytest.mark.parametrize("bad", [0, -1, True, float("nan")])
def test_mu3_governor_14_zero_negative_or_boolean_drawdown_limits_are_refused_at_load(key, bad):
    # Zero for the resume percent or the exposure factor passes the ordering checks (0 < 15 < 22 <= 100,
    # 0 <= 1) and is stopped only by the positive-number check.
    from engine.governor import validate_limits
    validate_limits(limits())                                 # the control: today's limits load
    with pytest.raises(LimitsError, match="must be positive numbers"):
        validate_limits(limits(**{key: bad}))


def test_mu3_governor_108_resume_percent_equal_to_the_derisk_percent_is_refused_at_load():
    from engine.governor import validate_limits
    validate_limits(limits(derisk_resume_pct=14, derisk_drawdown_pct=15))     # one below: loads
    with pytest.raises(LimitsError, match="derisk_resume_pct < derisk_drawdown_pct"):
        validate_limits(limits(derisk_resume_pct=15, derisk_drawdown_pct=15))
    with pytest.raises(LimitsError, match="derisk_resume_pct < derisk_drawdown_pct"):
        validate_limits(limits(derisk_resume_pct=16, derisk_drawdown_pct=15))


def test_the_limits_file_carries_the_adr_0038_drawdown_numbers_and_exempts_the_cash_fund():
    """Round 18 (owner, 2026-12-17): the four drawdown numbers are keys in config/limits.yaml, equal to what
    the code carried as defaults, so nothing moves; BIL (ADR-0043, the fund that holds idle cash) is exempt
    from the 25% position cap as a us_equity order, and is refused above 100% like the other exempt funds."""
    assert {k: L[k] for k in governor.DRAWDOWN_KEYS} == governor.DRAWDOWN_DEFAULTS
    assert governor.drawdown_limits(L) == {"derisk_drawdown_pct": 15, "derisk_resume_pct": 10,
                                           "halt_drawdown_pct": 22, "derisk_exposure_factor": 0.5}
    eq = 2_000.0
    lim = limits(max_order_usd=10 * eq)
    assert "BIL" in L["index_etf_symbols"] and L["max_position_pct"] == 25
    assert check(order(symbol="BIL", asset_class="us_equity", qty=1_500), state(equity=eq, cash=eq), lim).allowed
    assert not check(order(symbol="BIL", asset_class="us_equity", qty=eq + 1), state(equity=eq, cash=eq), lim).allowed
    assert not check(order(symbol="SHV", asset_class="us_equity", qty=1_500), state(equity=eq, cash=eq), lim).allowed

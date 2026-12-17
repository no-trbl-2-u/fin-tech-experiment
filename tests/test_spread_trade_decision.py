"""Spec 43, chunk 43.5 (A5): the spread decision file, its path and the sizing by the three rooms. No network."""
import copy
import json
import sys
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import governor  # noqa: E402
from engine.options import parse_occ  # noqa: E402
from engine.spreadtrade import config as sc, decision as sd  # noqa: E402
from engine.spreadtrade.decision import DecisionError, DecisionMissing  # noqa: E402

CFG = sc.load()
NOW = datetime(2026, 12, 11, 15, 0, 0, tzinfo=timezone.utc)      # 10:00 New York, 2026-12-11
TODAY = date(2026, 12, 11)
GOOD = {"underlying": "SPY", "kind": "debit", "right": "call", "expiry": "2027-01-08", "long_strike": 717,
        "short_strike": 722.5, "limit_net": 2.0, "target_net": 4.0, "stop_net": 1.0, "exit_by": "2027-01-05",
        "reason": "trend up", "inputs": [{"kind": "chain", "ref": "SPY 2027-01-08", "time": "2026-12-11T14:59:00Z"},
                                          {"kind": "bars", "ref": "SPY daily", "time": "2026-12-11T14:59:30Z"}],
        "written_at": "2026-12-11T14:58:00Z"}
CASES = {   # (kind, right): strikes and prices that are valid
    ("debit", "call"): dict(long_strike=717, short_strike=722.5, limit_net=2.0, target_net=4.0, stop_net=1.0),
    ("debit", "put"): dict(long_strike=722.5, short_strike=717, limit_net=2.0, target_net=4.0, stop_net=1.0),
    ("credit", "call"): dict(long_strike=722.5, short_strike=717, limit_net=2.0, target_net=1.0, stop_net=4.0),
    ("credit", "put"): dict(long_strike=717, short_strike=722.5, limit_net=2.0, target_net=1.0, stop_net=4.0),
}


def good(**over):
    d = copy.deepcopy(GOOD)
    d.update(over)
    return d


def case(kind, right, **over):
    return good(**{**CASES[(kind, right)], **over, "kind": kind, "right": right})


def refused(obj, text, now=NOW):
    with pytest.raises(DecisionError) as e:
        sd.parse(obj, now, CFG)
    assert text in str(e.value), str(e.value)


@pytest.mark.parametrize("kind,right", list(CASES))
def test_both_kinds_both_rights_accepted(kind, right):
    d = sd.parse(case(kind, right), NOW, CFG)
    assert (d.kind, d.right) == (kind, right) and d.width == Decimal("5.5")
    assert d.key == governor.spread_key(d.order(1))


def test_valid_fields():
    d = sd.parse(GOOD, NOW, CFG)
    assert d.underlying == "SPY" and d.expiry == date(2027, 1, 8) and d.exit_by == date(2027, 1, 5)
    assert d.limit_net == Decimal("2.0") and d.long_strike == Decimal(717)
    assert d.key == "SPY|2027-01-08|call|717|722.5"
    assert d.record() == GOOD
    assert d.max_loss_per_contract == 200


def test_text_and_path_sources(tmp_path):
    text = json.dumps(GOOD)
    assert sd.parse(text, NOW, CFG).underlying == "SPY"
    p = tmp_path / "d.json"
    p.write_text(text)
    assert sd.parse(p, NOW, CFG).underlying == "SPY"
    assert sd.parse(str(p), NOW, CFG).underlying == "SPY"
    assert sd.load(p, NOW, CFG).key == sd.parse(GOOD, NOW, CFG).key
    with pytest.raises(DecisionMissing):
        sd.load(tmp_path / "none.json", NOW, CFG)
    big = tmp_path / "big.json"
    big.write_text(" " * (sd.MAX_FILE_BYTES + 1))
    with pytest.raises(DecisionError):
        sd.load(big, NOW, CFG)
    with pytest.raises(DecisionError) as e:
        sd.load(_write(tmp_path, "{not json"), NOW, CFG)
    assert e.value.text == "{not json"


def _write(tmp_path, text):
    p = tmp_path / "x.json"
    p.write_text(text)
    return p


def test_keys_exact():
    assert len(sd.KEYS) == 13
    for k in sd.KEYS:
        o = good()
        del o[k]
        refused(o, f"{k}: is missing")
    refused(good(extra=1), "extra: is not a key")
    refused([1], "must be one JSON object")


def test_duplicate_nan_infinity_refused():
    dup = json.dumps(GOOD)[:-1] + ', "kind": "credit"}'
    refused(dup, "given twice")
    refused(json.dumps(GOOD).replace("2.0", "NaN"), "not valid JSON")
    refused(json.dumps(GOOD).replace("4.0", "Infinity"), "not valid JSON")
    refused("{" + " " * (sd.MAX_FILE_BYTES + 1) + "}", "bytes")


@pytest.mark.parametrize("name", ["long_strike", "short_strike", "limit_net", "target_net", "stop_net"])
@pytest.mark.parametrize("bad", ["3", True, None, 0, -1, float("nan"), float("inf")])
def test_bad_numbers(name, bad):
    refused(good(**{name: bad}), f"{name}: must be a number above 0")


def test_decimals():
    refused(good(long_strike=717.1234), "long_strike")
    sd.parse(good(long_strike=717.125, short_strike=722.5), NOW, CFG)
    refused(good(limit_net=2.001), "limit_net")
    refused(good(stop_net=0.995), "stop_net")


def test_wrong_types():
    for k, v in (("underlying", 5), ("kind", 1), ("right", None), ("expiry", 20270108), ("exit_by", [1]),
                 ("reason", 3), ("inputs", "x"), ("written_at", 5)):
        with pytest.raises(DecisionError):
            sd.parse(good(**{k: v}), NOW, CFG)


def test_underlying_kind_right():
    for u in ("spy", "TOOLONG", "", "BRK.B", "S1"):
        refused(good(underlying=u), "underlying")
    refused(good(kind="straddle"), "kind: must be debit or credit")
    refused(good(right="both"), "right: must be call or put")


def test_kind_matches_strikes():
    for (kind, right), c in CASES.items():
        swapped = dict(c, long_strike=c["short_strike"], short_strike=c["long_strike"])
        refused(good(kind=kind, right=right, **swapped), "kind: a")
    refused(good(short_strike=717), "must differ")


def test_price_order_debit():
    refused(good(stop_net=2.0), "stop_net must be below limit_net")
    refused(good(stop_net=3.0), "stop_net must be below limit_net")
    refused(good(target_net=2.0), "limit_net must be below target_net")
    refused(good(target_net=5.51), "at most the width")
    sd.parse(good(target_net=5.5), NOW, CFG)
    refused(good(limit_net=5.5, target_net=5.5), "limit_net must be below target_net")


def test_price_order_credit():
    c = lambda **o: case("credit", "call", **o)       # noqa: E731
    refused(c(target_net=2.0), "target_net must be below limit_net")
    refused(c(stop_net=2.0), "limit_net must be below stop_net")
    refused(c(stop_net=5.51), "at most the width")
    sd.parse(c(stop_net=5.5), NOW, CFG)
    refused(c(limit_net=5.5, stop_net=5.5), "limit_net must be below stop_net")


def test_expiry_window_edges():
    lo, hi = CFG.expiry_min_days, CFG.expiry_max_days
    from datetime import timedelta
    for days, ok in ((lo - 1, False), (lo, True), (hi, True), (hi + 1, False), (0, False), (-3, False)):
        e = (TODAY + timedelta(days=days)).isoformat()
        o = good(expiry=e, exit_by=TODAY.isoformat())
        if ok:
            sd.parse(o, NOW, CFG)
        else:
            refused(o, "expiry: must be")
    refused(good(expiry="2027-02-30"), "not a real date")
    refused(good(expiry="2027-1-8"), "YYYY-MM-DD")


def test_expiry_uses_new_york_date():
    # 02:00 UTC on the 12th is still the 11th in New York.
    now = datetime(2026, 12, 12, 2, 0, 0, tzinfo=timezone.utc)
    lo = date(2026, 12, 11).toordinal() + CFG.expiry_min_days
    e = date.fromordinal(lo).isoformat()
    sd.parse(good(expiry=e, exit_by="2026-12-11", written_at="2026-12-12T01:59:00Z",
                  inputs=[{"kind": "bars", "ref": "x", "time": "2026-12-12T01:59:00Z"}]), now, CFG)
    e2 = date.fromordinal(lo - 1).isoformat()
    refused(good(expiry=e2, exit_by="2026-12-11", written_at="2026-12-12T01:59:00Z",
                 inputs=[{"kind": "bars", "ref": "x", "time": "2026-12-12T01:59:00Z"}]), "expiry: must be", now)


def test_exit_by_window():
    sd.parse(good(exit_by="2026-12-11"), NOW, CFG)                    # today
    sd.parse(good(exit_by="2027-01-07"), NOW, CFG)                    # the day before the expiry
    refused(good(exit_by="2026-12-10"), "exit_by: must be today or later")
    refused(good(exit_by="2027-01-08"), "exit_by: must be before the expiry")
    refused(good(exit_by="2027-01-09"), "exit_by: must be before the expiry")
    refused(good(exit_by="soon"), "exit_by: must be a date")


def test_reason_inputs_written_at():
    refused(good(reason=" "), "reason")
    refused(good(reason="x" * (sd.REASON_MAX_CHARS + 1)), "reason")
    refused(good(reason="a\x00b"), "control")
    refused(good(inputs=[]), "inputs")
    refused(good(inputs=[{"kind": "news", "ref": "x", "time": "2026-12-11T14:00:00Z"}]), "inputs[0].kind")
    refused(good(inputs=[{"kind": "filing", "ref": "x", "time": "2026-12-11T14:00:00Z"}]), "inputs[0].kind")
    for k in sd.INPUT_KINDS:
        sd.parse(good(inputs=[{"kind": k, "ref": "x", "time": "2026-12-11T14:00:00Z"}]), NOW, CFG)
    refused(good(inputs=[{"kind": "bars", "ref": "x"}]), "exactly kind, ref and time")
    refused(good(inputs=[{"kind": "bars", "ref": "x", "time": "2026-12-11T16:00:00Z"}]), "in the future")
    refused(good(inputs=[{"kind": "bars", "ref": "x", "time": "2026-12-11T14:00:00"}]), "zone")
    refused(good(written_at="2026-12-11T14:54:59Z"), "too old")
    sd.parse(good(written_at="2026-12-11T14:55:00Z"), NOW, CFG)
    refused(good(written_at="2026-12-11T15:00:11Z"), "in the future")
    sd.parse(good(written_at="2026-12-11T15:00:10Z"), NOW, CFG)
    refused(good(written_at="2026-12-11T14:58:00"), "zone")


def test_every_problem_is_named():
    with pytest.raises(DecisionError) as e:
        sd.parse(good(kind="x", right="y", long_strike=-1), NOW, CFG)
    assert len(e.value.problems) >= 3


def test_decision_path():
    p = sd.decision_path(date(2026, 12, 11), 2, "SPY", root="/r")
    assert p == Path("/r/2026-12-11-2-SPY.json")
    assert sd.decision_path(date(2026, 12, 11), 1, "QQQ").parts[-4:-1] == ("data", "spreadtrade", "decisions")
    for n, u in ((0, "SPY"), (True, "SPY"), (1, "spy"), (1, "TOOLONG"), (1, "../X")):
        with pytest.raises(ValueError):
            sd.decision_path(date(2026, 12, 11), n, u)


@pytest.mark.parametrize("kind,right", list(CASES))
def test_occ_symbols_round_trip(kind, right):
    d = sd.parse(case(kind, right), NOW, CFG)
    for sym, strike in ((d.long_symbol, d.long_strike), (d.short_symbol, d.short_strike)):
        c = parse_occ(sym)
        assert c.root == "SPY" and c.expiry == d.expiry and c.right == right[0].upper()
        assert c.strike == float(strike)
    assert d.long_symbol == f"SPY270108{right[0].upper()}00" + ("717000" if d.long_strike == 717 else "722500")


def test_occ_symbol_fractional_strike():
    d = sd.parse(good(long_strike=12.125, short_strike=17.5, limit_net=2.0, target_net=4.0, stop_net=1.0,
                      underlying="F"), NOW, CFG)
    assert d.long_symbol == "F270108C00012125" and parse_occ(d.long_symbol).strike == 12.125


def test_max_loss_per_contract():
    assert sd.parse(case("debit", "call"), NOW, CFG).max_loss_per_contract == 200
    assert sd.parse(case("credit", "put"), NOW, CFG).max_loss_per_contract == Decimal("350.0")


def test_order_dict_shape():
    d = sd.parse(GOOD, NOW, CFG)
    o = d.order(3)
    assert o == {"kind": "spread", "intent": "open", "underlying": "SPY", "expiry": "2027-01-08", "right": "call",
                 "long_symbol": "SPY270108C00717000", "short_symbol": "SPY270108C00722500", "long_strike": 717.0,
                 "short_strike": 722.5, "qty": 3, "net_side": "debit", "net_price": 2.0, "order_type": "limit"}
    assert d.order(1, "close")["intent"] == "close"


# ---- sizing -----------------------------------------------------------------------------------------------------

def dec(kind="debit", limit=2.0):
    c = dict(CASES[(kind, "call")])
    if kind == "debit":
        c.update(limit_net=limit, target_net=5.0, stop_net=0.5)
    else:
        c.update(limit_net=limit, target_net=0.5, stop_net=5.0)
    return sd.parse(good(kind=kind, right="call", **c), NOW, CFG)


def test_size_each_room_boundary():
    d = dec()                                   # $200 a contract; rooms: 5% and 75% of equity, free cash
    # max-loss room: 5% of 8000 = 400 -> 2 contracts exactly; one cent less -> 1
    assert sd.size_spread(d, 8000, 0, 1e9, CFG) == 2
    assert sd.size_spread(d, 7999.99, 0, 1e9, CFG) == 1
    assert sd.size_spread(d, 4000, 0, 1e9, CFG) == 1      # exactly one
    assert sd.size_spread(d, 3999.99, 0, 1e9, CFG) == 0
    # open-risk room: 75% of 10000 = 7500, less 7100 open = 400 -> 2; one cent more open -> 1
    big = 1_000_000
    assert sd.size_spread(d, big, 0.75 * big - 400, 1e9, CFG) == 2
    assert sd.size_spread(d, big, 0.75 * big - 399.99, 1e9, CFG) == 1
    assert sd.size_spread(d, big, 0.75 * big - 200, 1e9, CFG) == 1
    assert sd.size_spread(d, big, 0.75 * big - 199.99, 1e9, CFG) == 0
    assert sd.size_spread(d, big, 0.75 * big + 5, 1e9, CFG) == 0
    # free cash, with equity large enough that the other rooms do not bind
    assert sd.size_spread(d, big, 0, 600, CFG) == 3
    assert sd.size_spread(d, big, 0, 599.99, CFG) == 2
    assert sd.size_spread(d, big, 0, 200, CFG) == 1
    assert sd.size_spread(d, big, 0, 199.99, CFG) == 0
    assert sd.size_spread(d, big, 0, -5, CFG) == 0


def test_size_credit_uses_width_less_limit():
    d = dec("credit", 2.0)                      # width 5.5 -> $350 a contract
    assert d.max_loss_per_contract == 350
    assert sd.size_spread(d, 7000, 0, 1e9, CFG) == 1
    assert sd.size_spread(d, 6999.99, 0, 1e9, CFG) == 0
    assert sd.size_spread(d, 14000, 0, 1e9, CFG) == 2


def test_size_derisk_factor():
    d = dec()
    assert sd.size_spread(d, 8000, 0, 1e9, CFG, derisk_factor=0.5) == 1
    assert sd.size_spread(d, 7999.99, 0, 1e9, CFG, derisk_factor=0.5) == 0
    assert sd.size_spread(d, 16000, 0, 1e9, CFG, derisk_factor=0.5) == 2
    assert sd.size_spread(d, 8000, 0, 1e9, CFG, derisk_factor=1.0) == 2


def test_size_zero_and_bad_inputs():
    d = dec()
    assert sd.size_spread(d, 0, 0, 1e9, CFG) == 0
    assert sd.size_spread(d, -10, 0, 1e9, CFG) == 0
    assert sd.size_spread(d, 8000, 0, 0, CFG) == 0
    assert sd.size_spread(d, 8000, 0, 1e9, CFG, derisk_factor=0) == 0
    assert isinstance(sd.size_spread(d, 8000, 0, 1e9, CFG), int)


def test_size_uses_the_configured_numbers():
    import dataclasses
    cfg2 = dataclasses.replace(CFG, spread_max_loss_pct=10.0)
    assert sd.size_spread(dec(), 8000, 0, 1e9, cfg2) == 4


# ---- sizing against the governor --------------------------------------------------------------------------------

LIMITS = {**governor.load_limits(str(ROOT / "config" / "limits.yaml")),
          "spread_max_loss_pct": CFG.spread_max_loss_pct, "spread_open_risk_pct": CFG.spread_open_risk_pct}


def _state(equity, open_risk, free_cash):
    return dict(equity=equity, cash=equity, positions={}, cumulative_loss_usd=0, today_loss_usd=0, orders_today=0,
                free_cash=free_cash, open_spread_risk_usd=open_risk, spreads={})


def _grid():
    for kind, right in CASES:
        for limit in (0.5, 1.25, 2.0, 3.35):
            for equity in (2000.0, 3500.55, 8000.0, 20000.0, 123456.78):
                for open_frac in (0.0, 0.5, 0.74):
                    for cash_frac in (0.01, 0.05, 0.3, 1.0):
                        yield kind, right, limit, equity, open_frac, cash_frac


def test_size_matches_the_governor():
    checked = 0
    for kind, right, limit, equity, open_frac, cash_frac in _grid():
        c = dict(CASES[(kind, right)])
        c["limit_net"] = limit
        if kind == "debit":
            c.update(target_net=5.0, stop_net=0.25)
        else:
            c.update(target_net=0.25, stop_net=5.0)
        d = sd.parse(good(kind=kind, right=right, **c), NOW, CFG)
        open_risk = round(equity * 0.75 * open_frac, 2)
        free = round(equity * cash_frac, 2)
        q = sd.size_spread(d, equity, open_risk, free, CFG)
        if q < 1:
            assert not governor.check_spread(d.order(1), _state(equity, open_risk, free), LIMITS).allowed
            continue
        ok = governor.check_spread(d.order(q), _state(equity, open_risk, free), LIMITS)
        assert ok.allowed, (kind, right, limit, equity, open_risk, free, q, ok.reasons)
        over = governor.check_spread(d.order(q + 1), _state(equity, open_risk, free), LIMITS)
        assert not over.allowed and any("spread:" in r for r in over.reasons), (q, over.reasons)
        checked += 1
    assert checked > 100


def test_size_matches_the_governor_under_derisk():
    f = governor.drawdown_limits(LIMITS)["derisk_exposure_factor"]
    for equity in (3000.0, 8000.0, 20000.0):
        d = dec()
        q = sd.size_spread(d, equity, 0, 1e9, CFG, derisk_factor=f)
        st = {**_state(equity, 0.0, 1e9), "derisk": True}
        if q >= 1:
            assert governor.check_spread(d.order(q), st, LIMITS).allowed
        assert not governor.check_spread(d.order(q + 1), st, LIMITS).allowed


def test_no_other_pot_imported():
    src = (ROOT / "engine" / "spreadtrade" / "decision.py").read_text()
    assert "cryptotrade" not in src and "daytrade" not in src

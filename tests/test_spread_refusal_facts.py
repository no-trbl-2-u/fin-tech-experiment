"""Spec 42, chunk 42.?osp-refusal-facts (A?osp-refusal-facts): a refusal written by scripts/spread_order.py carries
`facts` (what each numeric check measured, against the limit it read from config/options_spread.yaml) and
`order_size`. Reasons, codes and the order path are as before. Fake client, clock and data: nothing is sent."""
import ast
import sys
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import spread_order as cli  # noqa: E402
from engine import governor  # noqa: E402
from engine.spreadtrade import decision as dec  # noqa: E402
from ledger_fields import drop_added_fields  # noqa: E402
from test_spread_order import (CFG, SPY_KEY, World, _blocked, _day_stop, _halt, _low_oi, _moved, _oob, _stale,  # noqa: E402
                               _wide, clock, occ, open_filled, w)  # noqa: E402,F401

FACT_KEYS = {"code", "rule", "limit_key", "limit", "cap", "measured", "unit"}
UNITS = {"usd", "pct", "count", "shares", "coins"}
ZERO = {"limit_net": 4.5, "target_net": 4.8, "stop_net": 4.0}


def refuse(w, setup=None, **over):
    if setup:
        setup(w)
    out, code = w.run("open", "--decision", w.decision(**over))
    assert code == 1 and out["outcome"] == "refused"
    return w.payloads("refusal")[-1]


def facts_of(ref, code):
    return [f for f in ref["facts"] if f["code"] == code]


def well_formed(ref):
    assert ref["facts"]
    for f in ref["facts"]:
        assert set(f) == FACT_KEYS and f["unit"] in UNITS and isinstance(f["rule"], str)


def test_zero_qty_says_which_room_was_too_small(w):
    ref = refuse(w, None, **ZERO)
    well_formed(ref)
    (f,) = [f for f in facts_of(ref, "zero_qty") if f["limit_key"] == "spread_max_loss_pct"]
    assert f["limit"] == CFG.spread_max_loss_pct and f["cap"] == pytest.approx(2000 * CFG.spread_max_loss_pct / 100)
    assert f["measured"] == pytest.approx(450.0) and f["unit"] == "usd"
    assert ref["order_size"] == {"symbol": SPY_KEY, "side": "open", "qty": 0, "est_price": 4.5, "notional_usd": 0.0}
    assert ref["codes"] == ["zero_qty"] and ref["reasons"][0].startswith("zero_qty: ")


def test_zero_qty_rooms_with_open_risk_free_cash_and_derisk():
    dd = NS(max_loss_per_contract=Decimal(80))
    st = NS(equity=Decimal(200), open_spread_risk_usd=Decimal(5), free_cash=Decimal(50), derisk=True)
    facts = cli._zero_qty_facts(dd, st, CFG, Decimal("0.5"))
    by = {f["limit_key"]: f for f in facts}
    assert set(by) == {"spread_max_loss_pct", "spread_open_risk_pct", None}
    assert by["spread_max_loss_pct"]["cap"] == pytest.approx(200 * CFG.spread_max_loss_pct / 100 * 0.5)
    assert by["spread_open_risk_pct"]["cap"] == pytest.approx(200 * CFG.spread_open_risk_pct / 100 * 0.5 - 5)
    assert by[None]["cap"] == 50.0 and by[None]["limit"] is None and all(f["measured"] == 80.0 for f in facts)
    big = NS(equity=Decimal(100000), open_spread_risk_usd=Decimal(0), free_cash=Decimal(100000), derisk=False)
    assert cli._zero_qty_facts(dd, big, CFG, Decimal(1)) == []              # a room that fits has no fact


def test_the_day_loss_latch_carries_its_limit_and_the_loss(w):
    ref = refuse(w, _day_stop)
    well_formed(ref)
    (f,) = facts_of(ref, "latch")
    assert f["limit_key"] == "daily_loss_stop_pct" and f["limit"] == CFG.daily_loss_stop_pct and f["unit"] == "usd"
    assert f["cap"] == pytest.approx(float(w.state().equity) * CFG.daily_loss_stop_pct / 100) \
        and f["measured"] > 0
    assert ref["order_size"]["side"] == "open" and ref["order_size"]["symbol"] == SPY_KEY


def test_the_halt_latch_has_no_number(w):
    ref = refuse(w, _halt)
    (f,) = facts_of(ref, "latch")
    assert (f["limit_key"], f["limit"], f["cap"], f["measured"], f["unit"]) == (None, None, None, None, "count")


def test_price_moved_has_the_ceiling_and_the_net_mid(w):
    ref = refuse(w, _moved)
    well_formed(ref)
    (f,) = facts_of(ref, "price_moved")
    assert f["limit_key"] == "max_price_move_frac" and f["limit"] == CFG.max_price_move_frac and f["unit"] == "usd"
    assert f["cap"] == pytest.approx(0.8 + CFG.max_price_move_frac * 5) and f["measured"] > f["cap"]


def test_quote_stale_has_the_age_and_the_limit(w):
    ref = refuse(w, _stale)
    (f,) = facts_of(ref, "quote_stale")
    assert f["limit_key"] == "max_quote_age_s" and f["limit"] == CFG.max_quote_age_s == f["cap"]
    assert f["measured"] == pytest.approx(120.0) and f["unit"] == "count"


def test_leg_too_wide_has_the_allowed_width_and_the_width(w):
    ref = refuse(w, _wide)
    (f,) = facts_of(ref, "leg_too_wide")
    assert f["limit_key"] == "max_leg_width_frac" and f["limit"] == CFG.max_leg_width_frac and f["unit"] == "usd"
    assert f["measured"] == pytest.approx(1.0) and f["cap"] == pytest.approx(max(CFG.max_leg_width_frac * 2.0,
                                                                                CFG.max_leg_width_usd))


def test_open_interest_low_has_the_floor_and_the_reading(w):
    ref = refuse(w, _low_oi)
    fs = facts_of(ref, "open_interest_low")
    assert len(fs) == 2 and all(f["limit_key"] == "min_open_interest" and f["limit"] == CFG.min_open_interest
                                and f["cap"] == CFG.min_open_interest and f["measured"] == 100 for f in fs)


def test_net_out_of_bounds_has_the_width_and_the_net_mid(w):
    ref = refuse(w, _oob)
    (f,) = facts_of(ref, "net_out_of_bounds")
    assert f["limit_key"] is None and f["cap"] == 5.0 and f["unit"] == "usd" and f["measured"] <= 0.0 + 1e-9


def _xyz(w, bars):
    exp = date(2027, 1, 15)
    w.set_quotes(occ("XYZ", exp, "call", 717), "1.98", "2.02")
    w.set_quotes(occ("XYZ", exp, "call", 722), "1.18", "1.22")
    w.bars = bars


def test_the_stock_floor_facts(w):
    ref = refuse(w, lambda w: _xyz(w, [{"close": 5, "volume": 1000}] * 20), underlying="XYZ")
    well_formed(ref)
    (p,) = facts_of(ref, "stock_price_low")
    assert p["limit_key"] == "min_stock_price" and p["limit"] == CFG.min_stock_price and p["measured"] == 5.0
    (v,) = facts_of(ref, "stock_volume_low")
    assert v["limit_key"] == "min_stock_dollar_volume" and v["limit"] == CFG.min_stock_dollar_volume
    assert v["measured"] == 5000.0 and v["unit"] == "usd"


def test_the_floor_measures_agree_with_the_floor_reasons():
    import statistics
    from engine.spreadtrade import quotes as q
    bars = [{"close": 100 + i, "volume": 10_000_000 * (i + 1)} for i in range(25)]
    m = cli._floor_measures(bars)
    last = bars[-20:]
    assert m["last_close"] == 124.0 and m["median_dollar_volume"] == float(
        statistics.median(Decimal(b["close"]) * b["volume"] for b in last))
    assert q.stock_floor_reasons(CFG, "XYZ", bars) == []


def test_the_governor_facts_are_carried_with_the_order_size(w):
    ref = refuse(w, _blocked)
    assert "governor" in ref["codes"]
    assert ref["facts"] and {f["code"] for f in ref["facts"]} == {"blocked_symbol"}
    assert ref["order_size"]["symbol"] == SPY_KEY and ref["order_size"]["side"] == "open"


def test_a_close_refused_by_the_governor_carries_its_facts(w, monkeypatch):
    key = open_filled(w)
    fact = {"code": "blocked_symbol", "rule": "r", "limit_key": "blocked_symbols", "limit": None, "cap": None,
            "measured": None, "unit": "count"}
    monkeypatch.setattr(cli.governor, "check_spread", lambda *a, **k: governor.Decision(False, ["x"], (fact,)))
    out, code = w.run("close", "--unit", key, "--limit-net", "1.00")
    ref = w.payloads("refusal")[-1]
    assert code == 1 and out["codes"] == ["governor"] and ref["facts"] == [fact]
    assert ref["order_size"] == {"symbol": key, "side": "close", "qty": 1, "est_price": 1.0, "notional_usd": 80.0}
    assert len(w.client.submitted) == 1                                    # only the open was sent


@pytest.mark.parametrize("setup,over", [
    (lambda w: setattr(w, "market_info", {"is_open": False, "market_day": True, "date": "2026-12-17"}), {}),
    (lambda w: w.seed(), {}), (None, {"extra": 1}),
    (lambda w: w.drop_quote(occ("SPY", date(2027, 1, 15), "call", 722)), {})], ids=["market", "held", "decision", "quote"])
def test_a_refusal_with_no_number_carries_neither_field(w, setup, over):
    ref = refuse(w, setup, **over)
    assert "facts" not in ref and "order_size" not in ref


def test_no_number_is_typed_in_the_fact_builders():
    tree = ast.parse((ROOT / "scripts" / "spread_order.py").read_text())
    names = {"_fact", "_zero_qty_facts", "_leg_facts", "_net_facts", "_floor_facts", "_floor_measures", "_latch_facts"}
    seen = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name in names:
            seen.add(node.name)
            for c in ast.walk(node):
                if isinstance(c, ast.Constant) and isinstance(c.value, (int, float)) and not isinstance(c.value, bool):
                    assert c.value in (0, 1, 100), (node.name, c.value)
    assert seen == names


def _run(tmp_path, clock_, name, plain):
    seq = iter(range(1, 200))
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(cli.uuid, "uuid4", lambda: uuid.UUID(int=next(seq)))
        if plain:                                          # the writer as it was: reasons without facts
            orig = cli.Reasons.add
            mp.setattr(cli.Reasons, "add", lambda self, c, m, fact=None: orig(self, c, m))
            mp.setattr(cli, "_zero_qty_facts", lambda *a, **k: [])
            mp.setattr(cli, "_close_why", lambda *a, **k: None)
            mp.setattr(cli.Reasons, "governor", lambda self, v: [self.add("governor", x) for x in v.reasons] and None)
        clock_.t = datetime(2026, 12, 17, 15, 30, tzinfo=timezone.utc)
        (tmp_path / name).mkdir()
        w = World(tmp_path / name, clock_)
        w.run("open", "--decision", w.decision("z.json", **ZERO))             # zero_qty, shadow
        _stale(w)
        w.run("open", "--decision", w.decision("s.json"))                     # a stale quote
        w.set_quotes(occ("SPY", date(2027, 1, 15), "call", 717), "1.98", "2.02")
        w.client.fills = [("2.00", "1.20")]
        w.run("open", "--decision", w.decision("o.json"))                     # filled
        w.client.fills = [("1.50", "0.50")]
        w.run("close", "--unit", SPY_KEY, "--limit-net", "1.00")
        _blocked(w)
        w.run("open", "--decision", w.decision("g.json"))                     # a governor refusal
    return w


def test_the_order_path_is_byte_equal_with_and_without_the_facts(tmp_path, clock):
    before = _run(tmp_path, clock, "a", plain=True)
    after = _run(tmp_path, clock, "b", plain=False)
    assert before.client.submitted == after.client.submitted and len(after.client.submitted) == 2
    strip = lambda recs: [{k: v for k, v in r.items() if k not in ("hash", "prev_hash")} for r in recs]  # noqa: E731
    assert strip(drop_added_fields(after.records())) == strip(before.records())
    assert any("facts" in p for p in after.payloads("refusal")) and not any("facts" in p for p in before.payloads("refusal"))
    assert [p["codes"] for p in after.payloads("refusal")] == [p["codes"] for p in before.payloads("refusal")]

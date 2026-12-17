"""Spec 37, chunk 37.4 (A4): the crypto decision file, its path and the sizing. No network."""
import copy
import json
import sys
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine.cryptotrade import coins, config as cc, decision as cd  # noqa: E402
from engine.cryptotrade.decision import DecisionError, DecisionMissing  # noqa: E402
from engine.daytrade import decision as stock  # noqa: E402

CFG = cc.load()
NOW = datetime(2026, 12, 11, 14, 0, 0, tzinfo=timezone.utc)
BTC = coins.CoinSpec(Decimal("0.0001"), Decimal("0.0001"), Decimal("1"))
GOOD = {"symbol": "BTC/USD", "entry": 100000.5, "stop": 99000.25, "target": 103000, "reason": "range break",
        "inputs": [{"kind": "orderbook", "ref": "BTC/USD book", "time": "2026-12-11T13:59:00Z"},
                   {"kind": "trade", "ref": "BTC/USD last", "time": "2026-12-11T13:59:30Z"}],
        "written_at": "2026-12-11T13:58:00Z"}


def good(**over):
    d = copy.deepcopy(GOOD)
    d.update(over)
    return d


def refused(obj, text):
    with pytest.raises(DecisionError) as e:
        cd.parse(obj, NOW)
    assert text in str(e.value), str(e.value)


def test_shared_numbers_match_the_stock_module():
    assert cd.KEYS == stock.KEYS and cd.INPUT_KEYS == stock.INPUT_KEYS
    assert set(cd.INPUT_KINDS) == (set(stock.INPUT_KINDS) - {"filing"}) | {"trade", "orderbook"}
    for n in ("MAX_AGE_SECONDS", "FUTURE_SKEW_SECONDS", "REASON_MAX_CHARS", "MAX_INPUTS", "MAX_REF_CHARS",
              "MAX_FILE_BYTES"):
        assert getattr(cd, n) == getattr(stock, n), n


def test_valid():
    d = cd.parse(GOOD, NOW)
    assert d.symbol == "BTC/USD" and d.coin == "BTC"
    assert (d.entry, d.stop, d.target) == (Decimal("100000.5"), Decimal("99000.25"), Decimal(103000))
    assert d.record() == GOOD


def test_small_coin_prices_allowed_and_eleven_places_refused():
    d = cd.parse(good(symbol="PEPE/USD", entry=0.00001234, stop=0.00001, target=0.00002), NOW)
    assert d.entry == Decimal("0.00001234")
    refused(good(entry=0.00001234567891, stop=0.00001, target=0.00002), "entry: must have at most 10 decimal")


@pytest.mark.parametrize("sym", ["BTC", "btc/USD", "BTC/USDT", "BTCUSD", "TOOLONGCOIN1/USD", "/USD", "BT C/USD", 5])
def test_bad_symbol(sym):
    refused(good(symbol=sym), "symbol:")


@pytest.mark.parametrize("name,val", [("entry", "5"), ("entry", True), ("entry", 0), ("stop", -1), ("target", None)])
def test_bad_price(name, val):
    refused(good(**{name: val}), f"{name}: must be a number above 0")


def test_level_order():
    refused(good(stop=100000.5), "the stop must be below the entry")
    refused(good(target=100000.5), "the target must be above the entry")


def test_keys():
    o = good()
    del o["reason"]
    refused(o, "reason: is missing")
    refused(good(extra=1), "extra: is not a key")


def test_reason_and_inputs():
    refused(good(reason="  "), "reason:")
    refused(good(inputs=[]), "inputs:")
    refused(good(inputs=[{"kind": "filing", "ref": "x", "time": "2026-12-11T13:59:00Z"}]), "inputs[0].kind")
    refused(good(inputs=[{"kind": "bars", "ref": "x", "time": "2026-12-11T14:30:00Z"}]), "is in the future")
    refused(good(inputs=[{"kind": "bars", "ref": "x"}]), "exactly kind, ref and time")
    assert set(cd.INPUT_KINDS) == {"bars", "quote", "news", "scan", "clock", "trade", "orderbook"}


def test_freshness():
    refused(good(written_at="2026-12-11T13:54:00Z"), "too old")
    refused(good(written_at="2026-12-11T14:05:00Z"), "in the future")
    refused(good(written_at="2026-12-11T13:58:00"), "must carry a zone")
    cd.parse(good(written_at="2026-12-11T13:55:00Z"), NOW)      # exactly 300 s


def test_path_helper():
    assert cd.decision_path(date(2026, 12, 11), 2, "BTC", root="/x") == Path("/x/2026-12-11-2-BTC.json")
    assert str(cd.decision_path(date(2026, 12, 11), 1, "BTC")).endswith("data/cryptotrade/decisions/2026-12-11-1-BTC.json")
    for n, c in ((0, "BTC"), (1, "btc"), (1, "BTC/USD"), (True, "BTC")):
        with pytest.raises(ValueError):
            cd.decision_path(date(2026, 12, 11), n, c)


def test_load(tmp_path):
    p = tmp_path / "d.json"
    p.write_text(json.dumps(GOOD))
    assert cd.load(p, NOW).coin == "BTC"
    with pytest.raises(DecisionMissing):
        cd.load(tmp_path / "none.json", NOW)
    p.write_text('{"symbol": "BTC/USD", "symbol": "ETH/USD"}')
    with pytest.raises(DecisionError, match="given twice"):
        cd.load(p, NOW)
    p.write_text(json.dumps(GOOD).replace("100000.5", "NaN"))
    with pytest.raises(DecisionError, match="not valid JSON"):
        cd.load(p, NOW)
    p.write_text(" " * (64 * 1024 + 1))
    with pytest.raises(DecisionError, match="over"):
        cd.load(p, NOW)
    bad = good(symbol="BTC")
    p.write_text(json.dumps(bad))
    with pytest.raises(DecisionError) as e:
        cd.load(p, NOW)
    assert e.value.obj == bad


# ---- sizing: pot $2,000: risk $10, cap $500 ------------------------------------------------------------------

def test_sized_by_risk():
    # $10 / $2,000 distance = 0.005 ($300 position, under the $500 cap)
    assert cd.size_order(60000, 58000, 2000, 2000, CFG, BTC) == (Decimal("0.005"), "risk")


def test_sized_by_position_cap():
    # risk would be 0.2 BTC ($12,000); cap $500 / 60,000 = 0.008333..., floored to 0.0083
    assert cd.size_order(60000, 59950, 2000, 2000, CFG, BTC) == (Decimal("0.0083"), "position_cap")


def test_sized_by_cash():
    # cash $300 / 60,000 = 0.005
    assert cd.size_order(60000, 59950, 2000, 300, CFG, BTC) == (Decimal("0.005"), "cash")


def test_sized_by_order_cap():
    cfg = type("C", (), {"risk_usd": lambda s, e: e, "max_position_usd": lambda s, e: e * 10,
                         "min_order_notional_usd": 10.0, "quantity_decimals": 9})()
    qty, why = cd.size_order(1000, 999, 1_000_000, 1_000_000, cfg, BTC)
    assert (qty, why) == (Decimal(200), "order_cap") and qty * 1000 == 200000


def test_increment_and_decimals_flooring():
    spec = coins.CoinSpec(Decimal("0.01"), Decimal("0.01"), Decimal("0.0001"))
    # risk 10 / 0.7 = 14.2857 -> 14.28 (cap 500/20 = 25)
    assert cd.size_order(20, 19.3, 2000, 2000, CFG, spec) == (Decimal("14.28"), "risk")
    fine = coins.CoinSpec(Decimal("1E-9"), Decimal("1E-12"), Decimal("1E-8"))
    qty, _ = cd.size_order(3, 2.9, 2000, 2000, CFG, fine)
    assert qty.as_tuple().exponent >= -9 and qty <= Decimal(100)


def test_float_noise_floors_not_rounds_up():
    qty, why = cd.size_order(3, 2.9, 2000, 2000, CFG, coins.CoinSpec(Decimal("0.0001"), Decimal("0.0001"), Decimal("0.01")))
    assert qty <= Decimal(100) and qty * 3 <= 1000


def test_refusals():
    assert cd.size_order(60000, 60000, 2000, 2000, CFG, BTC) == (Decimal(0), "bad_levels")
    assert cd.size_order(60000, 59500, 2000, 0, CFG, BTC) == (Decimal(0), "zero_qty")
    big = coins.CoinSpec(Decimal("0.05"), Decimal("0.0001"), Decimal(1))
    assert cd.size_order(60000, 59500, 2000, 2000, CFG, big) == (Decimal(0), "below_min_order_size")
    # $5 of cash buys 0.0000833 BTC -> floors to 0.0000, zero; with a finer coin the notional floor refuses
    fine = coins.CoinSpec(Decimal("0.000001"), Decimal("0.000001"), Decimal(1))
    assert cd.size_order(60000, 59500, 2000, 5, CFG, fine) == (Decimal(0), "below_min_notional")
    assert cd.size_order(60000, 59500, 2000, 5, CFG, BTC) == (Decimal(0), "zero_qty")

"""Spec 37, chunk 37.4 (A4): the coin list from Alpaca's assets, and the price floor. No network."""
import sys
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine.cryptotrade import coins, config as cc  # noqa: E402

CFG = cc.load()


def rec(sym, **over):
    d = {"symbol": sym, "asset_class": "crypto", "status": "active", "tradable": True,
         "min_order_size": "0.0001", "min_trade_increment": "0.0001", "price_increment": "1"}
    d.update(over)
    return d


def test_keeps_usd_coins_with_decimal_specs():
    got = coins.coins_from_assets([rec("BTC/USD"), rec("ETH/USD", min_order_size="0.001", price_increment="0.1")], CFG)
    assert list(got) == ["BTC/USD", "ETH/USD"]
    assert got["BTC/USD"] == coins.CoinSpec(Decimal("0.0001"), Decimal("0.0001"), Decimal("1"))
    assert got["ETH/USD"].min_order_size == Decimal("0.001") and got["ETH/USD"].price_increment == Decimal("0.1")


def test_stablecoins_dropped():
    got = coins.coins_from_assets([rec(f"{s}/USD") for s in CFG.stablecoins] + [rec("SOL/USD")], CFG)
    assert list(got) == ["SOL/USD"]


@pytest.mark.parametrize("over", [{"status": "inactive"}, {"tradable": False}, {"asset_class": "us_equity"},
                                  {"min_order_size": None}, {"min_trade_increment": "0"}, {"price_increment": "x"}])
def test_unusable_records_dropped(over):
    assert coins.coins_from_assets([rec("BTC/USD", **over)], CFG) == {}


@pytest.mark.parametrize("sym", ["BTC/USDT", "ETH/BTC", "BTC", "btc/USD", "BTCUSD", "TOOLONGCOIN1/USD"])
def test_non_usd_symbols_dropped(sym):
    assert coins.coins_from_assets([rec(sym)], CFG) == {}


def test_accepts_objects_and_enums():
    class E:
        def __init__(self, v):
            self.value = v
    a = SimpleNamespace(symbol="BTC/USD", asset_class=E("crypto"), status=E("active"), tradable=True,
                        min_order_size=0.0001, min_trade_increment=0.0001, price_increment=1.0)
    got = coins.coins_from_assets([a], CFG)
    assert got["BTC/USD"].min_order_size == Decimal("0.0001")


def test_fetch_coins_only_reads_the_asset_list():
    class Fake:
        calls = []

        def get_all_assets(self, req):
            self.calls.append(req)
            return [rec("BTC/USD"), rec("USDT/USD")]

        def __getattr__(self, name):
            raise AssertionError(f"{name} must not be called")
    c = Fake()
    assert list(coins.fetch_coins(c, CFG, request_builder=lambda: "REQ")) == ["BTC/USD"]
    assert c.calls == ["REQ"]


def test_floor_price():
    f = coins.floor_price
    assert f(Decimal("67890.7"), "1") == Decimal("67890")
    assert f(0.05678, Decimal("0.0001")) == Decimal("0.0567")
    assert f("1.5", "0.5") == Decimal("1.5")
    with pytest.raises(ValueError):
        f(0, "1")
    with pytest.raises(ValueError):
        f(1, "0")

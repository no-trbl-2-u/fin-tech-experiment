"""37.10: the daily paper run's account view takes the crypto day-trading pot's "cdt-" orders out as it takes the
stock pot's "dt-" ones (engine/dt_filter.py). Alpaca takes a crypto buy's fee in the coin and may post it at the end
of the day, so the account may hold up to the taker fee share less of a coin than the pot's buys filled: inside that
slack the remainder is nothing, outside it the view fails closed. Fake clients only: no network, no keys."""
import uuid
from datetime import datetime, timezone
from types import SimpleNamespace as NS

import pytest

from engine import dt_filter
from engine.alpaca_adapter import AdapterError

UTC = timezone.utc
NOW = datetime(2026, 12, 14, 15, 0, tzinfo=UTC)
TODAY = NOW.date()
FEE = dt_filter._crypto_fee_share()          # 0.0025 at Alpaca's tier 1 taker fee


def order(coid, symbol, side, qty, filled, avg, asset="crypto"):
    return NS(id=str(uuid.uuid4()), client_order_id=coid, symbol=symbol, side=NS(value=side), qty=str(qty),
              filled_qty=str(filled), filled_avg_price=str(avg) if filled else None,
              status=NS(value="filled" if filled == qty else "new"), filled_at=NOW if filled else None,
              submitted_at=NOW, asset_class=NS(value=asset), legs=[])


def pos(symbol, qty, price, asset="crypto"):
    return NS(symbol=symbol, qty=str(qty), current_price=str(price), asset_class=NS(value=asset))


class Client:
    def __init__(self, orders, positions, cash=100_000.0, equity=100_000.0, last_equity=100_000.0):
        self.orders, self.positions = list(orders), list(positions)
        self.acct = NS(cash=str(cash), equity=str(equity), last_equity=str(last_equity))

    def get_orders(self, filter=None):
        status = str(getattr(getattr(filter, "status", None), "value", getattr(filter, "status", None)) or "open")
        rows = self.orders if status == "all" else [o for o in self.orders if o.status.value != "filled"]
        return rows[: (getattr(filter, "limit", None) or 50)]

    def get_all_positions(self):
        return self.positions

    def get_account(self):
        return self.acct


def view(client, **kw):
    return dt_filter.exclude_daytrade(client, today=TODAY, **kw)


def test_both_pots_are_taken_out_by_default():
    assert dt_filter.PREFIXES == ("dt-", "cdt-")
    stock = order("dt-2026-12-14-1-x", "QQQ", "buy", 10, 10, 50.0, asset="us_equity")
    coin = order("cdt-2026-12-14-1-x", "ETH/USD", "buy", 1, 1, 3000.0)
    c = Client([stock, coin], [pos("QQQ", 10, 50.0, "us_equity"), pos("ETHUSD", 1 - FEE, 3000.0),
                               pos("SPY", 2, 100.0, "us_equity")])
    assert [p.symbol for p in view(c).get_all_positions()] == ["SPY"]
    assert view(c).get_orders() == []


def test_the_stock_prefix_alone_still_leaves_crypto_in():
    coin = order("cdt-2026-12-14-1-x", "ETH/USD", "buy", 1, 1, 3000.0)
    c = Client([coin], [pos("ETHUSD", 1, 3000.0)])
    assert [p.symbol for p in view(c, prefix="dt-").get_all_positions()] == ["ETHUSD"]


@pytest.mark.parametrize("held", [1.0, 1 - FEE], ids=["fee not posted yet", "fee taken in the coin"])
def test_an_open_crypto_pot_coin_is_not_the_daily_runs(held):
    coin = order("cdt-2026-12-14-1-x", "SOL/USD", "buy", 1, 1, 200.0)
    c = Client([coin], [pos("SOLUSD", held, 200.0)], cash=99_800.0, equity=100_000.0)
    v = view(c)
    assert v.get_all_positions() == []
    a = v.get_account()
    assert float(a.cash) == pytest.approx(100_000.0)
    assert float(a.equity) == pytest.approx(100_000.0)


def test_a_sold_out_coin_leaves_only_its_fee_and_is_not_listed():
    buy = order("cdt-2026-12-14-1-x", "SOL/USD", "buy", 1, 1, 200.0)
    sell = order("cdt-2026-12-14-1-x-target", "SOL/USD", "sell", 1 - FEE, 1 - FEE, 210.0)
    c = Client([buy, sell], [pos("SPY", 2, 100.0, "us_equity")])
    v = view(c)
    assert [p.symbol for p in v.get_all_positions()] == ["SPY"]
    a = v.get_account()                       # no price is needed for the fee's remainder
    assert float(a.cash) == pytest.approx(100_000.0 - (-200.0 + (1 - FEE) * 210.0))


def test_the_daily_sleeve_keeps_its_own_btc_beside_the_pot():
    coin = order("cdt-2026-12-14-1-x", "BTC/USD", "buy", 0.01, 0.01, 90_000.0)
    c = Client([coin], [pos("BTCUSD", 0.5 + 0.01 * (1 - FEE), 90_000.0)])
    (p,) = view(c).get_all_positions()
    assert float(p.qty) == pytest.approx(0.5, abs=0.01 * FEE + 1e-9)


def test_more_coin_than_the_fee_explains_fails_closed():
    coin = order("cdt-2026-12-14-1-x", "SOL/USD", "buy", 1, 1, 200.0)
    c = Client([coin], [pos("SOLUSD", 0.9, 200.0)])
    with pytest.raises(AdapterError):
        view(c).get_all_positions()
    c = Client([coin], [])
    with pytest.raises(AdapterError):
        view(c).get_all_positions()


def test_a_stock_pot_order_gets_no_fee_slack():
    stock = order("dt-2026-12-14-1-x", "QQQ", "buy", 10, 10, 50.0, asset="us_equity")
    c = Client([stock], [pos("QQQ", 9.99, 50.0, "us_equity")])
    with pytest.raises(AdapterError):
        view(c).get_all_positions()

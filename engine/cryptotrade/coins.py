"""The crypto coin list and its order sizes (spec 37, chunk 37.4, A4).

coins_from_assets(assets, cfg) keeps the Alpaca asset records that are class crypto, status active, tradable and
quoted in USD (symbol `<COIN>/USD`), drops the stablecoins in cfg.stablecoins, and returns
{symbol: CoinSpec(min_order_size, min_trade_increment, price_increment)} in Decimal. Records may be dicts or
alpaca-py Asset objects. A record with a missing or non-positive size field is dropped (a coin cannot be sized
safely without them). fetch_coins(client, cfg) is the one account-side call: a read-only get_all_assets.
floor_price(p, price_increment) floors a stop or limit price to the coin's price grid.
"""
import re
from dataclasses import dataclass
from decimal import ROUND_FLOOR, Decimal, InvalidOperation

_SYMBOL = re.compile(r"([A-Z0-9]{1,10})/USD")


@dataclass(frozen=True)
class CoinSpec:
    min_order_size: Decimal
    min_trade_increment: Decimal
    price_increment: Decimal


def _get(a, name):
    v = a.get(name) if isinstance(a, dict) else getattr(a, name, None)
    return getattr(v, "value", v)          # an enum (alpaca-py) gives its value


def _dec(v):
    if v is None or isinstance(v, bool):
        return None
    try:
        d = Decimal(str(v).strip())
    except InvalidOperation:
        return None
    return d if d.is_finite() and d > 0 else None


def _text(v):
    return str(v).strip().lower() if v is not None else None


def coins_from_assets(assets, cfg):
    """{symbol: CoinSpec} for the tradable, active crypto/USD assets that are not stablecoins."""
    out = {}
    for a in assets:
        sym = _get(a, "symbol")
        m = _SYMBOL.fullmatch(sym) if isinstance(sym, str) else None
        if not m or m.group(1) in cfg.stablecoins:
            continue
        if _text(_get(a, "asset_class")) != "crypto" or _text(_get(a, "status")) != "active":
            continue
        if _get(a, "tradable") is not True:
            continue
        spec = tuple(_dec(_get(a, k)) for k in ("min_order_size", "min_trade_increment", "price_increment"))
        if None in spec:
            continue
        out[sym] = CoinSpec(*spec)
    return dict(sorted(out.items()))


def _alpaca_assets_request():  # pragma: no cover - needs alpaca-py
    from alpaca.trading.enums import AssetClass, AssetStatus
    from alpaca.trading.requests import GetAssetsRequest
    return GetAssetsRequest(asset_class=AssetClass.CRYPTO, status=AssetStatus.ACTIVE)


def fetch_coins(client, cfg, request_builder=None):
    """The coin list from Alpaca's asset list. Read-only: only client.get_all_assets is called."""
    build = request_builder or _alpaca_assets_request
    return coins_from_assets(list(client.get_all_assets(build())), cfg)


def floor_price(p, price_increment):
    """`p` floored to a multiple of `price_increment` (Decimal). Raises ValueError for a bad price or increment."""
    p, inc = _dec(p), _dec(price_increment)
    if p is None or inc is None:
        raise ValueError("price and price_increment must be numbers above 0")
    return (p / inc).to_integral_value(rounding=ROUND_FLOOR) * inc

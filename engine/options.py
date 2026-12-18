"""The options fill model (plan spec 05, ADR-0040). Contract: docs/specs/options-fill.md.

Config: load_options_config(path) -> dict, validated; validate_options_config(d) -> d. Both raise OptionsError on
any problem (fail closed): a missing key, an unknown fill point, a number that is not finite and 0 or more, a half
spread of 1 or more, a volatility window under 2 days, an unknown volatility premium kind or a negative premium.

Price (plan 05.2):
- parse_occ(symbol) -> Contract(root, expiry, right, strike). Uses the governor's OCC pattern; whitespace is
  ignored, so the padded and compact forms are one contract.
- bs_price(right, spot, strike, years, rate, vol): Black-Scholes, European, no dividends. years <= 0 is the
  intrinsic value. vol 0 is the discounted forward's intrinsic value.
- realised_vol(closes, window): sample standard deviation of the last `window` daily log returns, times
  sqrt(252). Needs window + 1 closes.
- annual_rate(daily): a simple daily rate (data/long/rf_daily.csv) as a continuous annual rate, 252 ln(1 + d).
- years_to_expiry(today, expiry): calendar days / 365, never below 0.
- premium_vol(vol, premium, kind): the volatility the model prices at (plan 05.6): realised x (1 + premium) for
  "mult", realised + premium for "add" (annualised points as a fraction, 0.01 = one point).
- model_price(contract, spot, today, closes, rate, window, premium, kind): the five above put together.
"""
import math
import re
from dataclasses import dataclass
from datetime import date

from engine.governor import _OCC, _key

OPTION_MODEL = 2          # numbers the option price and fee rules; raise by one on any change to them
OPTION_MODEL_SPREAD = 3   # the version while a spread fills at the net price (plan 44.7): see model_version()
SPREAD_COST_KEYS = ("leg_half_width_usd", "leg_half_width_frac")
MULTIPLIER = 100          # shares per contract (engine.governor.MULTIPLIER["us_option"])
TRADING_DAYS = 252
_OCC_PARTS = re.compile(r"^([A-Z.]{1,6})(\d{2})(\d{2})(\d{2})([CP])(\d{8})$")

FILL_POINTS = ("far", "half", "mid")
VOL_PREMIUM_KINDS = ("mult", "add")
FEE_KEYS = ("commission_per_contract", "orf_per_contract", "occ_per_contract", "cat_per_contract",
            "taf_per_contract_sell", "sec_fee_rate_sell")


class OptionsError(Exception):
    pass


def _fnn(x, name):
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) or x < 0:
        raise OptionsError(f"{name} must be a finite number, 0 or more")
    return float(x)


def validate_options_config(d):
    if not isinstance(d, dict):
        raise OptionsError("options config must be a mapping")
    for k in ("fill_point", "half_spread", "vol_window_days", "vol_premium_kind", "vol_premium", "fees"):
        if k not in d:
            raise OptionsError(f"missing options key: {k}")
    if d["fill_point"] not in FILL_POINTS:
        raise OptionsError(f"fill_point must be one of {FILL_POINTS}")
    if _fnn(d["half_spread"], "half_spread") >= 1:
        raise OptionsError("half_spread is a fraction of the price and must be under 1")
    w = d["vol_window_days"]
    if isinstance(w, bool) or not isinstance(w, int) or w < 2:
        raise OptionsError("vol_window_days must be a whole number, 2 or more")
    if d["vol_premium_kind"] not in VOL_PREMIUM_KINDS:
        raise OptionsError(f"vol_premium_kind must be one of {VOL_PREMIUM_KINDS}")
    if _fnn(d["vol_premium"], "vol_premium") >= 10:
        raise OptionsError("vol_premium must be under 10")
    fees = d["fees"]
    if not isinstance(fees, dict):
        raise OptionsError("fees must be a mapping")
    for k in FEE_KEYS:
        if k not in fees:
            raise OptionsError(f"missing fee key: {k}")
        _fnn(fees[k], f"fees.{k}")
    if fees["sec_fee_rate_sell"] >= 1:
        raise OptionsError("fees.sec_fee_rate_sell is a fraction of trade value and must be under 1")
    if "spread" in d and d["spread"] is not None:       # optional (44.7): absent or null leaves the interim spread rule on
        sp = d["spread"]
        if not isinstance(sp, dict):
            raise OptionsError("spread must be a mapping")
        for k in SPREAD_COST_KEYS:
            if k not in sp:
                raise OptionsError(f"missing spread key: {k} (both cost numbers or neither)")
            _fnn(sp[k], f"spread.{k}")
        if sp["leg_half_width_frac"] >= 1:
            raise OptionsError("spread.leg_half_width_frac is a share of the leg's price and must be under 1")
    return d


def load_options_config(path):
    """Load and validate config/options.yaml. Raises OptionsError on any problem."""
    try:
        import yaml
        with open(path, encoding="utf-8") as f:
            data = yaml.safe_load(f)
    except Exception as e:
        raise OptionsError(f"cannot load options config: {e}")
    return validate_options_config(data)


# -- the model price (plan 05.2) ---------------------------------------------------------------------------------
@dataclass(frozen=True)
class Contract:
    root: str
    expiry: date
    right: str              # "C" | "P"
    strike: float


def parse_occ(symbol):
    """An OCC contract symbol as a Contract. Raises OptionsError when it is not one."""
    if not isinstance(symbol, str):
        raise OptionsError("option symbol must be text")
    key = _key(symbol)
    m = _OCC_PARTS.match(key)
    if not _OCC.match(key) or not m:
        raise OptionsError(f"not an OCC option symbol: {symbol!r}")
    root, yy, mm, dd, right, strike = m.groups()
    try:
        expiry = date(2000 + int(yy), int(mm), int(dd))
    except ValueError:
        raise OptionsError(f"bad expiry date in option symbol: {symbol!r}")
    k = int(strike) / 1000.0
    if k <= 0:
        raise OptionsError(f"strike must be positive: {symbol!r}")
    return Contract(root, expiry, right, k)


def compact_occ(symbol):
    """The one key of an option contract: its compact OCC form, whitespace removed and in capitals (D108).
    Raises OptionsError when `symbol` is not an OCC symbol."""
    parse_occ(symbol)
    return _key(symbol)


def _ncdf(x):
    return 0.5 * math.erfc(-x / math.sqrt(2.0))


def intrinsic(right, spot, strike):
    return max(spot - strike, 0.0) if right == "C" else max(strike - spot, 0.0)


def bs_price(right, spot, strike, years, rate, vol):
    """Black-Scholes price per share of a European option with no dividends."""
    if right not in ("C", "P"):
        raise OptionsError("right must be C or P")
    for name, x in (("spot", spot), ("strike", strike)):
        if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) or x <= 0:
            raise OptionsError(f"{name} must be a positive number")
    for name, x in (("years", years), ("rate", rate), ("vol", vol)):
        if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x):
            raise OptionsError(f"{name} must be a finite number")
    if vol < 0:
        raise OptionsError("vol must be 0 or more")
    if years <= 0:
        return intrinsic(right, spot, strike)
    disc = math.exp(-rate * years)
    if vol == 0:
        return intrinsic(right, spot, strike * disc)
    sd = vol * math.sqrt(years)
    d1 = (math.log(spot / strike) + (rate + 0.5 * vol * vol) * years) / sd
    d2 = d1 - sd
    if right == "C":
        return spot * _ncdf(d1) - strike * disc * _ncdf(d2)
    return strike * disc * _ncdf(-d2) - spot * _ncdf(-d1)


def realised_vol(closes, window):
    """Annualised sample standard deviation of the last `window` daily log returns of `closes` (oldest first)."""
    if isinstance(window, bool) or not isinstance(window, int) or window < 2:
        raise OptionsError("window must be a whole number, 2 or more")
    closes = list(closes)
    if len(closes) < window + 1:
        raise OptionsError(f"need {window + 1} closes for a {window}-day volatility, have {len(closes)}")
    xs = closes[-(window + 1):]
    if not all(isinstance(c, (int, float)) and not isinstance(c, bool) and math.isfinite(c) and c > 0 for c in xs):
        raise OptionsError("closes must be positive numbers")
    rets = [math.log(xs[i + 1] / xs[i]) for i in range(window)]
    mean = sum(rets) / window
    var = sum((r - mean) ** 2 for r in rets) / (window - 1)
    return math.sqrt(var * TRADING_DAYS)


def annual_rate(daily):
    """A simple daily rate as a continuous annual rate; None is 0."""
    if daily is None:
        return 0.0
    if isinstance(daily, bool) or not isinstance(daily, (int, float)) or not math.isfinite(daily) or daily <= -1:
        raise OptionsError("daily rate must be a finite number above -1")
    return TRADING_DAYS * math.log1p(daily)


def years_to_expiry(today, expiry):
    return max((expiry - today).days, 0) / 365.0


def premium_vol(vol, premium=0.0, kind="mult"):
    """The volatility the model prices at: realised `vol` raised by the volatility premium (plan 05.6)."""
    if kind not in VOL_PREMIUM_KINDS:
        raise OptionsError(f"vol premium kind must be one of {VOL_PREMIUM_KINDS}")
    for name, x in (("vol", vol), ("premium", premium)):
        if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) or x < 0:
            raise OptionsError(f"{name} must be a finite number, 0 or more")
    return vol * (1.0 + premium) if kind == "mult" else vol + premium


def model_price(contract, spot, today, closes, rate, window, premium=0.0, kind="mult"):
    """The model price (the mid) per share of `contract` on `today`, with the underlying at `spot`, the
    underlying's closes before `today` (oldest first), a continuous annual `rate` and a `window`-day volatility
    raised by the volatility premium (`premium`, `kind`; 0 is realised volatility itself)."""
    years = years_to_expiry(today, contract.expiry)
    if years <= 0:
        return intrinsic(contract.right, spot, contract.strike)
    vol = premium_vol(realised_vol(closes, window), premium, kind)
    return bs_price(contract.right, spot, contract.strike, years, rate, vol)


def fill_price(mid, side, fill_point, half_spread):
    """The fill price per share: the mid moved toward the far side by the fill point (ADR-0040)."""
    move = {"far": half_spread, "half": half_spread / 2.0, "mid": 0.0}[fill_point]
    return mid * (1 + move) if side == "buy" else mid * (1 - move)


def fees(side, contracts, price, fee_cfg):
    """Fees in dollars for one fill of `contracts` at `price` per share (docs/specs/options-fill.md, "Fees")."""
    per = (fee_cfg["commission_per_contract"] + fee_cfg["orf_per_contract"] + fee_cfg["occ_per_contract"]
           + fee_cfg["cat_per_contract"])
    total = per * contracts
    if side == "sell":
        total += fee_cfg["taf_per_contract_sell"] * contracts
        total += fee_cfg["sec_fee_rate_sell"] * contracts * MULTIPLIER * price
    return total


def spread_costs(cfg):
    """(leg_half_width_usd, leg_half_width_frac) when the validated options config carries the spread cost
    numbers (plan 44.6 writes them), else None: the net-price spread fill is off (plan 44.7)."""
    sp = cfg.get("spread") if isinstance(cfg, dict) else None
    if not isinstance(sp, dict):
        return None
    return float(sp["leg_half_width_usd"]), float(sp["leg_half_width_frac"])


def model_version(cfg):
    """OPTION_MODEL_SPREAD (3) when the spread cost numbers are in `cfg`, else OPTION_MODEL (2)."""
    return OPTION_MODEL_SPREAD if spread_costs(cfg) is not None else OPTION_MODEL


def leg_half_width(mid, usd, frac, multiple=1.0):
    """One leg's half-width a share: the larger of the dollar floor and the share of the leg's mid, times the
    cost multiple (1 or 2)."""
    return multiple * max(usd, frac * mid)


def underlying_is_unadjusted(meta):
    """True only when a bars file's meta says its prices are unadjusted (`adjustment` is exactly "raw", as
    engine.fetch writes it). Adjusted ("split", "dividend", "all"), missing, empty or malformed meta is False:
    an unknown adjustment is never taken as raw. Pure: reads nothing but its argument (24.26, S6-H)."""
    return isinstance(meta, dict) and isinstance(meta.get("adjustment"), str) and meta["adjustment"] == "raw"


def require_unadjusted(meta):
    """Raise OptionsError unless underlying_is_unadjusted(meta). An option run calls this on each underlying
    file's meta: a strike is a real price, so it must meet real (unadjusted) bars."""
    if underlying_is_unadjusted(meta):
        return
    adj = meta.get("adjustment") if isinstance(meta, dict) else None
    what = f"adjusted ({adj!r})" if isinstance(adj, str) and adj and adj != "raw" else "of unknown adjustment"
    raise OptionsError(f"option runs need unadjusted underlying bars; this file is {what}")

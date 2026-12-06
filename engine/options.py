"""The options fill model's config (plan spec 05, ADR-0040). Contract: docs/specs/options-fill.md.

load_options_config(path) -> dict, validated; validate_options_config(d) -> d. Both raise OptionsError on any
problem (fail closed): a missing key, an unknown fill point, a number that is not finite and 0 or more, a half
spread of 1 or more, a volatility window under 2 days.
"""
import math

FILL_POINTS = ("far", "half", "mid")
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
    for k in ("fill_point", "half_spread", "vol_window_days", "fees"):
        if k not in d:
            raise OptionsError(f"missing options key: {k}")
    if d["fill_point"] not in FILL_POINTS:
        raise OptionsError(f"fill_point must be one of {FILL_POINTS}")
    if _fnn(d["half_spread"], "half_spread") >= 1:
        raise OptionsError("half_spread is a fraction of the price and must be under 1")
    w = d["vol_window_days"]
    if isinstance(w, bool) or not isinstance(w, int) or w < 2:
        raise OptionsError("vol_window_days must be a whole number, 2 or more")
    fees = d["fees"]
    if not isinstance(fees, dict):
        raise OptionsError("fees must be a mapping")
    for k in FEE_KEYS:
        if k not in fees:
            raise OptionsError(f"missing fee key: {k}")
        _fnn(fees[k], f"fees.{k}")
    if fees["sec_fee_rate_sell"] >= 1:
        raise OptionsError("fees.sec_fee_rate_sell is a fraction of trade value and must be under 1")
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


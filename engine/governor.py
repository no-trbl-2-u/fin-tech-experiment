"""Risk governor: a pure function that can refuse any order (ADR-0008, step 2).

check(order, account_state, limits) -> Decision(allowed, reasons). Fails closed:
anything malformed or any internal error is a refusal. No I/O in check().

Judgement calls (documented):
- Permanent stop (ADR-0005): refuses every order that opens or increases exposure,
  including all buys. A sell that only reduces an existing long (qty <= held) is
  ALLOWED, so the system can de-risk after the stop.
- Daily loss stop: same treatment (opening orders refused, reducing sells allowed).
- max_order_usd and orders_today apply to every order, reducing sells included.
- us_option notional uses a x100 contract multiplier on est_price (per-share premium).
- Position cap uses est_price for the whole resulting position, vs equity.
"""
import math
import re
from dataclasses import dataclass, field

REQUIRED = ("permanent_stop_usd", "mode", "armed", "allow_short", "allowed_asset_classes",
            "blocked_symbols", "max_position_pct", "max_order_usd",
            "daily_loss_stop_usd", "max_orders_per_day")
ORDER_TYPES = ("market", "limit", "stop", "stop_limit")
MULTIPLIER = {"us_option": 100}


@dataclass
class Decision:
    allowed: bool
    reasons: list = field(default_factory=list)


class LimitsError(Exception):
    pass


_OCC = re.compile(r"^([A-Z.]{1,6})\d{6}[CP]\d{8}$")


def _num(x, positive=False, nonneg=False):
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x):
        return False
    return x > 0 if positive else (x >= 0 if nonneg else True)


def validate_limits(d):
    if not isinstance(d, dict):
        raise LimitsError("limits must be a mapping")
    missing = [k for k in REQUIRED if k not in d]
    if missing:
        raise LimitsError(f"missing keys: {missing}")
    if d["mode"] not in ("paper", "live"):
        raise LimitsError("mode must be paper or live")
    if not isinstance(d["armed"], bool) or not isinstance(d["allow_short"], bool):
        raise LimitsError("armed and allow_short must be booleans")
    for k in ("permanent_stop_usd", "max_order_usd", "daily_loss_stop_usd", "max_position_pct"):
        if not _num(d[k], positive=True):
            raise LimitsError(f"{k} must be a positive number")
    if d["max_position_pct"] > 100:
        raise LimitsError("max_position_pct must be <= 100")
    m = d["max_orders_per_day"]
    if isinstance(m, bool) or not isinstance(m, int) or m < 0:
        raise LimitsError("max_orders_per_day must be a non-negative integer")
    for k in ("allowed_asset_classes", "blocked_symbols"):
        v = d[k]
        if not isinstance(v, list) or not all(isinstance(s, str) and s for s in v):
            raise LimitsError(f"{k} must be a list of non-empty strings")
    return d


def load_limits(path):
    """Load and validate limits. Raises LimitsError on any problem (fail closed)."""
    try:
        text = open(path, encoding="utf-8").read()
        if str(path).endswith(".json"):
            import json
            data = json.loads(text)
        else:
            import yaml
            data = yaml.safe_load(text)
    except Exception as e:  # missing file, bad syntax, missing PyYAML
        raise LimitsError(f"cannot load limits: {e}")
    return validate_limits(data)


def _check(order, state, limits, reasons):
    validate_limits(limits)
    if not isinstance(order, dict) or not isinstance(state, dict):
        return reasons.append("malformed input")
    sym = order.get("symbol")
    ac, side = order.get("asset_class"), order.get("side")
    qty, px = order.get("qty"), order.get("est_price")
    if not isinstance(sym, str) or not sym.strip():
        return reasons.append("malformed: symbol")
    if side not in ("buy", "sell"):
        return reasons.append("malformed: side")
    if not isinstance(ac, str) or not ac:
        return reasons.append("malformed: asset_class")
    if order.get("order_type") not in ORDER_TYPES:
        return reasons.append("malformed: order_type")
    if not _num(qty, positive=True):
        return reasons.append("qty must be a positive number")
    if not _num(px, positive=True):
        return reasons.append("missing or invalid est_price")
    pos = state.get("positions")
    if (not isinstance(pos, dict) or not all(_num(v) for v in pos.values())
            or not _num(state.get("equity"), nonneg=True) or not _num(state.get("cash"))
            or not _num(state.get("cumulative_loss_usd")) or not _num(state.get("today_loss_usd"))
            or isinstance(state.get("orders_today"), bool)
            or not isinstance(state.get("orders_today"), int) or state["orders_today"] < 0):
        return reasons.append("malformed: account_state")

    sym_u = sym.strip().upper()
    held = pos.get(sym, pos.get(sym_u, 0))
    mult = MULTIPLIER.get(ac, 1)
    notional = qty * px * mult
    reduces_only = side == "sell" and qty <= held   # only shrinks an existing long
    opens = not reduces_only

    if limits["mode"] == "live" and limits["armed"] is not True:
        reasons.append("live mode refused: not armed")
    if ac not in limits["allowed_asset_classes"]:
        reasons.append(f"asset class not allowed: {ac}")
    blocked = {s.upper() for s in limits["blocked_symbols"]}
    occ = _OCC.match(sym_u)              # option contract: block by its underlying too
    if sym_u in blocked or (occ and occ.group(1) in blocked):
        reasons.append(f"symbol blocked (ADR-0003): {sym}")
    if side == "sell" and qty > held and not limits["allow_short"]:
        reasons.append("would create or increase a short; shorting not allowed")
    if state["cumulative_loss_usd"] >= limits["permanent_stop_usd"] and opens:
        reasons.append("permanent stop reached (ADR-0005): only position-reducing sells allowed")
    if state["today_loss_usd"] >= limits["daily_loss_stop_usd"] and opens:
        reasons.append("daily loss stop reached: opening orders refused")
    if notional > limits["max_order_usd"]:
        reasons.append("order notional exceeds max_order_usd")
    if side == "buy":
        eq = state["equity"]
        if eq <= 0 or (held + qty) * px * mult > eq * limits["max_position_pct"] / 100:
            reasons.append("resulting position exceeds max_position_pct of equity")
    if state["orders_today"] >= limits["max_orders_per_day"]:
        reasons.append("max_orders_per_day reached")


def check(order, account_state, limits):
    reasons = []
    try:
        _check(order, account_state, limits, reasons)
    except Exception as e:  # fail closed
        return Decision(False, reasons + [f"governor error, refused: {type(e).__name__}: {e}"])
    return Decision(not reasons, reasons)

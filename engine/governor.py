"""Risk governor: a pure function that can refuse any order (ADR-0008, step 2).

check(order, account_state, limits) -> Decision(allowed, reasons). Fails closed:
anything malformed or any internal error is a refusal. No I/O in check().

Judgement calls (documented):
- Permanent stop (ADR-0005): refuses every order that opens or increases exposure,
  including all buys. A sell that only reduces an existing long (qty <= held) is
  ALLOWED, so the system can de-risk after the stop.
- Latched permanent stop (ADR-0038): account_state may carry permanent_stop_latched (a bool, kept by
  engine.safety in a file beside the ledger). True refuses opening orders whatever the loss figure now says.
  check() stays pure: it only reads the flag it is handed.
- Drawdown (ADR-0038): account_state may carry peak_equity (from the ledger, never from the model), derisk
  and halt_latched. A buy is refused when the resulting position is over derisk_exposure_factor (50%) of its
  usual cap while derisk is True or equity is derisk_drawdown_pct (15) below the peak; every opening order is
  refused while halt_latched is True or equity is halt_drawdown_pct (22) below the peak. config/limits.yaml
  carries the numbers (owner, 2026-12-17); a limits file without the keys gets DRAWDOWN_DEFAULTS; the governor cannot see the
  rule's own target, so engine.safety.scale_targets halves the targets and this check is the backstop.
- Daily loss stop: same treatment (opening orders refused, reducing sells allowed).
- Order size cap (ADR-0027): exactly one of max_order_pct (% of current equity) or
  max_order_usd. It applies to opening orders only: a sell that only reduces an
  existing long is exempt, so exits are never blocked by size. orders_today applies to every order.
- us_option notional uses a x100 contract multiplier on est_price (per-share premium).
- Position cap uses est_price for the whole resulting position, vs equity.
- ADR-0017 (Accepted): symbols in limits["index_etf_symbols"] are exempt from
  max_position_pct, but only for asset_class us_equity (then the cap is 100% of equity).
  ADR-0029 (Proposed): symbols in limits["crypto_exempt_symbols"] get the same exemption,
  but only for asset_class crypto.
- risk_per_trade_pct is enforced only for opening orders that carry stop_price:
  risk = qty * |est_price - stop_price|. No stop_price = no check (buy-and-hold has no
  planned exit). A stop_price that is present but not a positive finite number is refused.
  Sells that only reduce a long are not risk-checked (de-risking stays possible).
- Daily loss stop: daily_loss_stop_pct (% of equity) or legacy daily_loss_stop_usd. Exactly
  one must be present; both or neither is a LimitsError (ambiguous, fail closed).
- Blocked symbols: the limits file's blocked_symbols list, plus ALWAYS_BLOCKED, the symbols
  no limits file can unblock. ALWAYS_BLOCKED is empty since ADR-0061 (it held ANT under
  ADR-0003; the owner lifted that block on 2026-12-12). The symbol is compared with every
  whitespace character removed and in capitals, so the OCC padded option form
  ("XYZ   261218C00100000") is the same contract as the compact one. A symbol that starts
  with a blocked ticker followed by anything that is not a letter is blocked as well.
- A us_option order whose symbol is not an OCC contract symbol is refused: its underlying
  cannot be worked out, so the block list cannot be applied to it.
"""
import math
import re
from dataclasses import dataclass, field

REQUIRED = ("permanent_stop_usd", "mode", "armed", "allow_short", "allowed_asset_classes",
            "blocked_symbols", "max_position_pct",
            "max_orders_per_day")
DAILY_STOP_KEYS = ("daily_loss_stop_pct", "daily_loss_stop_usd")   # exactly one
ORDER_CAP_KEYS = ("max_order_pct", "max_order_usd")                # exactly one (ADR-0027)
LATCH_FLAGS = ("permanent_stop_latched", "derisk", "halt_latched")   # optional account_state flags (engine.safety)
# ADR-0038 drawdown limits. config/limits.yaml carries the same-named keys (DRAWDOWN_KEYS) since 2026-12-17
# (owner, round 18); these defaults are what a limits file without the keys gets (the pots' and the tests').
DRAWDOWN_DEFAULTS = {"derisk_drawdown_pct": 15, "derisk_resume_pct": 10, "halt_drawdown_pct": 22,
                     "derisk_exposure_factor": 0.5}
DRAWDOWN_KEYS = tuple(DRAWDOWN_DEFAULTS)


def drawdown_limits(limits):
    """The four ADR-0038 drawdown numbers: the limits file's value where it has the key, else the default."""
    return {k: limits.get(k, v) for k, v in DRAWDOWN_DEFAULTS.items()}


def drawdown_pct(equity, peak):
    """Percent below the peak (0 or more), worked to 9 decimals; 0 when there is no usable peak.

    The rounding makes an exact fall to the cent read as exact: 782.73 against a peak of 1003.5 is
    22.0, not 21.999999999999996 (plan 26.24, D88). No threshold moves."""
    if not _num(peak, positive=True) or not _num(equity):
        return 0.0
    return max(0.0, round((peak - equity) / peak * 100, 9))
ORDER_TYPES = ("market", "limit", "stop", "stop_limit")
MULTIPLIER = {"us_option": 100}


@dataclass
class Decision:
    allowed: bool
    reasons: list = field(default_factory=list)
    facts: tuple = ()      # spec 42: what each reason measured; filled beside the reason, never changes allowed or reasons


FACT_UNITS = ("usd", "pct", "count", "shares", "coins")


def _fact(facts, code, rule, limit_key=None, limit=None, cap=None, measured=None, unit="count"):
    """One element of Decision.facts (spec 42): the reason's own code and rule, the limits key it was read from,
    the limit as the file holds it, the figure the measured value was compared with, and the measured value.
    Every number is a variable the rule's `if` already compares; a rule with no number passes none."""
    facts.append({"code": code, "rule": rule, "limit_key": limit_key, "limit": limit, "cap": cap,
                  "measured": measured, "unit": unit})


class LimitsError(Exception):
    pass


ALWAYS_BLOCKED = frozenset()   # symbols no limits file can unblock. Empty since ADR-0061 (it held ANT under ADR-0003).
_OCC = re.compile(r"^([A-Z.]{1,6})\d{6}[CP]\d{8}$")   # OCC contract symbol, whitespace already removed
_ROOT = re.compile(r"^([A-Z]+)[^A-Z]")                 # leading ticker followed by a non-letter


def _key(s):
    """A symbol as the block list compares it: no whitespace anywhere, capitals."""
    return "".join(s.split()).upper()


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
    present = [k for k in DAILY_STOP_KEYS if k in d]
    if len(present) != 1:
        raise LimitsError(f"exactly one of {list(DAILY_STOP_KEYS)} required, got {present}")
    caps = [k for k in ORDER_CAP_KEYS if k in d]
    if len(caps) != 1:
        raise LimitsError(f"exactly one of {list(ORDER_CAP_KEYS)} required, got {caps}")
    nums = ["permanent_stop_usd", caps[0], "max_position_pct", present[0]]
    if "risk_per_trade_pct" in d:
        nums.append("risk_per_trade_pct")
    for k in nums:
        if not _num(d[k], positive=True):
            raise LimitsError(f"{k} must be a positive number")
    for k in ("max_position_pct", "daily_loss_stop_pct", "risk_per_trade_pct", "max_order_pct"):
        if k in d and d[k] > 100:
            raise LimitsError(f"{k} must be <= 100")
    dd = drawdown_limits(d)
    if not all(_num(dd[k], positive=True) for k in DRAWDOWN_KEYS):
        raise LimitsError(f"{list(DRAWDOWN_KEYS)} must be positive numbers")
    if not (dd["derisk_resume_pct"] < dd["derisk_drawdown_pct"] < dd["halt_drawdown_pct"] <= 100):
        raise LimitsError("need derisk_resume_pct < derisk_drawdown_pct < halt_drawdown_pct <= 100")
    if dd["derisk_exposure_factor"] > 1:
        raise LimitsError("derisk_exposure_factor must be <= 1")
    for k in ("index_etf_symbols", "crypto_exempt_symbols"):
        if k in d:
            v = d[k]
            if not isinstance(v, list) or not all(isinstance(x, str) and x for x in v):
                raise LimitsError(f"{k} must be a list of non-empty strings")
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


def _check(order, state, limits, reasons, facts=None):
    facts = [] if facts is None else facts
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
    for k in LATCH_FLAGS:        # optional, written by engine.safety; present means it must be a real bool
        if k in state and not isinstance(state[k], bool):
            return reasons.append("malformed: account_state")
    if "peak_equity" in state and not _num(state["peak_equity"], positive=True):
        return reasons.append("malformed: account_state")

    sym_u = sym.strip().upper()
    held = pos.get(sym, pos.get(sym_u, 0))
    if ac == "us_option" and _OCC.match(_key(sym)):
        # D108: one contract is one position, whatever its spelling (padded, compact, any case)
        held = sum(v for k, v in pos.items() if isinstance(k, str) and _key(k) == _key(sym))
    mult = MULTIPLIER.get(ac, 1)
    notional = qty * px * mult
    reduces_only = side == "sell" and qty <= held   # only shrinks an existing long
    opens = not reduces_only

    if limits["mode"] == "live" and limits["armed"] is not True:
        reasons.append("live mode refused: not armed")
        _fact(facts, "not_armed", "live mode needs armed", "armed")
    if ac not in limits["allowed_asset_classes"]:
        reasons.append(f"asset class not allowed: {ac}")
        _fact(facts, "asset_class", "asset class must be in allowed_asset_classes", "allowed_asset_classes")
    blocked = {_key(s) for s in limits["blocked_symbols"]} | ALWAYS_BLOCKED
    key = _key(sym)                      # OCC pads the root with spaces: compare without them
    occ = _OCC.match(key)                # option contract: block by its underlying too
    root = _ROOT.match(key)              # any other spelling that starts with a blocked ticker
    if key in blocked or (occ and occ.group(1) in blocked) or (root and root.group(1) in blocked):
        reasons.append(f"symbol blocked (block list): {sym}")
        _fact(facts, "blocked_symbol", "symbol must not be on the block list", "blocked_symbols")
    if ac == "us_option" and not occ:    # underlying unknown: the block list cannot be applied
        reasons.append(f"option symbol not recognised, underlying unknown: {sym}")
    if side == "sell" and qty > held and not limits["allow_short"]:
        reasons.append("would create or increase a short; shorting not allowed")
        _fact(facts, "short", "a sell may not be larger than the long held", "allow_short", None, held, qty, "shares")
    if state["cumulative_loss_usd"] >= limits["permanent_stop_usd"] and opens:
        reasons.append("permanent stop reached (ADR-0005): only position-reducing sells allowed")
        _fact(facts, "permanent_stop", "cumulative loss below permanent_stop_usd", "permanent_stop_usd",
              limits["permanent_stop_usd"], limits["permanent_stop_usd"], state["cumulative_loss_usd"], "usd")
    if state.get("permanent_stop_latched") is True and opens:      # ADR-0038: the stop does not lift itself
        reasons.append("permanent stop latched (ADR-0038): opening orders refused until the owner clears it")
        _fact(facts, "permanent_stop", "permanent stop latch is set")
    dd_lim = drawdown_limits(limits)
    below_peak = drawdown_pct(state["equity"], state.get("peak_equity"))     # the peak comes from the ledger
    if (state.get("halt_latched") is True or below_peak >= dd_lim["halt_drawdown_pct"]) and opens:
        reasons.append(f"drawdown halt (ADR-0038): {dd_lim['halt_drawdown_pct']:g}% below the equity peak, "
                       "opening orders refused until the owner clears it")
        _fact(facts, "drawdown_halt", "drawdown below halt_drawdown_pct, or the halt latch", "halt_drawdown_pct",
              dd_lim["halt_drawdown_pct"], dd_lim["halt_drawdown_pct"], below_peak, "pct")
    if "daily_loss_stop_pct" in limits:
        daily_stop, stop_key = state["equity"] * limits["daily_loss_stop_pct"] / 100, "daily_loss_stop_pct"
    else:
        daily_stop, stop_key = limits["daily_loss_stop_usd"], "daily_loss_stop_usd"
    if state["today_loss_usd"] >= daily_stop and opens:
        reasons.append("daily loss stop reached: opening orders refused")
        _fact(facts, "daily_loss_stop", "today's loss below the daily loss stop", stop_key, limits[stop_key],
              daily_stop, state["today_loss_usd"], "usd")
    if "max_order_pct" in limits:                          # ADR-0027: share of current equity
        order_cap, cap_name = state["equity"] * limits["max_order_pct"] / 100, "max_order_pct of equity"
        order_key = "max_order_pct"
    else:
        order_cap, cap_name = limits["max_order_usd"], "max_order_usd"
        order_key = "max_order_usd"
    if notional > order_cap and opens:                     # ADR-0027: reducing sells exempt
        reasons.append(f"order notional exceeds {cap_name}")
        _fact(facts, "max_order", "order notional within the order cap", order_key, limits[order_key],
              order_cap, notional, "usd")
    if side == "buy":
        eq = state["equity"]
        etfs = {x.upper() for x in limits.get("index_etf_symbols", [])}
        coins = {x.upper() for x in limits.get("crypto_exempt_symbols", [])}
        exempt = (ac == "us_equity" and sym_u in etfs) or (ac == "crypto" and sym_u in coins)  # ADR-0017, ADR-0029
        cap_pct = 100 if exempt else limits["max_position_pct"]
        if eq <= 0 or (held + qty) * px * mult > eq * cap_pct / 100:
            reasons.append("resulting position exceeds max_position_pct of equity")
            _fact(facts, "max_position", "resulting position within max_position_pct of equity", "max_position_pct",
                  limits["max_position_pct"], eq * cap_pct / 100, (held + qty) * px * mult, "usd")
        if state.get("derisk") is True or below_peak >= dd_lim["derisk_drawdown_pct"]:   # ADR-0038
            if eq <= 0 or (held + qty) * px * mult > eq * cap_pct / 100 * dd_lim["derisk_exposure_factor"]:
                reasons.append(f"de-risk (ADR-0038): resulting position exceeds {dd_lim['derisk_exposure_factor']:.0%} "
                               "of what max_position_pct allows")
                _fact(facts, "derisk", "resulting position within derisk_exposure_factor of the position cap",
                      "derisk_exposure_factor", dd_lim["derisk_exposure_factor"],
                      eq * cap_pct / 100 * dd_lim["derisk_exposure_factor"], (held + qty) * px * mult, "usd")
    if "stop_price" in order:
        sp = order["stop_price"]
        if not _num(sp, positive=True):
            reasons.append("invalid stop_price")
        elif opens and "risk_per_trade_pct" in limits:
            risk = qty * abs(px - sp) * mult
            if risk > state["equity"] * limits["risk_per_trade_pct"] / 100:
                reasons.append("planned loss (qty x |est_price - stop_price|) exceeds risk_per_trade_pct of equity")
                _fact(facts, "risk_per_trade", "planned loss within risk_per_trade_pct of equity", "risk_per_trade_pct",
                      limits["risk_per_trade_pct"], state["equity"] * limits["risk_per_trade_pct"] / 100, risk, "usd")
    if state["orders_today"] >= limits["max_orders_per_day"]:
        reasons.append("max_orders_per_day reached")
        _fact(facts, "max_orders_per_day", "orders today below max_orders_per_day", "max_orders_per_day",
              limits["max_orders_per_day"], limits["max_orders_per_day"], state["orders_today"], "count")


def check(order, account_state, limits):
    reasons, facts = [], []
    try:
        _check(order, account_state, limits, reasons, facts)
    except Exception as e:  # fail closed
        return Decision(False, reasons + [f"governor error, refused: {type(e).__name__}: {e}"], tuple(facts))
    return Decision(not reasons, reasons, tuple(facts))


# -- check_spread: a two-leg option spread as one unit of risk (plan 43.3, ADR-0069 items 2 and 7) ---------------
# `check` is unchanged and still refuses a single us_option sell with nothing held. check_spread is its own
# pure function. Its two limit keys are not in config/limits.yaml and validate_limits does not read them: the
# pot passes them in memory, so under the shared limits file alone every spread is refused.
SPREAD_LIMIT_KEYS = ("spread_max_loss_pct", "spread_open_risk_pct")
_ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_KIND_ORDER = {("debit", "call"): "long<short", ("debit", "put"): "long>short",
               ("credit", "call"): "long>short", ("credit", "put"): "long<short"}


def _strike_text(x):
    if not _num(x, positive=True):
        raise ValueError("strike must be a positive number")
    return f"{float(x):.3f}".rstrip("0").rstrip(".")


def spread_key(order):
    """The unit's key: "<UNDERLYING>|<expiry>|<right>|<long_strike>|<short_strike>". 717 and 717.0 give the same key.
    Raises on a field that is not usable (check_spread turns that into a refusal)."""
    und = _key(order["underlying"])
    if not und:
        raise ValueError("underlying is empty")
    return "|".join((und, str(order["expiry"]), str(order["right"]),
                     _strike_text(order["long_strike"]), _strike_text(order["short_strike"])))


def _blocked_reason(sym, blocked):
    key = _key(sym)
    occ, root = _OCC.match(key), _ROOT.match(key)
    return key in blocked or bool(occ and occ.group(1) in blocked) or bool(root and root.group(1) in blocked)


def _check_spread(order, state, limits, reasons, facts=None):
    facts = [] if facts is None else facts
    from datetime import date
    from engine.options import parse_occ      # lazy: engine.options imports this module
    validate_limits(limits)
    spread_ok = all(_num(limits.get(k), positive=True) and limits[k] <= 100 for k in SPREAD_LIMIT_KEYS)
    if not spread_ok:
        reasons.append("spread limits missing or invalid: spread_max_loss_pct and spread_open_risk_pct "
                       "must be numbers in (0, 100]; every spread refused")
    if not isinstance(order, dict) or not isinstance(state, dict):
        return reasons.append("malformed input")
    if order.get("kind") != "spread":
        return reasons.append("malformed: kind")
    intent = order.get("intent")
    if intent not in ("open", "close"):
        return reasons.append("malformed: intent")
    und, expiry, right = order.get("underlying"), order.get("expiry"), order.get("right")
    lsym, ssym = order.get("long_symbol"), order.get("short_symbol")
    if not isinstance(und, str) or not _key(und):
        return reasons.append("malformed: underlying")
    if not isinstance(expiry, str) or not _ISO_DATE.match(expiry):
        return reasons.append("malformed: expiry")
    if right not in ("call", "put"):
        return reasons.append("malformed: right")
    if not isinstance(lsym, str) or not lsym.strip() or not isinstance(ssym, str) or not ssym.strip():
        return reasons.append("malformed: leg symbol")
    net_side = order.get("net_side")
    if net_side not in ("debit", "credit"):
        return reasons.append("malformed: net_side")
    if order.get("order_type") != "limit":
        return reasons.append("malformed: order_type")
    qty, px = order.get("qty"), order.get("net_price")
    if isinstance(qty, bool) or not isinstance(qty, int) or qty <= 0:
        return reasons.append("qty must be a whole number of contracts, 1 or more")
    if not _num(px, positive=True):
        return reasons.append("missing or invalid net_price")
    ls, ss = order.get("long_strike"), order.get("short_strike")
    if not _num(ls, positive=True) or not _num(ss, positive=True):
        return reasons.append("malformed: strikes")
    pos = state.get("positions")
    spreads = state.get("spreads")
    if (not isinstance(pos, dict) or not all(_num(v) for v in pos.values())
            or not _num(state.get("equity"), nonneg=True) or not _num(state.get("cash"))
            or not _num(state.get("cumulative_loss_usd")) or not _num(state.get("today_loss_usd"))
            or isinstance(state.get("orders_today"), bool)
            or not isinstance(state.get("orders_today"), int) or state["orders_today"] < 0
            or not _num(state.get("free_cash")) or not _num(state.get("open_spread_risk_usd"), nonneg=True)
            or not isinstance(spreads, dict)
            or not all(isinstance(k, str) and not isinstance(v, bool) and isinstance(v, int) and v >= 0
                       for k, v in spreads.items())):
        return reasons.append("malformed: account_state")
    for k in LATCH_FLAGS:
        if k in state and not isinstance(state[k], bool):
            return reasons.append("malformed: account_state")
    if "peak_equity" in state and not _num(state["peak_equity"], positive=True):
        return reasons.append("malformed: account_state")

    opens = intent == "open"
    eq = state["equity"]
    # 1. the shared rules, as _check applies them to an opening order (open) or a reducing sell (close)
    if limits["mode"] == "live" and limits["armed"] is not True:
        reasons.append("live mode refused: not armed")
        _fact(facts, "not_armed", "live mode needs armed", "armed")
    if "us_option" not in limits["allowed_asset_classes"]:
        reasons.append("asset class not allowed: us_option")
        _fact(facts, "asset_class", "asset class must be in allowed_asset_classes", "allowed_asset_classes")
    blocked = {_key(s) for s in limits["blocked_symbols"]} | ALWAYS_BLOCKED
    for sym in (und, lsym, ssym):
        if _blocked_reason(sym, blocked):
            reasons.append(f"symbol blocked (block list): {sym}")
            _fact(facts, "blocked_symbol", "symbol must not be on the block list", "blocked_symbols")
    if state["cumulative_loss_usd"] >= limits["permanent_stop_usd"] and opens:
        reasons.append("permanent stop reached (ADR-0005): only position-reducing sells allowed")
        _fact(facts, "permanent_stop", "cumulative loss below permanent_stop_usd", "permanent_stop_usd",
              limits["permanent_stop_usd"], limits["permanent_stop_usd"], state["cumulative_loss_usd"], "usd")
    if state.get("permanent_stop_latched") is True and opens:
        reasons.append("permanent stop latched (ADR-0038): opening orders refused until the owner clears it")
        _fact(facts, "permanent_stop", "permanent stop latch is set")
    dd_lim = drawdown_limits(limits)
    below_peak = drawdown_pct(eq, state.get("peak_equity"))
    if (state.get("halt_latched") is True or below_peak >= dd_lim["halt_drawdown_pct"]) and opens:
        reasons.append(f"drawdown halt (ADR-0038): {dd_lim['halt_drawdown_pct']:g}% below the equity peak, "
                       "opening orders refused until the owner clears it")
        _fact(facts, "drawdown_halt", "drawdown below halt_drawdown_pct, or the halt latch", "halt_drawdown_pct",
              dd_lim["halt_drawdown_pct"], dd_lim["halt_drawdown_pct"], below_peak, "pct")
    stop_key = "daily_loss_stop_pct" if "daily_loss_stop_pct" in limits else "daily_loss_stop_usd"
    daily_stop = eq * limits[stop_key] / 100 if stop_key == "daily_loss_stop_pct" else limits[stop_key]
    if state["today_loss_usd"] >= daily_stop and opens:
        reasons.append("daily loss stop reached: opening orders refused")
        _fact(facts, "daily_loss_stop", "today's loss below the daily loss stop", stop_key, limits[stop_key],
              daily_stop, state["today_loss_usd"], "usd")
    if state["orders_today"] >= limits["max_orders_per_day"]:
        reasons.append("max_orders_per_day reached")
        _fact(facts, "max_orders_per_day", "orders today below max_orders_per_day", "max_orders_per_day",
              limits["max_orders_per_day"], limits["max_orders_per_day"], state["orders_today"], "count")

    # 2. structure: this exact two-leg shape, so the bought leg covers the sold leg 1:1 (allow_short is not read)
    bad = len(reasons)
    try:
        want_expiry = date.fromisoformat(expiry)
    except ValueError:
        return reasons.append("malformed: expiry")
    for which, sym, strike in (("long", lsym, ls), ("short", ssym, ss)):
        try:
            c = parse_occ(sym)
        except Exception:
            reasons.append(f"spread leg is not an OCC option symbol: {sym}")
            continue
        if (c.root != _key(und) or c.expiry != want_expiry or c.right != right[0].upper()
                or abs(c.strike - strike) > 1e-9):
            reasons.append(f"spread {which} leg does not match the stated underlying, expiry, right and strike: {sym}")
    structure_ok = len(reasons) == bad
    if ls == ss:
        structure_ok = False
        reasons.append("spread strikes must differ")
    if _key(lsym) == _key(ssym):
        structure_ok = False
        reasons.append("spread legs must differ: the sold leg has no covering bought leg")
    width = abs(ls - ss)
    if ls != ss and px >= width:
        structure_ok = False
        reasons.append("net_price must be below the width of the strikes")
    if ls != ss:
        order_ok = (ls < ss) if _KIND_ORDER[(net_side, right)] == "long<short" else (ls > ss)
        if not order_ok:
            structure_ok = False
            reasons.append("spread kind does not match the strikes")
    if not structure_ok:
        return
    key = spread_key(order)
    if opens:       # 3. the three rooms, each compared to 9 decimals so an exact fit to the cent reads as exact
        loss = round(qty * 100 * (px if net_side == "debit" else width - px), 9)
        derisk = state.get("derisk") is True or below_peak >= dd_lim["derisk_drawdown_pct"]
        f = dd_lim["derisk_exposure_factor"] if derisk else 1
        note = " (halved under de-risk, ADR-0038)" if derisk else ""
        if spread_ok:
            loss_cap = round(eq * limits["spread_max_loss_pct"] / 100 * f, 9)
            if loss > loss_cap:
                reasons.append("spread: most possible loss exceeds spread_max_loss_pct of equity" + note)
                _fact(facts, "spread_max_loss", "most possible loss within spread_max_loss_pct of equity" + note,
                      "spread_max_loss_pct", limits["spread_max_loss_pct"], loss_cap, loss, "usd")
            risk_cap = round(eq * limits["spread_open_risk_pct"] / 100 * f, 9)
            risk_with = round(state["open_spread_risk_usd"] + loss, 9)
            if risk_with > risk_cap:
                reasons.append("spread: open spread risk with this unit exceeds spread_open_risk_pct of equity" + note)
                _fact(facts, "spread_open_risk", "open spread risk with this unit within spread_open_risk_pct of equity"
                      + note, "spread_open_risk_pct", limits["spread_open_risk_pct"], risk_cap, risk_with, "usd")
        if loss > round(state["free_cash"], 9):
            reasons.append("spread: most possible loss exceeds the pot's free cash")
            _fact(facts, "free_cash", "most possible loss within the pot's free cash", None, None,
                  round(state["free_cash"], 9), loss, "usd")
    else:           # 4. a close: a held unit, no more than held; it passes under any latch
        held = spreads.get(key)
        if held is None:
            reasons.append("spread close: no held unit with this key")
        elif qty > held:
            reasons.append("spread close: qty exceeds the contracts held")


def check_spread(order, account_state, limits):
    """Pure check of a two-leg option spread (open or close) as one unit. Same Decision shape as `check`;
    fails closed on any exception. See docs/specs/governor.md, "Spreads"."""
    reasons, facts = [], []
    try:
        _check_spread(order, account_state, limits, reasons, facts)
    except Exception as e:  # fail closed
        return Decision(False, reasons + [f"governor error, refused: {type(e).__name__}: {e}"], tuple(facts))
    return Decision(not reasons, reasons, tuple(facts))

"""The day-trading decision record and the sizing of its order (spec 35, chunk 35.5, A6 to A8).

A decision is one JSON object the AI session writes BEFORE it asks for an order, and scripts/daytrade_order.py
refuses any order that has no valid one:

    {"symbol": "AAA", "entry": 20.00, "stop": 19.50, "target": 21.00,
     "reason": "the AI's own words",
     "inputs": [{"kind": "bars", "ref": "AAA 5Min", "time": "2026-12-10T14:55:00Z"}, ...],
     "written_at": "2026-12-10T14:59:30Z"}

parse(obj, now) checks it strictly and raises DecisionError (every problem named) on anything off:
- exactly the seven keys, no other, none missing; the file is read with duplicate keys and NaN/Infinity refused.
- symbol: 1 to 5 capital letters. entry, stop, target: JSON numbers (not strings, not booleans), finite, above 0, in
  whole cents, and stop < entry < target.
- reason: text with something in it, at most REASON_MAX_CHARS characters, no control characters but line breaks.
- inputs: a list of 1 to MAX_INPUTS objects with exactly kind (one of INPUT_KINDS), ref (non-empty text) and time (an
  ISO 8601 instant with a zone, not in the future): what the AI read, each with its time.
- written_at: an ISO 8601 instant with a zone, no older than MAX_AGE_SECONDS and no more than FUTURE_SKEW_SECONDS
  ahead of `now`: the record is for this order, written just now.

size_order(...) turns a valid decision into whole shares, in Decimal, from the stop (A7). Nothing here reads a file
but load(), calls a broker or sends anything.
"""
import json
import math
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from decimal import ROUND_FLOOR, Decimal

KEYS = ("symbol", "entry", "stop", "target", "reason", "inputs", "written_at")
INPUT_KEYS = ("kind", "ref", "time")
INPUT_KINDS = ("bars", "quote", "news", "filing", "scan", "clock")
MAX_AGE_SECONDS = 300            # D?daytrade-decision-fresh: a record older than five minutes is not for this order
FUTURE_SKEW_SECONDS = 10         # the session and this script share a machine; ten seconds of clock slack
REASON_MAX_CHARS = 2000
MAX_INPUTS = 50
MAX_REF_CHARS = 200
MAX_FILE_BYTES = 64 * 1024
_SYMBOL = re.compile(r"[A-Z]{1,5}")
_CENT = Decimal("0.01")


class DecisionError(ValueError):
    """A decision that is refused. `problems` lists every reason, each "field: what". load() also sets `obj` (the
    JSON object that was read, when it parsed) or `text` (the start of the file, when it did not), so a refusal can
    keep what was refused."""
    obj = None
    text = None

    def __init__(self, problems):
        self.problems = [problems] if isinstance(problems, str) else list(problems)
        super().__init__("; ".join(self.problems))


class DecisionMissing(DecisionError):
    """There is no decision file at the path."""


@dataclass(frozen=True)
class Decision:
    symbol: str
    entry: Decimal
    stop: Decimal
    target: Decimal
    reason: str
    inputs: tuple
    written_at: datetime
    raw: dict = field(repr=False, compare=False, default_factory=dict)

    def record(self):
        """The decision as written: a JSON-safe copy for the ledger."""
        return json.loads(json.dumps(self.raw))


class _Dup(ValueError):
    pass


def _pairs(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise _Dup(k)
        out[k] = v
    return out


def _constant(name):
    raise ValueError(f"{name} is not allowed")


def loads(text):
    """JSON text to an object, strictly: a key given twice or NaN/Infinity raises DecisionError."""
    try:
        return json.loads(text, object_pairs_hook=_pairs, parse_constant=_constant)
    except _Dup as e:
        raise DecisionError(f"decision: the key {e.args[0]!r} is given twice")
    except (ValueError, RecursionError) as e:
        raise DecisionError(f"decision: not valid JSON ({type(e).__name__})")


def load(path, now):
    """parse() of the JSON file at `path`. DecisionMissing when there is no file; DecisionError when it cannot be
    read, is over MAX_FILE_BYTES, or is not a valid decision."""
    try:
        with open(path, "rb") as f:
            raw = f.read(MAX_FILE_BYTES + 1)
    except FileNotFoundError:
        raise DecisionMissing("decision: there is no decision record at that path")
    except OSError as e:
        raise DecisionError(f"decision: the record cannot be read ({type(e).__name__})")
    if len(raw) > MAX_FILE_BYTES:
        raise DecisionError(f"decision: the record is over {MAX_FILE_BYTES} bytes")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise DecisionError("decision: the record is not UTF-8 text")
    try:
        obj = loads(text)
    except DecisionError as e:
        e.text = text[:2000]
        raise
    try:
        return parse(obj, now)
    except DecisionError as e:
        e.obj = obj
        raise


def _price(obj, name, problems):
    v = obj.get(name)
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v <= 0:
        problems.append(f"{name}: must be a number above 0")
        return None
    d = Decimal(repr(float(v)))
    if d != d.quantize(_CENT):
        problems.append(f"{name}: must be in whole cents")
        return None
    return d.quantize(_CENT)


def _instant(v, name, problems):
    if not isinstance(v, str):
        problems.append(f"{name}: must be an ISO 8601 time with a zone, as text")
        return None
    try:
        t = datetime.fromisoformat(v)
    except ValueError:
        problems.append(f"{name}: must be an ISO 8601 time with a zone")
        return None
    if t.tzinfo is None or t.utcoffset() is None:
        problems.append(f"{name}: must carry a zone (Z or an offset)")
        return None
    return t.astimezone(timezone.utc)


def _check_inputs(inputs, now, skew, problems):
    """The `inputs` list of a decision or a sell record: what the AI read, each with its time."""
    if not isinstance(inputs, list) or not 1 <= len(inputs) <= MAX_INPUTS:
        problems.append(f"inputs: must be a list of 1 to {MAX_INPUTS} things the AI read")
        return
    for i, x in enumerate(inputs):
        tag = f"inputs[{i}]"
        if not isinstance(x, dict) or set(x) != set(INPUT_KEYS):
            problems.append(f"{tag}: must be an object with exactly kind, ref and time")
            continue
        if x["kind"] not in INPUT_KINDS:
            problems.append(f"{tag}.kind: must be one of {list(INPUT_KINDS)}")
        if not isinstance(x["ref"], str) or not x["ref"].strip() or len(x["ref"]) > MAX_REF_CHARS:
            problems.append(f"{tag}.ref: must be text, 1 to {MAX_REF_CHARS} characters")
        t = _instant(x["time"], f"{tag}.time", problems)
        if t is not None and t > now + skew:
            problems.append(f"{tag}.time: is in the future")


def _check_reason(reason, problems):
    if not isinstance(reason, str) or not reason.strip():
        problems.append("reason: must be the AI's words, not empty")
    elif len(reason) > REASON_MAX_CHARS:
        problems.append(f"reason: must be at most {REASON_MAX_CHARS} characters")
    elif not all(c.isprintable() or c in "\n\t" for c in reason):
        problems.append("reason: must not hold control characters")


def parse(obj, now):
    """A valid Decision, or DecisionError naming every problem. `now` is an aware datetime."""
    if not isinstance(obj, dict):
        raise DecisionError("decision: must be one JSON object")
    problems = []
    for k in KEYS:
        if k not in obj:
            problems.append(f"{k}: is missing")
    for k in obj:
        if k not in KEYS:
            problems.append(f"{k}: is not a key of a decision")
    if problems:
        raise DecisionError(problems)
    skew = timedelta(seconds=FUTURE_SKEW_SECONDS)

    sym = obj["symbol"]
    if not isinstance(sym, str) or not _SYMBOL.fullmatch(sym):
        problems.append("symbol: must be 1 to 5 capital letters")
    entry, stop, target = (_price(obj, n, problems) for n in ("entry", "stop", "target"))
    if None not in (entry, stop, target):
        if not stop < entry:
            problems.append("levels: the stop must be below the entry")
        if not entry < target:
            problems.append("levels: the target must be above the entry")

    reason = obj["reason"]
    _check_reason(reason, problems)

    inputs = obj["inputs"]
    _check_inputs(inputs, now, skew, problems)

    written = _instant(obj["written_at"], "written_at", problems)
    if written is not None:
        if written > now + skew:
            problems.append("written_at: is in the future")
        elif now - written > timedelta(seconds=MAX_AGE_SECONDS):
            problems.append(f"written_at: is too old ({int((now - written).total_seconds())} s; write it just "
                            f"before the order, at most {MAX_AGE_SECONDS} s)")
    if problems:
        raise DecisionError(problems)
    return Decision(symbol=sym, entry=entry, stop=stop, target=target, reason=reason,
                    inputs=tuple(dict(x) for x in inputs), written_at=written, raw=json.loads(json.dumps(obj)))


# ---- the record of a sell (ADR-0062 item 2) --------------------------------------------------------------------------

SELL_KEYS = ("symbol", "reason", "cash_for", "inputs", "written_at")
NONE_YET = "none yet"            # cash_for when the cash is not for any trade yet


@dataclass(frozen=True)
class SellDecision:
    symbol: str
    reason: str
    cash_for: str                 # the symbol of the trade the cash is for, or NONE_YET
    inputs: tuple
    written_at: datetime
    raw: dict = field(repr=False, compare=False, default_factory=dict)

    def record(self):
        return json.loads(json.dumps(self.raw))


def parse_sell(obj, now):
    """A valid SellDecision, or DecisionError naming every problem: the position sold, the AI's own words for selling
    it, the trade the cash is for (a symbol, or "none yet"), what the AI read (as a buy's inputs), and when it was
    written. The result so far, in dollars and in R, is not the AI's to state: the order script works it out."""
    if not isinstance(obj, dict):
        raise DecisionError("decision: must be one JSON object")
    problems = []
    for k in SELL_KEYS:
        if k not in obj:
            problems.append(f"{k}: is missing")
    for k in obj:
        if k not in SELL_KEYS:
            problems.append(f"{k}: is not a key of a sell record")
    if problems:
        raise DecisionError(problems)
    sym = obj["symbol"]
    if not isinstance(sym, str) or not _SYMBOL.fullmatch(sym):
        problems.append("symbol: must be 1 to 5 capital letters")
    _check_reason(obj["reason"], problems)
    cash_for = obj["cash_for"]
    if not isinstance(cash_for, str) or not (cash_for == NONE_YET or _SYMBOL.fullmatch(cash_for)):
        problems.append(f'cash_for: must be the symbol of the trade the cash is for, or "{NONE_YET}"')
    _check_inputs(obj["inputs"], now, timedelta(seconds=FUTURE_SKEW_SECONDS), problems)
    written = _instant(obj["written_at"], "written_at", problems)
    if written is not None and written > now + timedelta(seconds=FUTURE_SKEW_SECONDS):
        problems.append("written_at: is in the future")
    if problems:
        raise DecisionError(problems)
    return SellDecision(symbol=sym, reason=obj["reason"], cash_for=cash_for,
                        inputs=tuple(dict(x) for x in obj["inputs"]), written_at=written,
                        raw=json.loads(json.dumps(obj)))


# ---- sizing (A7) -----------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Sizing:
    qty: int
    reasons: list                 # codes: "zero_qty", "position_cap", "cash_short"; empty when qty >= 1
    basis: Decimal                # the price the size was worked from: the entry, or the ask when it is higher
    risk_usd: Decimal             # dollars allowed at risk
    cap_usd: Decimal              # dollars allowed in the position
    risk_qty: int
    cap_qty: int
    cash_qty: int
    float_backoff: int            # shares taken off so the governor's own float arithmetic accepts the order
    notional: Decimal             # qty x basis


def _d(x):
    return Decimal(repr(float(x)))


def _floor(x):
    return max(0, int(x.to_integral_value(rounding=ROUND_FLOOR)))


def size_order(entry, stop, ask, equity, cash, effective_risk_usd, effective_max_position_usd, held_qty, derisk,
               cfg, limits):
    """Whole shares from the stop, all money in Decimal.

    risk dollars  = the smallest of the pot's effective risk ($10, $5 while de-risked) and risk_per_trade_pct of the
                    pot's current equity under the day-trading config and under the charter's limits (the governor's
                    own limb is on that equity, which is a few cents off the pot's $2,000 once it has traded).
    risk shares   = floor(risk dollars / (basis - stop)); basis is the entry, or the ask when the ask is higher.
    cap dollars   = the smaller of the pot's effective position cap ($500, $250 de-risked) and the governor's
                    max_position_pct of the pot's equity (halved by derisk_exposure_factor when de-risked).
    cap shares    = floor((cap dollars - held shares x basis) / basis).
    cash shares   = floor(cash / basis).
    qty           = the least of the three. Zero is a refusal, and `reasons` says which of the three was zero.
    Last, the governor's two float limbs (risk per trade, position cap) are worked in floats exactly as the governor
    works them, and shares come off until both pass: Decimal says a size is on the limit, and the governor's
    `100 * abs(3.0 - 2.9) > 10.0` says it is not (plan 29, footgun governor-float-risk). A correctly sized order
    must not be refused for that, so it is sized one share down instead (float_backoff).
    """
    basis = max(entry, ask) if ask is not None else entry
    eq = _d(equity)
    risk_usd = min(_d(effective_risk_usd), eq * _d(cfg.risk_per_trade_pct) / 100)
    if "risk_per_trade_pct" in limits:
        risk_usd = min(risk_usd, eq * _d(limits["risk_per_trade_pct"]) / 100)
    cap_pct = _d(limits["max_position_pct"])
    gov_cap = eq * cap_pct / 100 * (_d(cfg.derisk_exposure_factor) if derisk else Decimal(1))
    cap_usd = min(_d(effective_max_position_usd), gov_cap)
    per_share = basis - stop
    risk_qty = _floor(risk_usd / per_share) if per_share > 0 else 0
    held = _d(held_qty)
    cap_qty = _floor((cap_usd - held * basis) / basis)
    cash_qty = _floor(_d(max(0.0, cash)) / basis)
    qty = min(risk_qty, cap_qty, cash_qty)
    backoff = 0
    if qty > 0:
        e, px, sp = float(equity), float(entry), float(stop)
        pct = float(limits["risk_per_trade_pct"]) if "risk_per_trade_pct" in limits else None
        factor = float(cfg.derisk_exposure_factor)

        def governor_accepts(q):          # the governor's own expressions, in its own order of operations
            if pct is not None and q * abs(px - sp) * 1 > e * pct / 100:
                return False
            if (float(held_qty) + q) * px * 1 > e * float(limits["max_position_pct"]) / 100:
                return False
            if derisk and (float(held_qty) + q) * px * 1 > e * float(limits["max_position_pct"]) / 100 * factor:
                return False
            return True
        while qty > 0 and not governor_accepts(qty):
            qty, backoff = qty - 1, backoff + 1
    reasons = []
    if risk_qty == 0 or (qty == 0 and backoff):
        reasons.append("zero_qty")
    if cap_qty == 0:
        reasons.append("position_cap")
    if cash_qty == 0:
        reasons.append("cash_short")
    return Sizing(qty=qty, reasons=reasons, basis=basis, risk_usd=risk_usd, cap_usd=cap_usd, risk_qty=risk_qty,
                  cap_qty=cap_qty, cash_qty=cash_qty, float_backoff=backoff, notional=basis * qty)

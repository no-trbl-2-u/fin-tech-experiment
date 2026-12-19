"""The options spread decision record and the sizing of its order (spec 43, chunk 43.5, A5).

Thirteen keys exactly: underlying, kind, right, expiry, long_strike, short_strike, limit_net, target_net, stop_net,
exit_by, reason, inputs, written_at. The parser skeleton is copied from the other pots' decision modules (not
imported: their isolation tests bar a shared import): duplicate keys and NaN/Infinity refused, 64 KB cap, the reason
and inputs rules, written_at no older than 300 s and not in the future.

- kind matches the strikes: debit call long < short; debit put long > short; credit call long > short; credit put
  long < short. width = |long - short|.
- price order, dollars a share, whole cents, above 0: debit stop_net < limit_net < target_net <= width; credit (the
  prices are what the spread costs to buy back) target_net < limit_net < stop_net <= width. limit_net is the most
  paid (debit) or the least received (credit).
- expiry is cfg.expiry_min_days to cfg.expiry_max_days calendar days after today's New York date, inclusive;
  exit_by is on or after today and strictly before the expiry (calendar only; the order script checks market days).
- input kinds: bars, quote, chain, scan, clock (prices and volume only).

size_spread(...) gives the contracts: the most whole contracts whose most possible loss fits the three rooms.
Nothing here reads a file but load(), calls a broker or sends anything. No limit number lives in this file.
"""
import json
import math
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from decimal import ROUND_FLOOR, Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

from engine.governor import spread_key

KEYS = ("underlying", "kind", "right", "expiry", "long_strike", "short_strike", "limit_net", "target_net",
        "stop_net", "exit_by", "reason", "inputs", "written_at")
INPUT_KEYS = ("kind", "ref", "time")
INPUT_KINDS = ("bars", "quote", "chain", "scan", "clock")
MAX_AGE_SECONDS = 300
FUTURE_SKEW_SECONDS = 10
REASON_MAX_CHARS = 2000
MAX_INPUTS = 50
MAX_REF_CHARS = 200
MAX_FILE_BYTES = 64 * 1024
MAX_STRIKE_PLACES = 3
MAX_PRICE_PLACES = 2
CONTRACT_SHARES = 100
NY = ZoneInfo("America/New_York")
ROOT = Path(__file__).resolve().parent.parent.parent
DECISIONS_DIR = ROOT / "data" / "spreadtrade" / "decisions"
_UNDERLYING = re.compile(r"[A-Z]{1,5}")
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


class DecisionError(ValueError):
    """A decision that is refused. `problems` lists every reason, each "field: what". load() also sets `obj` (the
    JSON object that was read, when it parsed) or `text` (the start of the file, when it did not)."""
    obj = None
    text = None

    def __init__(self, problems):
        self.problems = [problems] if isinstance(problems, str) else list(problems)
        super().__init__("; ".join(self.problems))


class DecisionMissing(DecisionError):
    """There is no decision file at the path."""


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


def _day(v, name, problems):
    if not isinstance(v, str) or not _DATE.fullmatch(v):
        problems.append(f"{name}: must be a date, YYYY-MM-DD")
        return None
    try:
        return date.fromisoformat(v)
    except ValueError:
        problems.append(f"{name}: is not a real date")
        return None


def ny_date(now):
    """The New York calendar date of the aware instant `now`."""
    return now.astimezone(NY).date()


# ---- OCC symbols ------------------------------------------------------------------------------------------------

def _occ(root, expiry, right, strike):
    """The compact OCC symbol: ROOT + YYMMDD + C|P + strike x 1000 in 8 digits (the form engine.options.parse_occ
    reads). `strike` is a Decimal of at most 3 places."""
    return f"{root}{expiry:%y%m%d}{right[0].upper()}{int(strike * 1000):08d}"


@dataclass(frozen=True)
class SpreadDecision:
    underlying: str
    kind: str
    right: str
    expiry: date
    long_strike: Decimal
    short_strike: Decimal
    limit_net: Decimal
    target_net: Decimal
    stop_net: Decimal
    exit_by: date
    reason: str
    inputs: tuple
    written_at: object
    raw: dict = field(repr=False, compare=False, default_factory=dict)

    @property
    def width(self):
        return abs(self.long_strike - self.short_strike)

    @property
    def long_symbol(self):
        return _occ(self.underlying, self.expiry, self.right, self.long_strike)

    @property
    def short_symbol(self):
        return _occ(self.underlying, self.expiry, self.right, self.short_strike)

    @property
    def key(self):
        """The unit key, engine.governor.spread_key's."""
        return spread_key(self._order_fields())

    @property
    def max_loss_per_contract(self):
        """Dollars: debit, limit_net x 100; credit, (width - limit_net) x 100."""
        per_share = self.limit_net if self.kind == "debit" else self.width - self.limit_net
        return per_share * CONTRACT_SHARES

    def _order_fields(self):
        return {"underlying": self.underlying, "expiry": self.expiry.isoformat(), "right": self.right,
                "long_strike": float(self.long_strike), "short_strike": float(self.short_strike)}

    def order(self, qty, intent="open"):
        """The check_spread order dict for `qty` contracts."""
        return {"kind": "spread", "intent": intent, **self._order_fields(),
                "long_symbol": self.long_symbol, "short_symbol": self.short_symbol, "qty": qty,
                "net_side": self.kind, "net_price": float(self.limit_net), "order_type": "limit"}

    def record(self):
        """The decision as written: a JSON-safe copy for the ledger."""
        return json.loads(json.dumps(self.raw))


def decision_path(day, n, underlying, root=None):
    """data/spreadtrade/decisions/<NYdate>-<n>-<UNDERLYING>.json. `day` is a date."""
    if not isinstance(n, int) or isinstance(n, bool) or n < 1:
        raise ValueError("n must be a positive integer")
    if not isinstance(underlying, str) or not _UNDERLYING.fullmatch(underlying):
        raise ValueError("underlying must be 1 to 5 capital letters")
    return Path(root or DECISIONS_DIR) / f"{day.isoformat()}-{n}-{underlying}.json"


def _number(obj, name, places, problems, what):
    v = obj.get(name)
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v <= 0:
        problems.append(f"{name}: must be a number above 0")
        return None
    d = Decimal(repr(float(v)))
    if d.as_tuple().exponent < -places:
        problems.append(f"{name}: must be {what}, at most {places} decimal places")
        return None
    return d


def parse(source, now, cfg):
    """A valid SpreadDecision, or DecisionError naming every problem. `source` is a dict, JSON text or a Path of a
    file (a str starting with "{" is text; any other str is a path). `now` is an aware datetime."""
    if isinstance(source, Path):
        return load(source, now, cfg)
    if isinstance(source, str):
        if not source.lstrip().startswith("{"):
            return load(Path(source), now, cfg)
        if len(source.encode("utf-8")) > MAX_FILE_BYTES:
            raise DecisionError(f"decision: the record is over {MAX_FILE_BYTES} bytes")
        source = loads(source)
    return _parse_obj(source, now, cfg)


def _parse_obj(obj, now, cfg):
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

    und = obj["underlying"]
    if not isinstance(und, str) or not _UNDERLYING.fullmatch(und):
        problems.append("underlying: must be 1 to 5 capital letters")
    kind, right = obj["kind"], obj["right"]
    if kind not in ("debit", "credit"):
        problems.append("kind: must be debit or credit")
    if right not in ("call", "put"):
        problems.append("right: must be call or put")
    long_k = _number(obj, "long_strike", MAX_STRIKE_PLACES, problems, "a strike")
    short_k = _number(obj, "short_strike", MAX_STRIKE_PLACES, problems, "a strike")
    limit, target, stop = (_number(obj, n, MAX_PRICE_PLACES, problems, "whole cents")
                           for n in ("limit_net", "target_net", "stop_net"))

    width = None
    if long_k is not None and short_k is not None:
        if long_k == short_k:
            problems.append("strikes: long_strike and short_strike must differ")
        else:
            width = abs(long_k - short_k)
            if kind in ("debit", "credit") and right in ("call", "put"):
                long_below = (kind == "debit") == (right == "call")    # debit call, credit put: long < short
                if (long_k < short_k) != long_below:
                    problems.append(f"kind: a {kind} {right} spread needs the long strike "
                                    f"{'below' if long_below else 'above'} the short strike")
    if None not in (limit, target, stop) and kind in ("debit", "credit"):
        if kind == "debit":
            if not stop < limit:
                problems.append("prices: stop_net must be below limit_net")
            if not limit < target:
                problems.append("prices: limit_net must be below target_net")
            if width is not None and not target <= width:
                problems.append("prices: target_net must be at most the width")
        else:
            if not target < limit:
                problems.append("prices: target_net must be below limit_net")
            if not limit < stop:
                problems.append("prices: limit_net must be below stop_net")
            if width is not None and not stop <= width:
                problems.append("prices: stop_net must be at most the width")
        if width is not None and not limit < width:
            problems.append("prices: limit_net must be below the width")

    today = ny_date(now)
    expiry = _day(obj["expiry"], "expiry", problems)
    exit_by = _day(obj["exit_by"], "exit_by", problems)
    if expiry is not None:
        days = (expiry - today).days
        if not cfg.expiry_min_days <= days <= cfg.expiry_max_days:
            problems.append(f"expiry: must be {cfg.expiry_min_days} to {cfg.expiry_max_days} days after today "
                            f"({today.isoformat()}, New York), not {days}")
    if exit_by is not None:
        if exit_by < today:
            problems.append("exit_by: must be today or later (New York)")
        if expiry is not None and not exit_by < expiry:
            problems.append("exit_by: must be before the expiry")

    reason = obj["reason"]
    if not isinstance(reason, str) or not reason.strip():
        problems.append("reason: must be the AI's words, not empty")
    elif len(reason) > REASON_MAX_CHARS:
        problems.append(f"reason: must be at most {REASON_MAX_CHARS} characters")
    elif not all(c.isprintable() or c in "\n\t" for c in reason):
        problems.append("reason: must not hold control characters")

    inputs = obj["inputs"]
    if not isinstance(inputs, list) or not 1 <= len(inputs) <= MAX_INPUTS:
        problems.append(f"inputs: must be a list of 1 to {MAX_INPUTS} things the AI read")
    else:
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

    written = _instant(obj["written_at"], "written_at", problems)
    if written is not None:
        if written > now + skew:
            problems.append("written_at: is in the future")
        elif now - written > timedelta(seconds=MAX_AGE_SECONDS):
            problems.append(f"written_at: is too old ({int((now - written).total_seconds())} s; write it just "
                            f"before the order, at most {MAX_AGE_SECONDS} s)")
    if problems:
        raise DecisionError(problems)
    return SpreadDecision(underlying=und, kind=kind, right=right, expiry=expiry, long_strike=long_k,
                          short_strike=short_k, limit_net=limit, target_net=target, stop_net=stop, exit_by=exit_by,
                          reason=reason, inputs=tuple(dict(x) for x in inputs), written_at=written,
                          raw=json.loads(json.dumps(obj)))


HOLD_KEYS = ("unit", "reason", "inputs", "written_at")


def parse_hold(obj, now):
    """The checks of a hold note's words (spec 42, chunk 42.?osp-hold): a unit key, the AI's reason and what it read,
    each input with its time. DecisionError names every problem. Returns the inputs as a list of plain dicts."""
    if not isinstance(obj, dict) or set(obj) != set(HOLD_KEYS):
        raise DecisionError("hold: must be an object with exactly " + ", ".join(HOLD_KEYS))
    problems = []
    if not isinstance(obj["unit"], str) or not obj["unit"].strip() or len(obj["unit"]) > MAX_REF_CHARS:
        problems.append("unit: must be the held unit's key")
    reason = obj["reason"]
    if not isinstance(reason, str) or not reason.strip():
        problems.append("reason: must be the AI's words, not empty")
    elif len(reason) > REASON_MAX_CHARS:
        problems.append(f"reason: must be at most {REASON_MAX_CHARS} characters")
    elif not all(c.isprintable() or c in "\n\t" for c in reason):
        problems.append("reason: must not hold control characters")
    inputs = obj["inputs"]
    if not isinstance(inputs, list) or not 1 <= len(inputs) <= MAX_INPUTS:
        problems.append(f"inputs: must be a list of 1 to {MAX_INPUTS} things the AI read")
    else:
        skew = timedelta(seconds=FUTURE_SKEW_SECONDS)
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
    if problems:
        raise DecisionError(problems)
    return [dict(x) for x in inputs]


def load(path, now, cfg):
    """parse() of the JSON file at `path`. DecisionMissing when there is no file; DecisionError when it cannot be
    read, is over MAX_FILE_BYTES, is not UTF-8, has a duplicate key or NaN, or is not a valid decision."""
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
        return _parse_obj(obj, now, cfg)
    except DecisionError as e:
        e.obj = obj
        raise


# ---- sizing -----------------------------------------------------------------------------------------------------

def _d(x):
    return x if isinstance(x, Decimal) else Decimal(repr(float(x)))


def size_spread(decision, equity, open_risk_usd, free_cash, cfg, derisk_factor=1.0):
    """The most whole contracts whose most possible loss fits all three rooms, 0 when not even one fits:
    cfg.spread_max_loss_pct percent of equity x derisk_factor; cfg.spread_open_risk_pct percent of equity x
    derisk_factor, less open_risk_usd; and free_cash. Worked in Decimal, so an exact fit counts."""
    equity, open_risk, cash, f = _d(equity), _d(open_risk_usd), _d(free_cash), _d(derisk_factor)
    per = decision.max_loss_per_contract
    if per <= 0 or equity <= 0 or f <= 0:
        return 0
    rooms = (equity * _d(cfg.spread_max_loss_pct) / 100 * f,
             equity * _d(cfg.spread_open_risk_pct) / 100 * f - open_risk,
             cash)
    room = min(rooms)
    if room < per:
        return 0
    return int((room / per).to_integral_value(rounding=ROUND_FLOOR))

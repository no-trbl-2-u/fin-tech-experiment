"""The crypto day-trading decision record and the sizing of its order (spec 37, chunk 37.4, A4).

Same seven keys and checks as engine/daytrade/decision.py (copied, not imported: the stock track stays apart) (exactly the keys, duplicate keys and NaN refused, 64 KB
cap, reason and inputs rules, written_at no older than 300 s), except:
- symbol matches ^[A-Z0-9]{1,10}/USD$ (a coin against dollars).
- entry, stop, target: JSON numbers, finite, above 0, at most 10 decimal places (a coin may cost 0.00001234);
  stop < entry < target (long only).
- input kinds: bars, quote, news, scan, clock, trade, orderbook (no filing).
- path: data/cryptotrade/decisions/<UTC date>-<n>-<COIN>.json (decision_path).

size_order(entry, stop, equity, cash, cfg, asset) -> (qty Decimal, decided str). Nothing here reads a file but
load(), calls a broker or sends anything.
"""
import json
import math
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from decimal import ROUND_FLOOR, Decimal
from pathlib import Path

# The stock decision module's constants and helpers are copied, not imported: tests/test_daytrade_order.py bars any
# module outside engine/daytrade from importing engine.daytrade (the stock track stays apart), and the stock tests
# may not change. tests/test_crypto_trade_decision.py pins the shared numbers against the stock module.
KEYS = ("symbol", "entry", "stop", "target", "reason", "inputs", "written_at")
INPUT_KEYS = ("kind", "ref", "time")
INPUT_KINDS = ("bars", "quote", "news", "scan", "clock", "trade", "orderbook")
MAX_AGE_SECONDS = 300
FUTURE_SKEW_SECONDS = 10
REASON_MAX_CHARS = 2000
MAX_INPUTS = 50
MAX_REF_CHARS = 200
MAX_FILE_BYTES = 64 * 1024
MAX_PRICE_PLACES = 10
MAX_ORDER_NOTIONAL_USD = Decimal(200000)     # Alpaca: an order may not exceed $200k notional (ACCOUNT-FACTS)
ROOT = Path(__file__).resolve().parent.parent.parent
DECISIONS_DIR = ROOT / "data" / "cryptotrade" / "decisions"
_SYMBOL = re.compile(r"[A-Z0-9]{1,10}/USD")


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


@dataclass(frozen=True)
class Decision:
    symbol: str
    entry: Decimal
    stop: Decimal
    target: Decimal
    reason: str
    inputs: tuple
    written_at: object
    raw: dict = field(repr=False, compare=False, default_factory=dict)

    @property
    def coin(self):
        return self.symbol.split("/")[0]

    def record(self):
        """The decision as written: a JSON-safe copy for the ledger."""
        return json.loads(json.dumps(self.raw))


def decision_path(day, n, coin, root=None):
    """data/cryptotrade/decisions/<UTC date>-<n>-<COIN>.json. `day` is a date; `coin` is the base (BTC)."""
    if not isinstance(n, int) or isinstance(n, bool) or n < 1:
        raise ValueError("n must be a positive integer")
    if not isinstance(coin, str) or not re.fullmatch(r"[A-Z0-9]{1,10}", coin):
        raise ValueError("coin must be the base code, 1 to 10 capital letters or digits")
    return Path(root or DECISIONS_DIR) / f"{day.isoformat()}-{n}-{coin}.json"


def _price(obj, name, problems):
    v = obj.get(name)
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v <= 0:
        problems.append(f"{name}: must be a number above 0")
        return None
    d = Decimal(repr(float(v)))
    if d.as_tuple().exponent < -MAX_PRICE_PLACES:
        problems.append(f"{name}: must have at most {MAX_PRICE_PLACES} decimal places")
        return None
    return d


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
        problems.append("symbol: must be <COIN>/USD, the coin 1 to 10 capital letters or digits")
    entry, stop, target = (_price(obj, n, problems) for n in ("entry", "stop", "target"))
    if None not in (entry, stop, target):
        if not stop < entry:
            problems.append("levels: the stop must be below the entry")
        if not entry < target:
            problems.append("levels: the target must be above the entry")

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
    return Decision(symbol=sym, entry=entry, stop=stop, target=target, reason=reason,
                    inputs=tuple(dict(x) for x in inputs), written_at=written, raw=json.loads(json.dumps(obj)))


HOLD_KEYS = ("symbol", "reason", "inputs", "written_at")


def parse_hold(obj, now):
    """The checks of a hold note's words (spec 42, A9): a coin, the AI's reason and what it read, each input with its
    time. DecisionError names every problem. Returns the inputs as a list of plain dicts."""
    if not isinstance(obj, dict) or set(obj) != set(HOLD_KEYS):
        raise DecisionError("hold: must be an object with exactly " + ", ".join(HOLD_KEYS))
    problems = []
    if not isinstance(obj["symbol"], str) or not _SYMBOL.fullmatch(obj["symbol"]):
        problems.append("symbol: must be <COIN>/USD, the coin 1 to 10 capital letters or digits")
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


def load(path, now):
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
        return parse(obj, now)
    except DecisionError as e:
        e.obj = obj
        raise


# ---- sizing -----------------------------------------------------------------------------------------------------

def _d(x):
    return x if isinstance(x, Decimal) else Decimal(repr(float(x)))


def _floor_to(x, step):
    return (x / step).to_integral_value(rounding=ROUND_FLOOR) * step


def size_order(entry, stop, equity, cash, cfg, asset):
    """(qty, decided): the coin quantity as a Decimal and the limit that decided it. Money in, quantity out.

    qty = the least of risk_usd(equity)/(entry-stop) ("risk"), max_position_usd(equity)/entry ("position_cap"),
    cash/entry ("cash": the buy fee comes out of the coin, so dollars spent = qty x entry) and $200,000/entry
    ("order_cap": capped there, not refused). Then floored to the asset's min_trade_increment and to
    cfg.quantity_decimals. `decided` names the limit when qty > 0. qty is 0 with a refusal code when: "bad_levels"
    (stop not below entry), "zero_qty" (a limit left nothing after flooring, or cash is 0), "below_min_order_size"
    (under asset.min_order_size), "below_min_notional" (qty x entry under cfg.min_order_notional_usd).
    `asset` is a coins.CoinSpec."""
    entry, stop, equity, cash = _d(entry), _d(stop), _d(equity), _d(cash)
    zero = Decimal(0)
    if not (0 < stop < entry) or equity <= 0:
        return zero, "bad_levels"
    limits = (("risk", _d(cfg.risk_usd(float(equity))) / (entry - stop)),
              ("position_cap", _d(cfg.max_position_usd(float(equity))) / entry),
              ("cash", max(zero, cash) / entry),
              ("order_cap", MAX_ORDER_NOTIONAL_USD / entry))
    decided, raw = min(limits, key=lambda kv: kv[1])      # a tie goes to the first named
    qty = _floor_to(raw, asset.min_trade_increment)
    qty = _floor_to(qty, Decimal(1).scaleb(-cfg.quantity_decimals))
    if qty <= 0:
        return zero, "zero_qty"
    if qty < asset.min_order_size:
        return zero, "below_min_order_size"
    if qty * entry < _d(cfg.min_order_notional_usd):
        return zero, "below_min_notional"
    return qty, decided

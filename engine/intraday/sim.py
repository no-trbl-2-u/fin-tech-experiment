"""The opening-range replay for one stock-day (spec 29, chunk 29.5, A8, A9, D120).

Pure code: made-up or stored 5-minute bars in, one trade or one counted skip out. No costs, sizing or
governor here (29.6). Bars are a dict of bar start time (New York `datetime.time`, on the 5-minute grid) to
`Bar`; a slot with no key is a missing bar and fills nothing.

The rule (docs/experiments/intraday-orb-test-2026-12-08.md): the range is the first 5, 15 or 30 minutes; the
trigger is the first bar after it that closes above the range high and closes inside the entry window; entry
is the next bar's open; the stop is the range midpoint rounded down to the cent; the target is entry plus
T x (entry - stop). One trade per stock per day: a trigger that cannot trade ends the day for that stock.

Exit order inside a bar (D?hd-exit-order): the open is checked first. An open below the stop fills at the open; an
open at or above the target fills at the target; only a bar that opens between the two applies stop first.

Defaults taken where the spec is silent: a missing entry bar ends the day with no trade (counted); the entry
bar's own high and low count towards the stop and target; at the flat bar only its open is used.
"""
import math
from collections import Counter, namedtuple
from decimal import ROUND_FLOOR, Decimal

from engine.intraday import clock

Bar = namedtuple("Bar", "open high low close")
# The day's shape (spec 36, chunk 36.4): the bar slots, the range's slots, the first slot, the flat slot, whether a bar
# may trigger, and how a stop price is rounded down. `None` everywhere below means the New York one (`ny_shape`).
DayShape = namedtuple("DayShape", "slots range_slots first flat range_minutes trigger_allowed floor_stop")
Trade = namedtuple("Trade", "entry_time entry stop target exit_time exit outcome")
DayResult = namedtuple("DayResult", "trade skip")

TARGET_RS = (1, 2)
MIN_STOP_FRACTION = Decimal("0.0005")         # a stop closer than 0.05% of the entry price is not traded

# outcomes
STOP, TARGET, GAP_STOP, FLAT, FLAT_MISSING_BAR = "stop", "target", "gap_stop", "flat", "flat_missing_bar"
OUTCOMES = (TARGET, STOP, GAP_STOP, FLAT, FLAT_MISSING_BAR)
# skips (a day with no trade for the stock; each is counted)
NO_OPEN_BAR = "no_open_bar"
RANGE_BAR_MISSING = "range_bar_missing"
NO_TRIGGER = "no_trigger"
ENTRY_BAR_MISSING = "entry_bar_missing"
ENTRY_AT_OR_BELOW_STOP = "entry_at_or_below_stop"
STOP_TOO_TIGHT = "stop_too_tight"
SKIPS = (NO_OPEN_BAR, RANGE_BAR_MISSING, NO_TRIGGER, ENTRY_BAR_MISSING, ENTRY_AT_OR_BELOW_STOP, STOP_TOO_TIGHT)


class SimError(ValueError):
    """Bad bars or settings. Nothing is simulated."""


def _dec(x):
    return Decimal(repr(x))                              # the price as written, not its binary expansion


def _floor_cent(x):
    return float(x.quantize(Decimal("0.01"), rounding=ROUND_FLOOR))


def ny_shape(close, range_minutes):
    """The New York day of a stock: 09:30 open, the first 5, 15 or 30 minutes as the range, `close` 16:00 or 13:00."""
    try:
        range_slots = clock.range_slots(range_minutes)
        slots = clock.slots(close)
        flat = clock.flat_time(close)
    except clock.ClockError as e:
        raise SimError(str(e)) from None
    return DayShape(slots, range_slots, clock.OPEN, flat, range_minutes,
                    lambda slot: clock.trigger_allowed(slot, close), _floor_cent)


def _check_bars(bars, close, shape=None):
    valid = set(shape.slots if shape is not None else clock.slots(close))
    for slot, b in bars.items():
        if slot not in valid:
            raise SimError(f"bar {slot} is not a 5-minute slot of a day closing {close}" if shape is None
                           else f"bar {slot} is not a 5-minute slot of this day")
        if not isinstance(b, Bar) or not all(isinstance(x, (int, float)) and math.isfinite(x) for x in b):
            raise SimError(f"bar {slot}: not four finite numbers")
        if min(b) <= 0:
            raise SimError(f"bar {slot}: prices must be positive")
        if b.high < max(b.open, b.close, b.low) or b.low > min(b.open, b.close, b.high):
            raise SimError(f"bar {slot}: high and low do not hold the open and close")


def simulate_day(bars, close, range_minutes, target_r, day_shape=None):
    """Replay one stock on one session. Returns DayResult(trade, skip): exactly one of the two is not None.

    `day_shape` (a DayShape) replaces the New York day: the crypto replay passes its UTC day and `close` is not read.
    Without it nothing changes from the stock replay."""
    if target_r not in TARGET_RS:
        raise SimError(f"target must be one of {TARGET_RS} R, not {target_r}")
    if day_shape is None:
        shape = ny_shape(close, range_minutes)
    else:
        shape = day_shape
        if shape.range_minutes != range_minutes:
            raise SimError(f"range of {range_minutes} minutes does not match the day shape's {shape.range_minutes}")
    range_slots, slots = shape.range_slots, shape.slots
    _check_bars(bars, close, day_shape)

    if shape.first not in bars:
        return DayResult(None, NO_OPEN_BAR)
    if any(s not in bars for s in range_slots):
        return DayResult(None, RANGE_BAR_MISSING)
    high = max(bars[s].high for s in range_slots)
    low = min(bars[s].low for s in range_slots)
    stop = shape.floor_stop((_dec(high) + _dec(low)) / 2)      # exact midpoint, then floor

    after = slots[len(range_slots):]
    for i, slot in enumerate(after):
        b = bars.get(slot)
        if b is None or not shape.trigger_allowed(slot) or not b.close > high:
            continue
        # the first qualifying bar is the only trigger: whatever happens next, the stock is done for the day
        if i + 1 >= len(after):
            return DayResult(None, ENTRY_BAR_MISSING)
        entry_slot = after[i + 1]
        eb = bars.get(entry_slot)
        if eb is None:
            return DayResult(None, ENTRY_BAR_MISSING)
        entry = eb.open
        if _dec(entry) <= _dec(stop):
            return DayResult(None, ENTRY_AT_OR_BELOW_STOP)
        if _dec(entry) - _dec(stop) < MIN_STOP_FRACTION * _dec(entry):
            return DayResult(None, STOP_TOO_TIGHT)
        target = float(_dec(entry) + Decimal(str(target_r)) * (_dec(entry) - _dec(stop)))   # exact, then to float
        return DayResult(_exit(bars, slots, close, entry_slot, entry, stop, target, shape.flat), None)
    return DayResult(None, NO_TRIGGER)


def _exit(bars, slots, close, entry_slot, entry, stop, target, flat=None):
    if flat is None:
        flat = clock.flat_time(close)
    last_close = None
    target_d = _dec(target)                               # compare bars to the target as written, like the stop
    for slot in slots[slots.index(entry_slot):]:
        b = bars.get(slot)
        if slot == flat:
            if b is None:
                return Trade(entry_slot, entry, stop, target, *last_close, FLAT_MISSING_BAR)
            if b.open <= stop:
                return Trade(entry_slot, entry, stop, target, slot, b.open, GAP_STOP if b.open < stop else STOP)
            if _dec(b.open) >= target_d:
                return Trade(entry_slot, entry, stop, target, slot, target, TARGET)
            return Trade(entry_slot, entry, stop, target, slot, b.open, FLAT)
        if b is None:
            continue                                     # a missing bar fills nothing
        if b.open < stop:
            return Trade(entry_slot, entry, stop, target, slot, b.open, GAP_STOP)
        if _dec(b.open) >= target_d:                             # the open comes first: an open at or above the target
            return Trade(entry_slot, entry, stop, target, slot, target, TARGET)   # fills at it, whatever the low
        if b.low <= stop:                                # stop first only when the open is between the two
            return Trade(entry_slot, entry, stop, target, slot, stop, STOP)
        if _dec(b.high) >= target_d:
            return Trade(entry_slot, entry, stop, target, slot, target, TARGET)
        last_close = (slot, b.close)
    raise SimError("no flat bar reached")                 # unreachable: the flat slot ends the loop


def tally(results):
    """Counts of trades and of each skip reason over DayResults, every key present."""
    c = Counter({k: 0 for k in SKIPS})
    c["trades"] = 0
    for r in results:
        if r.trade is not None:
            c["trades"] += 1
        else:
            c[r.skip] += 1
    return dict(c)


# --- costs, sizing and the governor (spec 29, chunk 29.6, A10, D119, D121) -------------------------------------
#
# Each fill pays the larger of config/costs.yaml's equity costs and config/intraday_costs.yaml, key by key, at
# a multiplier of 1 or 2. Shares are whole, from equity x risk over the stop distance, cut to the position cap
# of the limits file, then to the cash left after the buy's costs. The order carries its stop and goes through
# engine.governor.check with the limits the caller loaded (engine.governor.load_limits); this module never
# opens or writes config/limits.yaml. A refusal or a 0-share size is counted, never retried. Account size and
# risk have no default anywhere here. Money is compared in Decimal so a boundary cannot flip on float noise.
# No day-trade cap is built (ADR-0047: the owner chose none).
import copy  # noqa: E402
import os  # noqa: E402

from engine import broker as _broker  # noqa: E402
from engine import governor as _governor  # noqa: E402

CostSet = namedtuple("CostSet", "half_spread_bps slippage_bps commission_usd multiplier")
RunSettings = namedtuple("RunSettings", "account_size risk_pct cost_multiplier")
OrderResult = namedtuple("OrderResult", "order shares skip decision")

COST_MULTIPLIERS = (1, 2)
RISK_SETTINGS = (Decimal("0.5"), Decimal("0.25"))   # percent of equity; the pass mark reads 0.5
ATTEMPT_RISK = Decimal("0.5")                       # only this setting is an attempt (ADR-0047 term 8)
ZERO_SHARES = "zero_shares"
GOVERNOR_REFUSED = "governor_refused"
ORDER_SKIPS = (ZERO_SHARES, GOVERNOR_REFUSED)
_BPS = Decimal(10_000)


def _decimal(x, name):
    """A finite number, a numeric string or a Decimal as a Decimal; never a bool."""
    if isinstance(x, bool) or x is None:
        raise SimError(f"{name} must be a number")
    try:
        d = Decimal(repr(x)) if isinstance(x, float) else Decimal(x)
    except Exception:
        raise SimError(f"{name} must be a number") from None
    if not d.is_finite():
        raise SimError(f"{name} must be finite")
    return d


def _multiplier(m):
    if isinstance(m, bool) or not isinstance(m, int) or m not in COST_MULTIPLIERS:
        raise SimError(f"cost multiplier must be one of {COST_MULTIPLIERS}, not {m!r}")
    return m


def load_costs(costs_path, intraday_path, multiplier):
    """The fill costs: per key the larger of `costs_path` and `intraday_path`, times `multiplier` (1 or 2)."""
    m = _multiplier(multiplier)
    try:
        base = _broker.load_costs(costs_path)
        import yaml
        with open(intraday_path, encoding="utf-8") as f:
            own = yaml.safe_load(f)
        if not isinstance(own, dict):
            raise SimError("intraday costs must be a mapping")
        merged = copy.deepcopy(base)
        for k in _broker.SCALED_KEYS:
            if k not in own:
                raise SimError(f"missing intraday cost key: {k}")
            merged[k] = max(base[k], _broker._fnn(own[k], k))
        scaled = _broker.scale_costs(merged, m)
    except (_broker.BrokerError, OSError, ValueError, ImportError) as e:
        raise SimError(f"cannot load intraday costs: {e}") from None
    return CostSet(*(_decimal(scaled[k], k) for k in _broker.SCALED_KEYS), m)


def fill_price(side, price, costs):
    """The price paid or received: a buy pays (half spread + slippage) bps above `price`, a sell that far below."""
    if side not in ("buy", "sell"):
        raise SimError(f"side must be buy or sell, not {side!r}")
    p = _decimal(price, "price")
    if p <= 0:
        raise SimError("price must be positive")
    adj = (costs.half_spread_bps + costs.slippage_bps) / _BPS
    return p * (1 + adj) if side == "buy" else p * (1 - adj)


def run_settings(account_size, risk_pct, cost_multiplier):
    """The run's account, risk setting and cost multiplier. No default: a run without them does not start."""
    acct = _decimal(account_size, "account size")
    if acct <= 0:
        raise SimError("account size must be positive")
    risk = _decimal(risk_pct, "risk")
    if risk not in RISK_SETTINGS:
        raise SimError(f"risk must be one of {[str(r) for r in RISK_SETTINGS]} percent, not {risk_pct!r}")
    return RunSettings(acct, risk.normalize(), _multiplier(cost_multiplier))


def _result_header(self):
    """What a result starts with. A 0.25% run says `attempt: false` and carries no attempt-line field."""
    return {"attempt": self.risk_pct == ATTEMPT_RISK, "risk_pct": float(self.risk_pct),
            "cost_multiplier": self.cost_multiplier}


RunSettings.result_header = _result_header


def size_shares(entry, stop, equity, risk_pct, cash, max_position_pct):
    """Whole shares: floor(equity x risk / (entry - stop)), cut to the position cap and to the cash."""
    e, s = _decimal(entry, "entry"), _decimal(stop, "stop")
    eq, cs = _decimal(equity, "equity"), _decimal(cash, "cash")
    risk, cap = _decimal(risk_pct, "risk"), _decimal(max_position_pct, "max_position_pct")
    if e <= 0 or s <= 0 or eq <= 0 or risk <= 0 or cap <= 0 or s >= e:
        return 0
    by_risk = int(eq * risk / 100 / (e - s))
    by_cap = int(eq * cap / 100 / e)
    by_cash = int(max(cs, Decimal(0)) / e)
    return max(0, min(by_risk, by_cap, by_cash))


def plan_order(symbol, entry, stop, settings, costs, equity, cash, orders_today, extra_state, limits):
    """Size one buy from its stop and ask the governor. Returns OrderResult(order, shares, skip, decision).

    `skip` is None for an order the governor passed, ZERO_SHARES (no order made) or GOVERNOR_REFUSED (the order
    is returned with the decision's reasons). `extra_state` holds the governor's other account fields
    (today_loss_usd, cumulative_loss_usd, peak_equity, derisk, halt_latched), {} when none. Nothing is retried.
    """
    shares = size_shares(entry, stop, equity, settings.risk_pct, cash, limits["max_position_pct"])
    if shares > 0:                       # the cash must also pay the buy's costs: whole shares, rounded down
        pay = fill_price("buy", entry, costs)
        left = _decimal(cash, "cash") - costs.commission_usd
        shares = max(0, min(shares, int(left / pay))) if left > 0 else 0
    if shares == 0:
        return OrderResult(None, 0, ZERO_SHARES, None)
    order = {"symbol": symbol, "asset_class": "us_equity", "side": "buy", "qty": shares,
             "est_price": float(entry), "order_type": "market", "stop_price": float(stop)}
    state = {"equity": float(equity), "cash": float(cash), "positions": {}, "cumulative_loss_usd": 0,
             "today_loss_usd": 0, "orders_today": orders_today}
    state.update(extra_state)
    decision = _governor.check(order, state, limits)
    return OrderResult(order, shares, None if decision.allowed else GOVERNOR_REFUSED, decision)


def tally_orders(results):
    """Counts of orders that passed and of each order skip, every key present."""
    c = {"orders": 0, ZERO_SHARES: 0, GOVERNOR_REFUSED: 0}
    for r in results:
        c["orders" if r.skip is None else r.skip] += 1
    return c

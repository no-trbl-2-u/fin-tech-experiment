"""The written rule of the options spread past-data test (plan 44, chunk 44.9, A9; D?ost-rule).

Pure code: bars up to a date in, a decision out. It reads no file, writes nothing and holds no state. A decision on day T
reads only bars dated on or before T (`decide` and `exit_decisions` cut their input at T themselves); the session calendar
they take holds dates only, never a price.

The rule (plan 44, Design item 7), each number below a field of `Params` with the spec's value:
- On the last session of each week, for each ETF: up when the close is above its 50-day average (the 50 closes ending
  on T), else down. Orders fill at the next session's open (the runner does that).
- Version C (credit): up, sell the put whose delta is nearest 0.30 and buy the put one width lower; down, the same
  with calls and the bought call one width higher.
- Version D (debit): up, buy the call nearest the money and sell the call one width higher; down, the same with puts
  and the sold put one width lower.
- Expiry: the Friday nearest 30 calendar days ahead of T, from 21 to 42 days. Strikes on a $1 grid.
- Width: the widest whole dollar whose most possible loss for one contract fits the room (5% of equity, passed in).
- Exit: at half the most possible gain; at a loss of half the most possible loss; or when 5 sessions or fewer remain
  between T and the expiry date.

Readings the spec leaves open (listed in the chunk's report; each is a field of `Params` or a line here):
- A price at T is the model's: Black-Scholes at the close of T, the volatility `engine.options` uses (the realised
  volatility of the last `vol_window_days` closes through T, raised by the volatility premium), rate `rate` (0). Delta,
  the width and the exit marks all use it. These are mids: the costs are the broker's.
- "Nearest the money" is the whole-dollar strike nearest the close (a half rounds up).
- Delta of a put is read as its size (a put of delta -0.30 is "0.30").
- A spread whose model net mid is not above 0 and below its width is not opened.
- The days to expiry are counted from T (the signal day), not from the fill day.
"""
import math
from dataclasses import dataclass
from datetime import date, timedelta

from engine import options as opt

VERSIONS = ("C", "D")
KIND = {"C": "credit", "D": "debit"}
MAX_WIDTH = 50                      # a bound for the width search only; the 5% room stops it long before


class RuleError(ValueError):
    """An input the rule refuses."""


@dataclass(frozen=True)
class Params:
    version: str                    # "C" (credit) or "D" (debit)
    trend_days: int = 50
    target_days: int = 30
    min_days: int = 21
    max_days: int = 42
    delta: float = 0.30             # version C's sold leg
    gain_frac: float = 0.5          # exit at this share of the most possible gain
    loss_frac: float = 0.5          # exit at this share of the most possible loss
    exit_sessions: int = 5          # exit when this many sessions or fewer remain before the expiry date
    vol_window_days: int = 60       # the model's (config/options.yaml)
    vol_premium: float = 0.01425
    vol_premium_kind: str = "add"
    rate: float = 0.0

    def __post_init__(self):
        if self.version not in VERSIONS:
            raise RuleError(f"version must be one of {VERSIONS}")
        for k in ("trend_days", "target_days", "min_days", "max_days", "exit_sessions", "vol_window_days"):
            v = getattr(self, k)
            if isinstance(v, bool) or not isinstance(v, int) or v < 1:
                raise RuleError(f"{k} must be a whole number, 1 or more")
        if not 0 < self.delta < 1:
            raise RuleError("delta must be between 0 and 1")
        if not (self.min_days <= self.target_days <= self.max_days):
            raise RuleError("expiry days must satisfy min_days <= target_days <= max_days")
        for k in ("gain_frac", "loss_frac"):
            if not 0 < getattr(self, k) <= 1:
                raise RuleError(f"{k} must be in (0, 1]")

    @property
    def kind(self):
        return KIND[self.version]

    @property
    def min_closes(self):
        """Closes needed on T: the model's volatility window and its one extra close, and the trend average."""
        return max(self.trend_days, self.vol_window_days + 1)


def params_from_options(version, options_cfg, **kw):
    """`Params` with the model's numbers read from an options config (config/options.yaml's shape)."""
    return Params(version=version, vol_window_days=options_cfg["vol_window_days"],
                  vol_premium=options_cfg["vol_premium"], vol_premium_kind=options_cfg["vol_premium_kind"], **kw)


@dataclass(frozen=True)
class OpenDecision:
    underlying: str
    version: str
    kind: str                       # "credit" | "debit"
    right: str                      # "call" | "put"
    expiry: date
    long_strike: float
    short_strike: float
    width: float
    net_mid: float                  # a share, the model's, at the close of the signal day
    max_loss_per_contract: float    # dollars, at that net mid
    signal_date: date
    trend: str                      # "up" | "down"

    @property
    def long_symbol(self):
        return occ_symbol(self.underlying, self.expiry, self.right, self.long_strike)

    @property
    def short_symbol(self):
        return occ_symbol(self.underlying, self.expiry, self.right, self.short_strike)


@dataclass(frozen=True)
class ExitDecision:
    unit: str
    reason: str                     # "stop" | "target" | "time"
    pnl_per_share: float            # at the model mid
    signal_date: date


def occ_symbol(root, expiry, right, strike):
    """The compact OCC symbol of a contract; the strike is on the $1 grid or any thousandth."""
    return f"{root}{expiry:%y%m%d}{'C' if right == 'call' else 'P'}{int(round(strike * 1000)):08d}"


def last_session_of_week(today, next_session):
    """True when `today` is the last session of its ISO week: the next session (None: the calendar ends) is in a later week."""
    if next_session is None:
        return True
    return next_session.isocalendar()[:2] != today.isocalendar()[:2]


def pick_expiry(today, params):
    """The Friday whose distance from `today` is nearest `target_days`, among those `min_days` to `max_days` away (the
    earlier one on a tie); None when no Friday is in range."""
    best = None
    for n in range(params.min_days, params.max_days + 1):
        d = today + timedelta(days=n)
        if d.weekday() != 4:
            continue
        key = (abs(n - params.target_days), n)
        if best is None or key < best[0]:
            best = (key, d)
    return None if best is None else best[1]


def _upto(bars, today):
    out = [b for b in bars if b.date <= today]
    if not out or out[-1].date != today:
        raise RuleError(f"no bar on {today}")
    return out


def _vol(closes, params):
    return opt.premium_vol(opt.realised_vol(closes, params.vol_window_days), params.vol_premium, params.vol_premium_kind)


def model_mid(right, spot, strike, today, expiry, vol, rate=0.0):
    """The model's price a share of one option at `spot` on `today` (right "call"/"put")."""
    years = opt.years_to_expiry(today, expiry)
    r = "C" if right == "call" else "P"
    if years <= 0:
        return opt.intrinsic(r, spot, strike)
    return opt.bs_price(r, spot, float(strike), years, rate, vol)


def delta_of(right, spot, strike, years, rate, vol):
    """Black-Scholes delta of one option: N(d1) for a call, N(d1) - 1 for a put."""
    if years <= 0 or vol <= 0:
        raise RuleError("delta needs time and volatility")
    d1 = (math.log(spot / strike) + (rate + 0.5 * vol * vol) * years) / (vol * math.sqrt(years))
    n = 0.5 * math.erfc(-d1 / math.sqrt(2.0))
    return n if right == "call" else n - 1.0


def trend_of(closes, params):
    """"up" when the last close is above the mean of the last `trend_days` closes, else "down"."""
    window = closes[-params.trend_days:]
    return "up" if closes[-1] > sum(window) / len(window) else "down"


def _short_strike_for_delta(right, spot, years, vol, params):
    """The $1-grid strike whose |delta| is nearest `params.delta` (a put at or below the close, a call at or above it);
    the one nearer the money on a tie."""
    lo, hi = max(1, int(spot * 0.5)), int(spot * 1.5) + 1
    best = None
    for k in range(lo, hi + 1):
        if (right == "put" and k > spot) or (right == "call" and k < spot):
            continue
        d = abs(delta_of(right, spot, k, years, params.rate, vol))
        key = (round(abs(d - params.delta), 12), abs(k - spot))
        if best is None or key < best[0]:
            best = (key, k)
    if best is None:
        raise RuleError("no strike on the grid")
    return best[1]


def _legs(params, right, anchor, w):
    """(long_strike, short_strike) for a width `w`: credit, the sold strike is the anchor and the bought one `w` further
    out; debit, the bought strike is the anchor and the sold one `w` further out."""
    out = anchor - w if right == "put" else anchor + w         # w further from the money, on the side of the right
    if params.kind == "credit":
        return out, anchor
    return anchor, (anchor + w if right == "call" else anchor - w)


def _net(params, right, spot, today, expiry, vol, long_k, short_k):
    lm = model_mid(right, spot, long_k, today, expiry, vol, params.rate)
    sm = model_mid(right, spot, short_k, today, expiry, vol, params.rate)
    return (lm - sm) if params.kind == "debit" else (sm - lm)


def decide(symbol, bars, today, params, room_usd, week_end=None):
    """This week's decision for one ETF on `today`: an `OpenDecision`, or None.

    `bars` is the ETF's daily bars (any that are later than `today` are ignored: they are cut before anything is read).
    `room_usd` is the most one spread may lose, in dollars (5% of equity, halved under de-risk). `week_end` is whether
    `today` is the last session of its week (give it with `last_session_of_week`); None reads it as True, so a caller
    that has already picked the day need not. None is returned for any of: too few closes, no Friday in range, a spread not worth opening, no width that fits."""
    if week_end is False:
        return None
    if not isinstance(room_usd, (int, float)) or isinstance(room_usd, bool) or not math.isfinite(room_usd) or room_usd <= 0:
        return None
    seen = _upto(bars, today)
    closes = [b.close for b in seen]
    if len(closes) < params.min_closes:
        return None
    expiry = pick_expiry(today, params)
    if expiry is None:
        return None
    spot = closes[-1]
    vol = _vol(closes, params)
    years = opt.years_to_expiry(today, expiry)
    if vol <= 0 or years <= 0:
        return None
    trend = trend_of(closes, params)
    right = ("put" if trend == "up" else "call") if params.kind == "credit" else ("call" if trend == "up" else "put")
    if params.kind == "credit":
        anchor = _short_strike_for_delta(right, spot, years, vol, params)
    else:
        anchor = int(math.floor(spot + 0.5))
    chosen = None
    for w in range(1, MAX_WIDTH + 1):
        long_k, short_k = _legs(params, right, anchor, w)
        if min(long_k, short_k) <= 0:
            break
        net = _net(params, right, spot, today, expiry, vol, long_k, short_k)
        if not 0 < net < w:
            break               # a spread the model cannot price inside 0 and its width is not opened
        loss = (net if params.kind == "debit" else w - net) * opt.MULTIPLIER
        if loss > room_usd:
            break               # the loss grows with the width, so the widest that fits is the last one that did
        chosen = (w, long_k, short_k, net, loss)
    if chosen is None:
        return None
    w, long_k, short_k, net, loss = chosen
    return OpenDecision(underlying=symbol, version=params.version, kind=params.kind, right=right, expiry=expiry,
                        long_strike=float(long_k), short_strike=float(short_k), width=float(w), net_mid=net,
                        max_loss_per_contract=loss, signal_date=today, trend=trend)


def sessions_left(today, expiry, calendar):
    """The sessions of `calendar` (dates only) after `today`, up to and including `expiry`."""
    return sum(1 for d in calendar if today < d <= expiry)


def exit_decisions(units, bars_by_symbol, today, calendar, params):
    """The exits due on `today` for the open units (`SimBroker.spread_units()` shape: key -> dict with underlying, expiry
    text, right, long_strike, short_strike, net_side, width, entry_net). Returns a list of `ExitDecision`, in unit-key order.

    A unit exits when its model value has gained `gain_frac` of the most it could gain ("target"), when it has lost
    `loss_frac` of the most it could lose ("stop"), or when `exit_sessions` or fewer sessions of `calendar` remain
    after `today` up to the expiry date ("time"); stop is read first, then target, then time. Only bars dated on or
    before `today` are read."""
    out = []
    for key in sorted(units):
        u = units[key]
        expiry = date.fromisoformat(u["expiry"])
        seen = _upto(bars_by_symbol[u["underlying"]], today)
        closes = [b.close for b in seen]
        spot = closes[-1]
        width, entry = float(u["width"]), float(u["entry_net"])
        credit = u["net_side"] == "credit"
        try:
            vol = _vol(closes, params)
            lm = model_mid(u["right"], spot, u["long_strike"], today, expiry, vol, params.rate)
            sm = model_mid(u["right"], spot, u["short_strike"], today, expiry, vol, params.rate)
        except opt.OptionsError:
            continue
        pnl = (entry - (sm - lm)) if credit else ((lm - sm) - entry)
        max_gain = entry if credit else width - entry
        max_loss = width - entry if credit else entry
        reason = None
        if pnl <= -params.loss_frac * max_loss:
            reason = "stop"
        elif pnl >= params.gain_frac * max_gain:
            reason = "target"
        elif sessions_left(today, expiry, calendar) <= params.exit_sessions:
            reason = "time"
        if reason:
            out.append(ExitDecision(key, reason, pnl, today))
    return out

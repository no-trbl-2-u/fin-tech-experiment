"""Control strategies and the order runner (ROADMAP build order step 5).

A strategy is a small object: target_weights(bars, ctx) -> {symbol: weight}.
`bars` is whatever the ClockGate showed (never the full series); ctx says whether
the latest visible bar is the last session of its month (calendar knowledge from
the runner, not price data). Weights are fractions of equity, 0 <= w, sum <= 1
(long only, no leverage).

- BuyAndHold(symbol): weight 1.0 always.
- TrendSMA(symbol, months=10): Faber rule. At each month-end close, hold if close is
  above the simple average of the last `months` month-end closes (that one included),
  else cash. Stateless: the weight comes from the last COMPLETED month-end, so between
  month-ends it is unchanged and the trade happens at the next session's open. With
  fewer than `months` completed month-ends the answer is cash.
  Limit: a month whose true last session is missing from the data uses its last
  available bar. A calendar month with no bar at all inside the `months` window is cash.
- TSMOM(symbol, months=12): time-series momentum (Moskowitz, Ooi, Pedersen 2012): at each
  completed month-end, hold if that close is above the close `months` month-ends earlier
  (adjusted prices, so dividends count), else cash. A calendar month with no bar at all
  between the two closes is cash.
- VolTarget(inner, target=0.15, lookback=21, step=0.25, periods=252, rebalance="weekly"): scales the inner rule's weight by
  min(1, target / realised volatility), volatility measured on daily closes over `lookback`
  sessions ending at the last completed week-end (rebalance="monthly": the last completed
  month-end, so the scale changes only on a month's last session) (Moreira & Muir 2017, volatility-managed
  portfolios), annualised with `periods` bars a year (252 for a stock, 365 for a pair; see
  `periods_per_year`); a look-back of equal closes gives weight 0. Rounded DOWN to `step` so the weight changes rarely; long only, never above 1.
- Rotate(inner, alt): wraps a one-symbol rule; when the rule says cash, hold `alt` instead
  (ADR-0028 "bonds when out", e.g. alt=IEF). Weights always sum to 1.
- TrendSMAWeekly(symbol, weeks=40): same rule on completed ISO-week closes (ADR-0028,
  check-in 1 "weekly signals"). Uses ctx.is_week_end the way TrendSMA uses is_month_end.
- TrendSMADaily(symbol, days=200): the same rule on daily closes (plan 15, the fixed `btc-trend`
  baseline; source and departures in docs/specs/strategies.md). At each close, hold if the latest
  visible close is strictly above the simple average of the last `days` daily closes (that one
  included), else cash. Every bar of the symbol counts, so for crypto weekends count. With fewer
  than `days` closes the answer is cash. It reads no month-end or week-end flag.
- RegimeFilter(symbol, regimes): holds the symbol only while its price-only regime tag
  (engine/regime.py: trend over TREND_DAYS closes, volatility over VOL_DAYS returns) is one of
  `regimes` (plan/19, chunk 19.2). The tag is that of the latest visible close, so the weight
  decided at the close of day t-1 (and held through day t) comes from closes up to t-1 only.
  "unknown" (fewer than TREND_DAYS closes or VOL_DAYS returns) is cash. Uses no calendar flag.
- DualMomentum(risky, out, months=12): Antonacci's dual momentum (plan 15, a fixed baseline;
  sources and departures in docs/specs/strategies.md). At each completed month-end, rank the
  `risky` symbols by return over the last `months` calendar months (month-end close over the
  month-end close `months` months earlier, adjusted prices). Hold the top one if its return
  is strictly above zero, else hold `out`. Ties go to the symbol listed first. Every symbol
  is always in the answer; weights are 0 or 1. Cash (all 0) unless every risky symbol has
  both month-end closes and `out` has a bar in the latest completed month: it never ranks
  part of the list. Run it with engine.backtest.run_multi.

weights_to_orders is the small runner step: turns target weights into orders against
current positions. Sizing uses last close * (1 + buffer) so a gap up at the open is less
likely to overspend cash; any shortfall is a broker rejection.
Fractional shares (ADR-0023 D12) are the DEFAULT: qty is rounded DOWN to 6 decimals
(QTY_DECIMALS), and an order whose notional (qty * price) is under MIN_NOTIONAL_USD ($1,
Alpaca's fractional minimum) is skipped and reported through `on_skip` and the logger,
never silently. A target of 0 sells the whole held quantity (not rounded) unless that is
under $1. fractional=False restores the old whole-share sizing (back-compat flag).
"""
import logging
import math
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from engine import regime
from engine.broker import Order

log = logging.getLogger(__name__)
QTY_DECIMALS = 6
MIN_NOTIONAL_USD = 1.0
_SCALE = 10 ** QTY_DECIMALS


def floor_qty(x):
    """Round a quantity DOWN to QTY_DECIMALS (tiny epsilon guards float noise like 0.29999999)."""
    return math.floor(x * _SCALE + 1e-6) / _SCALE


@dataclass(frozen=True)
class Context:
    now: datetime
    is_month_end: bool
    is_week_end: bool = False     # latest visible bar is the last session of its ISO week


class Strategy(Protocol):
    def target_weights(self, bars, ctx: Context) -> dict: ...

    def inputs(self, bars, ctx: Context) -> list: ...


def _entry(rule, as_of, window, measured, steps, weight):
    """One element of a decision's `inputs` (spec 42, A5): what the rule read and what it made of it."""
    return {"rule": rule, "as_of": as_of.isoformat() if as_of is not None else None, "window": window,
            "measured": measured, "steps": [{"name": n, "value": v} for n, v in steps], "weight": weight}


def _last_date(bars, symbol):
    dates = [b.date for b in bars if b.symbol == symbol]
    return max(dates) if dates else None


def _above(window, n):
    """1.0 when the last close is above the mean of the `n` closes, else 0.0 (equal is cash)."""
    return 1.0 if window[-1] > sum(window) / n else 0.0


class BuyAndHold:
    def __init__(self, symbol):
        self.symbol = symbol

    def target_weights(self, bars, ctx):
        return {self.symbol: 1.0}

    def inputs(self, bars, ctx):
        return [_entry("buy_and_hold", _last_date(bars, self.symbol), 0, {}, [], 1.0)]


class TrendSMA:
    def __init__(self, symbol, months=10):
        if not isinstance(months, int) or isinstance(months, bool) or months < 1:
            raise ValueError("months must be a positive integer")
        self.symbol, self.months = symbol, months

    def month_ends(self, bars, ctx):
        """(year, month, close) of completed month-ends among the visible bars, oldest first."""
        mine = [b for b in bars if b.symbol == self.symbol]
        last_of = {}
        for b in mine:
            last_of[(b.date.year, b.date.month)] = b
        keys = sorted(last_of)
        if keys and not ctx.is_month_end:
            keys = keys[:-1]            # latest month is still running
        return [(y, m, last_of[(y, m)].close) for y, m in keys]

    def month_end_closes(self, bars, ctx):
        """Closes of completed month-ends among the visible bars, oldest first."""
        return [c for _, _, c in self.month_ends(bars, ctx)]

    def window(self, bars, ctx, n):
        """The last `n` month-end closes, or None when fewer than `n` exist or a calendar month
        between the first and the last has no bar (a missing month is cash, D30)."""
        ends = self.month_ends(bars, ctx)
        if len(ends) < n:
            return None
        tail = ends[-n:]
        if (tail[-1][0] * 12 + tail[-1][1]) - (tail[0][0] * 12 + tail[0][1]) != n - 1:
            return None
        return [c for _, _, c in tail]

    def target_weights(self, bars, ctx):
        window = self.window(bars, ctx, self.months)
        if window is None:
            return {self.symbol: 0.0}
        return {self.symbol: _above(window, self.months)}

    def inputs(self, bars, ctx):
        window = self.window(bars, ctx, self.months)
        as_of = _last_date(bars, self.symbol)
        rule = f"trend_sma_{self.months}m"
        if window is None:
            ends = len(self.month_ends(bars, ctx))
            return [_entry(rule, as_of, self.months, {"month_ends_seen": ends}, [("window_complete", 0.0)], 0.0)]
        sma = sum(window) / self.months
        w = _above(window, self.months)
        return [_entry(rule, as_of, self.months, {"last_close": window[-1], "sma": sma},
                       [("last_close_above_sma", w)], w)]


class TrendSMAWeekly:
    def __init__(self, symbol, weeks=40):
        if not isinstance(weeks, int) or isinstance(weeks, bool) or weeks < 1:
            raise ValueError("weeks must be a positive integer")
        self.symbol, self.weeks = symbol, weeks

    def week_end_closes(self, bars, ctx):
        """Closes of completed ISO-week ends among the visible bars, oldest first."""
        last_of = {}
        for b in bars:
            if b.symbol == self.symbol:
                last_of[tuple(b.date.isocalendar())[:2]] = b
        ends = [last_of[k] for k in sorted(last_of)]
        if ends and not ctx.is_week_end:
            ends = ends[:-1]            # latest week is still running
        return [b.close for b in ends]

    def target_weights(self, bars, ctx):
        closes = self.week_end_closes(bars, ctx)
        if len(closes) < self.weeks:
            return {self.symbol: 0.0}
        window = closes[-self.weeks:]
        return {self.symbol: _above(window, self.weeks)}

    def inputs(self, bars, ctx):
        closes = self.week_end_closes(bars, ctx)
        as_of = _last_date(bars, self.symbol)
        rule = f"trend_sma_{self.weeks}w"
        if len(closes) < self.weeks:
            return [_entry(rule, as_of, self.weeks, {"week_ends_seen": len(closes)}, [("window_complete", 0.0)], 0.0)]
        window = closes[-self.weeks:]
        w = _above(window, self.weeks)
        return [_entry(rule, as_of, self.weeks, {"last_close": window[-1], "sma": sum(window) / self.weeks},
                       [("last_close_above_sma", w)], w)]


class TrendSMADaily:
    def __init__(self, symbol, days=200):
        if not isinstance(days, int) or isinstance(days, bool) or days < 1:
            raise ValueError("days must be a positive integer")
        self.symbol, self.days = symbol, days

    def target_weights(self, bars, ctx):
        closes = [b.close for b in bars if b.symbol == self.symbol]
        if len(closes) < self.days:
            return {self.symbol: 0.0}
        window = closes[-self.days:]
        return {self.symbol: _above(window, self.days)}

    def inputs(self, bars, ctx):
        closes = [b.close for b in bars if b.symbol == self.symbol]
        as_of = _last_date(bars, self.symbol)
        rule = f"trend_sma_{self.days}d"
        if len(closes) < self.days:
            return [_entry(rule, as_of, self.days, {"closes_seen": len(closes)}, [("window_complete", 0.0)], 0.0)]
        window = closes[-self.days:]
        w = _above(window, self.days)
        return [_entry(rule, as_of, self.days, {"last_close": window[-1], "sma": sum(window) / self.days},
                       [("last_close_above_sma", w)], w)]


class RegimeFilter:
    """Hold `symbol` only while the regime tag of its own closes is in `regimes` (plan/19, 19.2)."""
    NEED = max(regime.TREND_DAYS, regime.VOL_DAYS + 1)      # closes behind one tag

    def __init__(self, symbol, regimes):
        ok = (isinstance(regimes, (list, tuple, set, frozenset)) and regimes
              and all(isinstance(t, str) and t in regime.REGIMES for t in regimes))
        if not ok:
            raise ValueError(f"regimes must be a non-empty set drawn from {list(regime.REGIMES)}")
        self.symbol, self.regimes = symbol, tuple(sorted(set(regimes)))

    def tag(self, bars):
        """The regime tag of the latest visible close of the symbol: engine.regime.tags on the last NEED
        closes, which is the full series' last tag (both windows lie inside them)."""
        tail = []
        for b in reversed(bars):
            if b.symbol == self.symbol:
                tail.append(b)
                if len(tail) == self.NEED:
                    break
        if len(tail) < self.NEED:
            return regime.UNKNOWN
        tail.reverse()
        return regime.tags([[b.date, b.close] for b in tail])[-1][1]

    def target_weights(self, bars, ctx):
        return {self.symbol: self._weight(self.tag(bars))}

    def _weight(self, tag):
        return 1.0 if tag in self.regimes else 0.0

    def inputs(self, bars, ctx):
        tag = self.tag(bars)
        w = self._weight(tag)
        # the tag is a word; the number says which of the sorted regimes it is (-1: none, no tag yet)
        idx = float(sorted(regime.REGIMES).index(tag)) if tag in regime.REGIMES else -1.0
        return [_entry("regime_filter:" + "+".join(self.regimes), _last_date(bars, self.symbol), self.NEED,
                       {"regime_index": idx}, [("tag_" + str(tag), 1.0), ("in_regimes", w)], w)]


class TSMOM(TrendSMA):
    def target_weights(self, bars, ctx):
        closes = self.window(bars, ctx, self.months + 1)
        if closes is None:
            return {self.symbol: 0.0}
        return {self.symbol: 1.0 if closes[-1] > closes[0] else 0.0}

    def inputs(self, bars, ctx):
        closes = self.window(bars, ctx, self.months + 1)
        as_of = _last_date(bars, self.symbol)
        rule = f"tsmom_{self.months}m"
        if closes is None:
            return [_entry(rule, as_of, self.months + 1, {"month_ends_seen": len(self.month_ends(bars, ctx))},
                           [("window_complete", 0.0)], 0.0)]
        w = 1.0 if closes[-1] > closes[0] else 0.0
        return [_entry(rule, as_of, self.months + 1, {"last_close": closes[-1], "first_close": closes[0]},
                       [("last_close_above_first", w)], w)]


class DualMomentum:
    def __init__(self, risky, out, months=12):
        if not isinstance(months, int) or isinstance(months, bool) or months < 1:
            raise ValueError("months must be a positive integer")
        if isinstance(risky, str) or not risky:
            raise ValueError("risky must be a non-empty list of symbols")
        risky = tuple(risky)
        if len(set(risky)) != len(risky) or out in risky:
            raise ValueError("risky symbols must be distinct and must not include the out symbol")
        self.risky, self.out, self.months = risky, out, months

    def returns(self, bars, ctx):
        """{risky symbol: return over `months` calendar months to the last completed month-end},
        or None when any symbol lacks a close it needs."""
        symbols = set(self.risky) | {self.out}
        last_of = {}                                 # (symbol, (year, month)) -> last bar of that month
        for b in bars:
            if b.symbol in symbols:
                k = (b.symbol, (b.date.year, b.date.month))
                if k not in last_of or b.date > last_of[k].date:
                    last_of[k] = b
        months = sorted({k[1] for k in last_of})
        if months and not ctx.is_month_end:
            months = months[:-1]                     # latest month is still running
        if not months:
            return None
        y, m = months[-1]
        n = y * 12 + (m - 1) - self.months
        base = (n // 12, n % 12 + 1)
        if (self.out, months[-1]) not in last_of:
            return None
        out = {}
        for s in self.risky:
            end, start = last_of.get((s, months[-1])), last_of.get((s, base))
            if end is None or start is None or not start.close > 0:
                return None
            out[s] = end.close / start.close - 1
        return out

    def target_weights(self, bars, ctx):
        w = {s: 0.0 for s in self.risky + (self.out,)}
        r = self.returns(bars, ctx)
        if r is None:
            return w
        best = max(self.risky, key=lambda s: r[s])   # max keeps the first of equals
        w[best if r[best] > 0 else self.out] = 1.0
        return w

    def inputs(self, bars, ctx):
        r = self.returns(bars, ctx)
        w = self.target_weights(bars, ctx)
        rule = f"dual_momentum_{self.months}m"
        as_of = max((d for d in (_last_date(bars, s) for s in self.risky + (self.out,)) if d is not None),
                    default=None)
        if r is None:
            return [_entry(rule, as_of, self.months, {}, [("window_complete", 0.0)], 0.0)]
        best = max(self.risky, key=lambda s: r[s])
        return [_entry(rule, as_of, self.months, {f"return_{s}": r[s] for s in self.risky},
                       [("best_return", r[best]), ("best_is_positive", 1.0 if r[best] > 0 else 0.0)],
                       max(w.values()))]


def periods_per_year(symbol):
    """Bars per year for volatility: 365 for a pair such as BTC/USD (every calendar day), else 252."""
    return 365 if "/" in symbol else 252


class VolTarget:
    def __init__(self, inner, target=0.15, lookback=21, step=0.25, periods=252, rebalance="weekly"):
        if not (isinstance(target, (int, float)) and 0 < target <= 2):
            raise ValueError("target must be in (0, 2]")
        if not isinstance(lookback, int) or isinstance(lookback, bool) or lookback < 5:
            raise ValueError("lookback must be an integer >= 5")
        if not (0 < step <= 1):
            raise ValueError("step must be in (0, 1]")
        if not isinstance(periods, int) or isinstance(periods, bool) or periods < 1:
            raise ValueError("periods must be a positive integer")
        if rebalance not in ("weekly", "monthly") or not isinstance(rebalance, str):
            raise ValueError("rebalance must be 'weekly' or 'monthly'")
        self.rebalance = rebalance
        self.inner, self.symbol, self.periods = inner, inner.symbol, periods
        self.target, self.lookback, self.step = float(target), lookback, float(step)

    def measure(self, bars, ctx):
        """What the cut is made from: {"as_of", "closes", "vol", "raw"}, or None when there is nothing to measure
        (no bars, or fewer closes than the look-back needs). `scale` is `cut` of this."""
        mine = [b for b in bars if b.symbol == self.symbol]
        if not mine:
            return None
        end = len(mine)
        if self.rebalance == "monthly":
            if not ctx.is_month_end:                 # use the last COMPLETED month only
                ym = (mine[-1].date.year, mine[-1].date.month)
                while end > 0 and (mine[end - 1].date.year, mine[end - 1].date.month) == ym:
                    end -= 1
        elif not ctx.is_week_end:                    # use the last COMPLETED week only
            wk = mine[-1].date.isocalendar()[:2]
            while end > 0 and mine[end - 1].date.isocalendar()[:2] == wk:
                end -= 1
        used = mine[max(0, end - self.lookback - 1):end]
        closes = [b.close for b in used]
        if len(closes) < self.lookback + 1:
            return None
        rets = [closes[i] / closes[i - 1] - 1 for i in range(1, len(closes))]
        mean = sum(rets) / len(rets)
        vol = math.sqrt(sum((r - mean) ** 2 for r in rets) / (len(rets) - 1) * self.periods)
        raw = 0.0 if vol <= 0 else min(1.0, self.target / vol)   # equal closes: no signal, cash (D30)
        return {"as_of": used[-1].date, "closes": len(closes), "vol": vol, "raw": raw}

    def cut(self, raw):
        return math.floor(raw / self.step + 1e-9) * self.step

    def scale(self, bars, ctx):
        m = self.measure(bars, ctx)
        return 0.0 if m is None else self.cut(m["raw"])

    def inputs(self, bars, ctx):
        inner = self.inner.inputs(bars, ctx)
        m = self.measure(bars, ctx)
        k = 0.0 if m is None else self.cut(m["raw"])
        inner_w = self.inner.target_weights(bars, ctx).get(self.symbol, 0.0)
        rule = f"vol_target_{self.target:g}"
        if m is None:
            e = _entry(rule, _last_date(bars, self.symbol), self.lookback, {"target": self.target},
                       [("scale", 0.0), ("inner_weight", inner_w)], 0.0)
        else:
            e = _entry(rule, m["as_of"], self.lookback,
                       {"target": self.target, "realised_vol": m["vol"], "closes_used": float(m["closes"])},
                       [("raw_scale", m["raw"]), ("step", self.step), ("scale_after_step", k),
                        ("inner_weight", inner_w)], k * inner_w)
        return inner + [e]

    def target_weights(self, bars, ctx):
        w = self.inner.target_weights(bars, ctx)
        k = self.scale(bars, ctx)
        return {s: v * k for s, v in w.items()}


class Rotate:
    def __init__(self, inner, alt):
        if alt == inner.symbol:
            raise ValueError("alt must differ from the rule's symbol")
        self.inner, self.symbol, self.alt = inner, inner.symbol, alt

    def target_weights(self, bars, ctx):
        w = self.inner.target_weights(bars, ctx).get(self.symbol, 0.0)
        return {self.symbol: w, self.alt: 1.0 - w}

    def inputs(self, bars, ctx):
        return self.inner.inputs(bars, ctx)       # the rule's own numbers; the cash leg is what the rule leaves


def weights_to_orders(targets, positions, equity, prices, signal_date, buffer=0.005,
                      fractional=True, asset_class="us_equity", min_notional=MIN_NOTIONAL_USD,
                      on_skip=None):
    """Orders to move from `positions` to `targets`; sells first.

    fractional=True (default): qty rounded down to 6 decimals; orders under `min_notional`
    dollars are skipped and reported as on_skip({"symbol", "side", "qty", "notional", "reason"}).
    A `min_notional` above $1 (the paper run's floor, 25.32) does not skip a sale of the whole holding (target 0).
    fractional=False: whole shares, as before (no minimum-notional skip).
    asset_class is stamped on every Order (crypto is always fractional)."""
    if not all(isinstance(w, (int, float)) and math.isfinite(w) and 0 <= w <= 1 for w in targets.values()):
        raise ValueError("weights must be in [0, 1]")
    if sum(targets.values()) > 1 + 1e-9:
        raise ValueError("weights sum above 1 (no leverage)")
    whole = (not fractional) and asset_class == "us_equity"
    min_notional = max(min_notional, MIN_NOTIONAL_USD)     # a floor never goes under the broker's own $1 minimum
    orders = []
    for sym in sorted(set(targets) | set(positions)):
        px = prices.get(sym)
        if px is None or not px > 0:
            raise ValueError(f"no price for {sym}")
        held = positions.get(sym, 0)
        w = targets.get(sym, 0.0)
        raw = w * equity / (px * (1 + buffer))
        liquidate = w == 0 and held > 0
        if whole:
            delta = math.floor(raw) - held
        elif liquidate:
            delta = -held
        else:
            want = floor_qty(raw)
            diff = want - held
            delta = floor_qty(abs(diff)) * (1 if diff > 0 else -1)
        if not delta:
            continue
        qty = abs(delta)
        # 25.32: a floor above the broker's $1 minimum never blocks closing a whole position (target 0), which the
        # rule says to exit; the broker's own $1 minimum still applies to it.
        floor = MIN_NOTIONAL_USD if liquidate and min_notional > MIN_NOTIONAL_USD else min_notional
        if not whole and qty * px < floor:
            info = {"symbol": sym, "side": "buy" if delta > 0 else "sell", "qty": qty,
                    "notional": qty * px, "reason": f"notional under ${min_notional:g}"}
            log.warning("skipped order %s", info)
            if on_skip is not None:
                on_skip(info)
            continue
        orders.append(Order(sym, "buy" if delta > 0 else "sell", qty, est_price=px,
                            asset_class=asset_class, signal_date=signal_date))
    orders.sort(key=lambda o: o.side != "sell")
    return orders

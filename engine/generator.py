"""Rule generator (plan/19, chunks 19.1 and 19.2): parameter neighbours of the rule in force and regime-tag
signals, scored on the tuning window.

Pure: no file, no git, no network. `scripts/loop_generate.py` reads and writes the files.
Spec: docs/specs/loop-log.md, "Generated rules".

- `neighbours(rule)`: every rule one dial away from the rule in force (the leader), inside
  `engine.paper_rules.check`'s allowed values. The dials:
    * `months` (trend, tsmom) by MONTH_STEPS, within 1-24 (a missing `months` steps from the default);
    * `weeks` (trend_weekly) by WEEK_STEPS, within 1-104;
    * `vol_target`: off when on; on at VOL_ON when off; when on, VOL_STEP up and down (kept > 0, <= 2);
    * `symbol`: the other of SPY and QQQ (SYMBOL_SWAP); any other symbol has no swap;
    * `regimes` (a regime leader): each tag of engine.regime.REGIMES added or taken away, never leaving
      none or all four (all four is buy-and-hold after the warm-up).
  The strategy type is never changed. The leader itself and repeats are left out.
- `regime_signals(rule)` (19.2): regime rules (`strategy: regime`, engine/paper_rules.py) on the
  leader's symbol, one for each set of REGIME_SETS, without a vol target. The tag is the symbol's
  own price-only regime (engine/regime.py); the symbol is the benchmark it reads.
- `proposals(rule)`: the neighbours, then the regime signals, without the leader or a repeat: one
  pool, scored and ranked together, so the day's cap counts both kinds.
- `fresh(rules, *known)`: the rules whose key (`engine.trials.distinct_key`, so key order, defaults
  and number spellings do not matter) is in none of the `known` lists (the candidates, generated
  and archive files).
- `remaining(log, day)`: how many more rules may be generated on `day`: DAILY_CAP less the lines of
  the generator's log dated `day`. Never below 0.
- `check_bars(bars)`: raises HoldoutError if any bar is dated after TUNING_END (2024-12-02): inside
  the ADR-0039 holdout (2024-12-03 to 2026-12-02) or later. Every scoring call runs it first.
- `score(rule, bars, limits, costs, start)`: one run of the rule through `engine.backtest.run` and
  `engine.broker.SimBroker` (the repo's cost model, the costs given) from the first session on or
  after `start` to the last bar on or before TUNING_END. Returns the window, the metrics and the weekly
  return series (last point of each ISO week). The ledger is an in-memory tally, never a file.
- `rank(scores)`: the ranking metric is the Sharpe ratio of the daily returns of the net-of-cost
  equity curve, annualised by sqrt(252), with no risk-free rate taken off (cash earns the rate only
  when the caller passes `cash_rate`). Highest first; a missing Sharpe (no spread) is last; ties go
  to the higher total return, then to the key, so the order is fixed.
- `trial_line(s, day, costs)`: the trial registry line of one scored rule (source "loop", run
  RUN), whether it is kept or not, so N grows with every try (ADR-0036).
"""
import math
from datetime import date

from engine import holdout, paper_rules, trials
from engine.backtest import run
from engine.broker import SimBroker
from engine.metrics import compute
from engine.regime import REGIMES

DAILY_CAP = 3                       # owner, 2026-12-07 (plan/19 A4)
SYMBOL_SWAP = {"SPY": "QQQ", "QQQ": "SPY"}
MONTH_STEPS = (-3, -1, 1, 3)
WEEK_STEPS = (-13, -4, 4, 13)
VOL_ON = 0.15                       # the vol target the candidates use
VOL_STEP = 0.05
REGIME_SETS = (("up-calm",), ("up-calm", "up-volatile"), ("down-calm", "up-calm"),
               ("down-calm", "up-calm", "up-volatile"))   # 19.2: calm up; up; calm; all but down-volatile
DEFAULTS = {"trend": ("months", 10), "tsmom": ("months", 12), "trend_weekly": ("weeks", 40)}
RANGES = {"months": (1, 24), "weeks": (1, 104)}
CAPITAL = 2000.0                    # ADR-0024, as the grid and the forward simulation
PERIODS = 252
RUN = "generator"                   # the trial registry's `run` for the generator's lines
_META = ("set_on", "set_by", "reason")
_ANY_DAY = date(2026, 1, 1)


class GeneratorError(ValueError):
    pass


def trading(rule):
    """The rule's trading keys only, in the order symbol, strategy, months, weeks, regimes, vol_target."""
    order = ("symbol", "strategy", "months", "weeks", "regimes", "vol_target")
    out = {k: rule[k] for k in order if k in rule}
    if isinstance(out.get("regimes"), (list, tuple)) and all(isinstance(t, str) for t in out["regimes"]):
        out["regimes"] = sorted(out["regimes"])          # one spelling: a sorted list
    out.update({k: v for k, v in rule.items() if k not in out and k not in _META})
    return out


def checked(rule, strict=True):
    """`rule` (trading keys) if `engine.paper_rules.check` takes it; else GeneratorError. `strict=False` is for
    stored history (A7): a key the strategy does not read is allowed, the rest is still checked."""
    try:
        paper_rules.check({**trading(rule), "set_on": _ANY_DAY, "reason": "-"}, strict=strict)
    except paper_rules.RulesError as e:
        raise GeneratorError(f"rule {rule}: {e}") from None
    return trading(rule)


def key(rule):
    return trials.distinct_key(trading(rule))


def neighbours(rule):
    """Every rule one dial away from `rule`, checked, without the rule itself or a repeat, in a fixed order."""
    base = checked(rule)
    out = []
    dial = DEFAULTS.get(base["strategy"])
    if dial:
        name, default = dial
        cur = base.get(name, default)
        lo, hi = RANGES[name]
        steps = MONTH_STEPS if name == "months" else WEEK_STEPS
        for s in steps:
            if lo <= cur + s <= hi:
                out.append({**base, name: cur + s})
    if "vol_target" in base:
        out.append({k: v for k, v in base.items() if k != "vol_target"})
        v = float(base["vol_target"])
        for s in (-VOL_STEP, VOL_STEP):
            nv = round(v + s, 4)
            if 0 < nv <= 2:
                out.append({**base, "vol_target": nv})
    else:
        out.append({**base, "vol_target": VOL_ON})
    if base["symbol"] in SYMBOL_SWAP:
        out.append({**base, "symbol": SYMBOL_SWAP[base["symbol"]]})
    if base["strategy"] == "regime":
        have = set(base["regimes"])
        for t in REGIMES:
            nxt = have ^ {t}
            if 0 < len(nxt) < len(REGIMES):
                out.append({**base, "regimes": sorted(nxt)})
    return _unique(base, out)


def regime_signals(rule):
    """Regime rules on `rule`'s symbol, one per set of REGIME_SETS, checked, without `rule` itself."""
    base = checked(rule)
    return _unique(base, [{"symbol": base["symbol"], "strategy": "regime", "regimes": list(s)} for s in REGIME_SETS])


def proposals(rule):
    """The neighbours of `rule`, then its regime signals: one pool, without `rule` or a repeat."""
    base = checked(rule)
    return _unique(base, neighbours(base) + regime_signals(base))


def _unique(base, rules):
    seen, res = {key(base)}, []
    for r in rules:
        r = checked(r)
        k = key(r)
        if k not in seen:
            seen.add(k)
            res.append(r)
    return res


def fresh(rules, *known):
    """The rules whose key is in none of the `known` lists of rules (nor earlier in `rules`)."""
    seen = {key(r) for lst in known for r in lst}
    out = []
    for r in rules:
        k = key(r)
        if k not in seen:
            seen.add(k)
            out.append(r)
    return out


def remaining(log, day, cap=DAILY_CAP):
    """Rules still allowed on `day` (YYYY-MM-DD): `cap` less the log lines dated `day`, never below 0."""
    return max(0, cap - sum(1 for d in log if d["date"] == day))


def check_bars(bars, what="bars"):
    """Raise HoldoutError if any bar is dated after TUNING_END (in the ADR-0039 holdout or later)."""
    for b in bars:
        if b.date > holdout.TUNING_END:
            where = "inside the sealed holdout" if holdout.in_holdout(b.date) else "after the tuning window"
            raise holdout.HoldoutError(f"{what}: a bar dated {b.date} is {where} (ADR-0039); "
                                       f"the generator scores on or before {holdout.TUNING_END} only")
    return bars


class _Tally:
    """An in-memory stand-in for the ledger: the runner and the broker only call `append`."""

    def __init__(self):
        self.fills = self.refusals = 0

    def append(self, kind, payload):
        if kind == "fill":
            self.fills += 1
        elif "refus" in kind:
            self.refusals += 1


def sharpe(values, periods=PERIODS):
    """Annualised Sharpe of the simple returns of `values` (no risk-free rate taken off); None with no spread."""
    rets = [values[i + 1] / values[i] - 1 for i in range(len(values) - 1)]
    if len(rets) < 2:
        return None
    m = math.fsum(rets) / len(rets)
    sd = math.sqrt(math.fsum((r - m) ** 2 for r in rets) / (len(rets) - 1))
    return None if sd <= 0 else m / sd * math.sqrt(periods)


def weekly(curve):
    """[[date, equity], ...]: the last point of each ISO week (the final point included)."""
    out = []
    for i, p in enumerate(curve):
        nxt = curve[i + 1].date.isocalendar()[:2] if i + 1 < len(curve) else None
        if nxt != p.date.isocalendar()[:2]:
            out.append([p.date.isoformat(), p.equity])
    return out


def score(rule, bars, limits, costs, start, capital=CAPITAL, cash_rate=None, end=None):
    """Score `rule` on its symbol's `bars` from `start` to `end` (default: the last bar on or before TUNING_END).
    The caller of a run with several rules gives them all the same `start` and `end` (27.2).

    `bars` must hold no bar after TUNING_END (HoldoutError otherwise): load them with
    `engine.data.load_tuning_bars`. Returns {"rule", "key", "window", "metrics", "returns"}."""
    rule = checked(rule)
    check_bars(bars, f"{rule['symbol']} bars")
    if not bars:
        raise GeneratorError(f"{rule['symbol']}: no bars to score")
    last = max(b.date for b in bars)                     # on or before TUNING_END: check_bars says so
    end = last if end is None else min(end, last)
    if isinstance(start, str):
        start = date.fromisoformat(start)
    tally = _Tally()
    broker = SimBroker(capital, limits, costs, tally, cash_rate=cash_rate)
    strat = paper_rules.build({**rule, "set_on": _ANY_DAY, "reason": "-"})
    try:
        curve = run(strat, bars, broker, tally, start, end)
    except ValueError as e:
        raise GeneratorError(f"{rule['symbol']}: {e}") from None
    if curve[-1].date > holdout.TUNING_END:
        raise holdout.HoldoutError(f"scored {curve[-1].date}, after {holdout.TUNING_END}")
    m = compute(curve, PERIODS)
    week = weekly(curve)
    return {"rule": rule, "key": key(rule),
            "window": {"start": curve[0].date.isoformat(), "end": curve[-1].date.isoformat()},
            "metrics": {"sharpe": sharpe([p.equity for p in curve]), "total_return": m["total_return"],
                        "cagr": m["cagr"], "max_drawdown": m["max_drawdown"], "volatility": m["volatility"],
                        "fills": tally.fills, "refusals": tally.refusals},
            "returns": trials.returns_from_curve(week) or None}


def rank(scores):
    """Scores, best first: Sharpe (None last), then total return, then key."""
    def k(s):
        sh = s["metrics"]["sharpe"]
        return (sh is None, -(sh or 0.0), -s["metrics"]["total_return"], s["key"])
    return sorted(scores, key=k)


def pick(scores, room):
    """The top `room` of the ranked scores."""
    return rank(scores)[:max(0, room)]


def trial_line(s, day, costs=None):
    """The trial registry line of one scored rule (kept or not)."""
    g = {k: v for k, v in s["metrics"].items() if v is not None}
    g["metric"] = "sharpe"
    return trials.line("loop", s["rule"], s["window"], run=RUN, returns=s["returns"], costs=costs, gate=g,
                       recorded=day)


def log_line(s, day, leader):
    """The generator's log line for a kept rule."""
    m = s["metrics"]
    return {"date": day, "rule": s["rule"], "key": s["key"], "leader": key(leader), "window": s["window"],
            "sharpe": m["sharpe"], "total_return": m["total_return"], "max_drawdown": m["max_drawdown"]}


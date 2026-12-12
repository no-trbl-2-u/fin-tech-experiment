"""Paper-trading rules file (ADR-0030): which strategy the paper bot runs.

Claude may change this file freely, at least daily. The paper bot reads it at each session.
Live trading never reads it (owner arms live by ADR).

    symbol: QQQ                # one symbol: a US equity ticker, or a pair such as BTC/USD (crypto; simulate only)
    strategy: buyhold          # buyhold | trend | trend_weekly | tsmom | regime
    months: 10                 # trend / tsmom only
    weeks: 26                  # trend_weekly only
    regimes: [up-calm]         # regime only, required: hold while the symbol's own regime tag is one of these
    min_order_usd: 1.0         # optional, 1 <= x <= 100 (never under the broker's $1 minimum): the paper run sends no order under this notional (25.32)
    vol_target: 0.15           # optional, 0 < x <= 2 (VolTarget, Moreira & Muir 2017); not on a pair
    set_on: 2026-12-04
    set_by: claude
    reason: one line
"""
import math
import re
from datetime import date
from typing import Callable, NamedTuple

import yaml

from engine.regime import REGIMES
from engine.strategies import TSMOM, BuyAndHold, RegimeFilter, TrendSMA, TrendSMAWeekly, VolTarget, periods_per_year


class StrategyType(NamedTuple):
    """One strategy type. `build` and `label` take the rules mapping; `vol_target` is added for all."""
    build: Callable     # rules -> strategy object, before any vol target
    label: Callable     # rules -> the words after the symbol, e.g. "trend 10m"
    keys: tuple = ()    # the keys of its own that it reads, beside symbol and vol_target


# The one place a strategy type is written. Adding a type: docs/specs/strategies.md, "How a type is added".
TABLE = {
    "buyhold": StrategyType(lambda r: BuyAndHold(r["symbol"]), lambda r: "hold"),
    "trend": StrategyType(lambda r: TrendSMA(r["symbol"], r.get("months", 10)),
                          lambda r: f"trend {r.get('months', 10)}m", ("months",)),
    "trend_weekly": StrategyType(lambda r: TrendSMAWeekly(r["symbol"], r.get("weeks", 40)),
                                 lambda r: f"weekly {r.get('weeks', 40)}", ("weeks",)),
    "tsmom": StrategyType(lambda r: TSMOM(r["symbol"], r.get("months", 12)),
                          lambda r: f"momentum {r.get('months', 12)}m", ("months",)),
    # plan/19, chunk 19.2: the regime tag (engine/regime.py) of the symbol's own closes; order of `regimes` is free
    "regime": StrategyType(lambda r: RegimeFilter(r["symbol"], regimes(r)),
                           lambda r: "regime " + "+".join(regimes(r)), ("regimes",)),
}
STRATEGIES = TABLE.keys()       # a live view of the table's names; use it as a set
COMMON_KEYS = {"symbol", "strategy", "vol_target", "set_on", "set_by", "reason"}
# 25.32: how the paper run is operated, not which rule trades. Read by the run, ignored by every rule identity
# (loop_log.RULE_KEYS, labels, candidates): it is not part of KEYS and no strategy reads it.
OPERATING_KEYS = {"min_order_usd"}
MIN_ORDER_USD = 1.0         # the floor when the file has none (the paper-config copy of the file may lack the key)
KEYS = COMMON_KEYS | {k for t in TABLE.values() for k in t.keys}


class RulesError(ValueError):
    pass


_PAIR = re.compile(r"[A-Z]{2,5}/USD")


def is_crypto(symbol):
    """True for a crypto pair `XXX/USD` (capitals), the symbol shape the data layer reads as crypto."""
    return isinstance(symbol, str) and _PAIR.fullmatch(symbol) is not None


def is_equity_ticker(symbol):
    """True for the plain US equity ticker shape `check` accepts: one to five ASCII capital letters."""
    return isinstance(symbol, str) and symbol.isascii() and symbol.isalpha() and symbol.isupper() and len(symbol) <= 5


def refuse_crypto(symbol):
    """RulesError when `symbol` is not a plain US equity ticker: crypto is simulate only, so no paper rule or paper
    run takes a pair (`BTC/USD`) or any other shape with a `/` (`BTC/USDT`, `ETH/BTC`, `btc/usd`), nor any other
    symbol that is not a ticker (`BTC-USD`). Candidates, the decision log, the trial registry and the scorecard do
    not call this (plan/20, A8)."""
    if isinstance(symbol, str) and "/" in symbol:
        raise RulesError(f"symbol {symbol}: crypto is simulate only; the paper rules and the paper run take "
                         "a US equity ticker")
    if not is_equity_ticker(symbol):
        raise RulesError(f"symbol {symbol!r}: the paper rules and the paper run take a US equity ticker "
                         "(one to five capitals); crypto is simulate only")


def regimes(r):
    """The rule's `regimes`, checked, as a sorted tuple: a non-empty list of distinct tags of REGIMES."""
    v = r.get("regimes")
    if v is None:
        raise RulesError("regimes: missing; a regime rule names the tags it holds in")
    if (not isinstance(v, (list, tuple)) or not v or not all(isinstance(t, str) and t in REGIMES for t in v)
            or len(set(v)) != len(v)):
        raise RulesError(f"regimes must be a non-empty list of distinct tags from {list(REGIMES)}")
    return tuple(sorted(v))


def check(r, strict=True):
    """`r` if it is a valid rules object. `strict` refuses a key its strategy does not read (A6); stored history
    (decision lines, forward files, trial lines) is read with `strict=False`: such a key is still range-checked
    but allowed, and `label` ignores it, so the line keys as before."""
    if not isinstance(r, dict):
        raise RulesError("rules must be a mapping")
    extra = set(r) - KEYS - OPERATING_KEYS
    if extra:
        raise RulesError(f"unknown keys: {sorted(extra)}")
    for k in ("symbol", "strategy", "set_on", "reason"):
        if k not in r:
            raise RulesError(f"missing {k}")
    sym = r["symbol"]
    equity = is_equity_ticker(sym)
    if not equity and not is_crypto(sym):
        raise RulesError("symbol: one US equity ticker, or a crypto pair such as BTC/USD, capitals only")
    unread = sorted(set(r) - COMMON_KEYS - OPERATING_KEYS - set(_type(r).keys))
    if unread and strict:
        raise RulesError(f"{unread[0]}: strategy {r['strategy']} does not read it (it reads "
                         f"{sorted(_type(r).keys) or 'no key of its own'}); drop it or change the strategy")
    for k, lo, hi in (("months", 1, 24), ("weeks", 1, 104)):
        if k in r and (isinstance(r[k], bool) or not isinstance(r[k], int) or not lo <= r[k] <= hi):
            raise RulesError(f"{k} must be an integer {lo}-{hi}")
    if "regimes" in r or r["strategy"] == "regime":
        regimes(r)
    if "vol_target" in r:
        v = r["vol_target"]
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 < v <= 2:
            raise RulesError("vol_target must be > 0 and <= 2")
        if is_crypto(sym):          # VolTarget annualises with 252 and reads 21 calendar-day closes (plan/20)
            raise RulesError("vol_target: not allowed on a crypto pair (its volatility is not scaled for 7-day bars)")
    if "min_order_usd" in r:
        v = r["min_order_usd"]
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or not 1 <= v <= 100:
            raise RulesError("min_order_usd must be a number from 1 to 100 (dollars of notional; the broker's own minimum is $1)")
    if not isinstance(r["set_on"], date):
        raise RulesError("set_on must be a date")
    return r


class _Strict(yaml.SafeLoader):
    """SafeLoader that refuses a repeated key at one level and a number written with a leading zero (A9).
    The leading zero is read off the raw scalar: by the time the parser has a number, `010` is the octal 8."""
    source = "rules"

    def _where(self, node):
        return f"{self.source}:{node.start_mark.line + 1}"

    def construct_mapping(self, node, deep=False):
        if isinstance(node, yaml.MappingNode):
            seen = set()
            for knode, _ in node.value:
                if knode.tag == "tag:yaml.org,2002:merge":      # `<<` merges; an override of a merged key is no repeat
                    continue
                try:
                    k = self.construct_object(knode, deep=True)
                    hash(k)
                except (TypeError, yaml.YAMLError):
                    continue
                if k in seen:
                    raise RulesError(f"{self._where(knode)}: {k}: key repeated at one level; keep one")
                seen.add(k)
            self.flatten_mapping(node)
        return super().construct_mapping(node, deep=deep)

    def _no_zero(self, node):
        if re.match(r"[-+]?0_*\d", node.value):
            raise RulesError(f"{self._where(node)}: {node.value}: a number with a leading zero is refused "
                             f"(YAML reads 010 as octal 8); write it without the zero")


def _int(self, node):
    self._no_zero(node)
    return yaml.SafeLoader.construct_yaml_int(self, node)


def _float(self, node):
    self._no_zero(node)
    return yaml.SafeLoader.construct_yaml_float(self, node)


_Strict.add_constructor("tag:yaml.org,2002:int", _int)
_Strict.add_constructor("tag:yaml.org,2002:float", _float)


def parse(text, source="rules"):
    """The YAML document in `text`, read strictly: a repeated key or a leading-zero number is a RulesError naming
    the key or number and `source:line`. The one reader every rules, candidates, generated and archive file
    goes through (A9, A10). A YAML syntax error stays a yaml.YAMLError."""
    class Loader(_Strict):
        pass
    Loader.source = str(source)
    return yaml.load(text, Loader=Loader)


def read(path):
    """`parse` of the file at `path` (UTF-8), named by its path in an error."""
    with open(path, encoding="utf-8") as f:
        return parse(f.read(), path)


def load(path):
    """The rules of the paper rules file at `path`, checked. A crypto pair is refused: crypto is simulate only."""
    r = check(read(path))
    refuse_crypto(r["symbol"])
    return r


def _type(r):
    """The table entry for the rule's strategy. An unknown name is an error, never another type's rule."""
    n = r["strategy"]
    if not isinstance(n, str) or n not in TABLE:
        raise RulesError(f"strategy must be one of {sorted(TABLE)}")
    return TABLE[n]


def build(r):
    strat = _type(r).build(r)
    if "vol_target" in r:
        strat = VolTarget(strat, target=float(r["vol_target"]), periods=periods_per_year(strat.symbol))
    return strat


def label(r):
    n = _type(r).label(r)
    return f"{r['symbol']} {n}" + (f" + vol target {r['vol_target']:.0%}" if "vol_target" in r else "")

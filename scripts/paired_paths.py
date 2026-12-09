"""Synthetic paths for the paired-test measurement (plan/21, chunk 21.2): the two no-edge recipes of the
2026-12-05 audit and the candidates' daily returns on them. Tuning window only.

  grw            a geometric random walk matched to the tuning window's mean, volatility and SPY-QQQ
                 correlation, QQQ given SPY's mean (zero edge against the benchmark)
  block_shuffle  21-day blocks of the joint (SPY, QQQ) daily returns permuted, QQQ demeaned to SPY's mean

Re-implemented from results/analysis-audit-2026-12-05/scripts/loop/nullgen.py ("a record, not a tool"), not
imported: the window's returns come from `engine.data.load_tuning_bars`, which clamps at 2024-12-02 and
refuses the sealed file and data/forward/ (ADR-0039). No bar after the cut is read, so none reaches a generator.
Standard library plus the engine; seeded with a `random.Random` the caller passes.

A path is a history as long as the tuning window, then `horizon` forward sessions, on weekday dates from
SYNTH_FIRST (far before the cut: they stand for no real day). Each candidate runs through the engine's own
simulator exactly as scripts/forward_sim.py runs it: a fresh CAPITAL at the first forward session, the history
only warming the signal, so a horizon of H sessions is a curve of H points and H - 1 daily returns (the first
session's close is the start; the rule's first trade fills at the second session's open).
Paper simulation only; no orders, no keys. Contract: plan/21-paired-challenger-test.md, "The measurement".
"""
import math
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import paper_rules  # noqa: E402
from engine.backtest import run  # noqa: E402
from engine.broker import SimBroker  # noqa: E402
from engine.data import DataError, SessionClock, build_bar, load_tuning_bars  # noqa: E402
from engine.ledger import Ledger  # noqa: E402

SPY_CSV = ROOT / "data" / "verified" / "spy_daily.csv"
QQQ_CSV = ROOT / "data" / "verified" / "qqq_daily.csv"
CANDIDATES = ROOT / "config" / "candidates.yaml"
CAPITAL = 2000.0                    # as scripts/forward_sim.py
BLOCK = 21                          # the audit's block length
RECIPES = ("grw", "block_shuffle")
SYNTH_FIRST = date(2000, 1, 3)      # a Monday; synthetic sessions are the weekdays from here
SYNTH_SET_ON = SYNTH_FIRST          # paper_rules.build ignores it; it only fills the key a rule file has


def tuning_params(spy_path=SPY_CSV, qqq_path=QQQ_CSV):
    """{dates, rs, rq}: the tuning window's close-to-close simple returns of SPY and QQQ, by `load_tuning_bars`.
    The two files must hold the same dates, else DataError. `dates` has one more entry than `rs`."""
    spy = load_tuning_bars(spy_path, symbol="SPY")
    qqq = load_tuning_bars(qqq_path, symbol="QQQ")
    d = [b.date for b in spy]
    if d != [b.date for b in qqq]:
        raise DataError("SPY and QQQ tuning bars are not on the same dates")
    if len(d) < 3:
        raise DataError("the tuning window has under 3 bars")
    rs = [b.close / a.close - 1 for a, b in zip(spy, spy[1:])]
    rq = [b.close / a.close - 1 for a, b in zip(qqq, qqq[1:])]
    return {"dates": d, "rs": rs, "rq": rq}


def _mean(x):
    return sum(x) / len(x)


def _sd(x):
    m = _mean(x)
    return math.sqrt(sum((v - m) ** 2 for v in x) / (len(x) - 1))


def grw(params, n, rng):
    """(a) A geometric random walk matched to the window's mean, volatility and SPY-QQQ correlation; QQQ is given
    the same expected simple return as SPY. `n` days of (spy, qqq) simple returns."""
    rs, rq = params["rs"], params["rq"]
    ms, ss, sq = _mean(rs), _sd(rs), _sd(rq)
    mr, mq = _mean(rs), _mean(rq)
    rho = sum((x - mr) * (y - mq) for x, y in zip(rs, rq)) / (len(rs) - 1) / (ss * sq)

    def lr(m, s, z):
        # lognormal with matching arithmetic mean: log-mean = ln(1 + m) - s_log^2 / 2
        s_l = math.sqrt(math.log(1 + (s / (1 + m)) ** 2))
        return math.exp(math.log(1 + m) - s_l ** 2 / 2 + s_l * z) - 1

    a, b = [], []
    k = math.sqrt(1 - rho ** 2)
    for _ in range(n):
        z1 = rng.gauss(0.0, 1.0)
        z2 = rho * z1 + k * rng.gauss(0.0, 1.0)
        a.append(lr(ms, ss, z1))
        b.append(lr(ms, sq, z2))
    return a, b


def block_shuffle(params, n, rng, block=BLOCK):
    """(b) Non-overlapping `block`-day blocks of the window's joint (SPY, QQQ) returns, permuted whole; QQQ
    demeaned to SPY's mean. One permutation is the window's length; for a longer path, further independent
    permutations follow, and the result is cut to `n` days."""
    rs = params["rs"]
    shift = _mean(params["rq"]) - _mean(rs)
    rq = [x - shift for x in params["rq"]]
    m = len(rs)
    blocks = [range(i, min(i + block, m)) for i in range(0, m, block)]
    idx = []
    while len(idx) < n:
        for j in rng.sample(range(len(blocks)), len(blocks)):
            idx.extend(blocks[j])
    idx = idx[:n]
    return [rs[i] for i in idx], [rq[i] for i in idx]


def make_bars(rs, rq):
    """{"SPY": bars, "QQQ": bars} from daily simple returns: a base bar at 100, then one bar a return, on the
    weekdays from SYNTH_FIRST. Each open is the previous close (no overnight gap), high and low the open and close."""
    if len(rs) != len(rq):
        raise ValueError("rs and rq must be the same length")
    n = len(rs) + 1
    dates, d = [], SYNTH_FIRST
    while len(dates) < n:
        if d.weekday() < 5:
            dates.append(d)
        d += timedelta(days=1)
    clock = SessionClock(dates[0], dates[-1], use_calendar=False)
    out = {}
    for sym, rets in (("SPY", rs), ("QQQ", rq)):
        c, bars = 100.0, []
        for i, dt in enumerate(dates):
            o = c
            if i:
                c = o * (1 + rets[i - 1])
            bars.append(build_bar(sym, dt, o, max(o, c), min(o, c), c, 1_000_000.0, clock))
        out[sym] = tuple(bars)
    return out


def load_candidates(path=CANDIDATES):
    """The rules of a candidates file (config/candidates.yaml), each checked by engine.paper_rules.check."""
    rules = paper_rules.read(path) or []
    for r in rules:
        paper_rules.check({**r, "set_on": SYNTH_SET_ON, "reason": "candidate"})
        if r["symbol"] not in ("SPY", "QQQ"):
            raise ValueError(f"candidate symbol {r['symbol']!r} is not SPY or QQQ; make_bars builds only those two")
    return rules


def candidate_returns(rules, bars, n_hist, horizon, limits, costs):
    """Daily returns of each rule over the `horizon` forward sessions of a path: a list, one `horizon - 1` list
    a rule. `bars` is `make_bars`' dict of n_hist + 1 history bars and `horizon` forward ones; each rule runs
    through engine.backtest.run on a fresh CAPITAL from the first forward session, as scripts/forward_sim.py."""
    first = n_hist + 1
    if horizon < 2 or any(len(b) != first + horizon for b in bars.values()):
        raise ValueError("bars must hold n_hist + 1 history bars and horizon forward bars, horizon at least 2")
    out = []
    with tempfile.TemporaryDirectory() as tmp:
        for i, rule in enumerate(rules):
            feed = bars[rule["symbol"]]
            led = Ledger(Path(tmp) / f"l{i}.jsonl")
            broker = SimBroker(CAPITAL, limits, costs, led)
            strat = paper_rules.build({**rule, "set_on": SYNTH_SET_ON, "reason": "-"})
            curve = run(strat, feed, broker, led, feed[first].date, feed[-1].date)
            out.append([b.equity / a.equity - 1 for a, b in zip(curve, curve[1:])])
    return out


def simulate_path(recipe, params, horizon, rng, rules, limits, costs):
    """One no-edge path of `recipe` (history as long as the tuning window, then `horizon` sessions) and the
    returns of `rules` on it: `candidate_returns`' list."""
    if recipe not in RECIPES:
        raise ValueError(f"recipe must be one of {RECIPES}")
    n_hist = len(params["rs"])
    gen = grw if recipe == "grw" else block_shuffle
    rs, rq = gen(params, n_hist + horizon, rng)
    return candidate_returns(rules, make_bars(rs, rq), n_hist, horizon, limits, costs)

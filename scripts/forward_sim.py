"""Daily forward simulation (ADR-0030): score candidate paper rules on days AFTER the sealed holdout.

  python3 scripts/forward_sim.py --bars-dir data/forward --out results/forward/2026-12-04.json \
      [--candidates config/candidates.yaml] [--rules config/paper_rules.yaml]

Scoring starts on FORWARD_START (2026-12-03), the first session after the holdout (2024-12-03 to
2026-12-02, ADR-0019/0030). Bars before that date are used only to warm up signals, never scored.
Each candidate starts with a fresh virtual $2,000 on FORWARD_START. Benchmark: the rule
"SPY hold" run through the same engine (same next-open fill and costs), so every rule and the
benchmark start the same way. Bars not yet complete at run time (known_at after now) are dropped. Bars come from <bars-dir>/<SYMBOL>.csv (scripts/fetch_bars.py output).
A symbol with `/` in it has `_` in its place in the file name: BTC/USD is <bars-dir>/BTC_USD.csv (`bars_file`).
The output names the price series of every symbol loaded (`series`, and `benchmark_series` for the
benchmark): feed, adjustment and whether that adjustment counts dividends in, read from the
<SYMBOL>.meta.json that fetch_bars.py writes beside each CSV. No readable meta: "unknown", never true.
Each rule row has `weights` after its tax fields (26.13): the target weights after each forward session's decision, read from the
run's own decision records.
Baselines (plan/15): the fixed list in engine/baselines.py is scored with the same capital, limits and
costs and written to a top-level `baselines` list, apart from `results`. It is the same whatever
--candidates and --rules hold, and no flag changes it. Each entry has `status`: "ran", "no bars" (a
symbol's file is missing, unreadable or too short; `reason` says which) or "not built". A baseline
that cannot run never stops the candidates from being scored. Contract: docs/specs/loop-log.md.
Since chunk 15.3 all four run: `dual-momentum` over SPY, QQQ, IWM and IEF through run_multi, and `btc-trend`
on BTC/USD loaded as crypto, run on every calendar day and its curve then cut to the benchmark's dates.
Opens (plan/14): a top-level `opens`, just before `baselines`: for each symbol loaded, [date, open] for
each of its forward days, from the bars already loaded. scripts/sim_gap.py reads it.
Cost sweep (plan/14): each result has `stressed`, the same rule run again at STRESS_MULTIPLIER (2) times the
costs and compared with the benchmark run again at those costs, and `fragile`: true when the rule beats the
benchmark's return at the base costs and not at the doubled ones, false when at both, null when not at the
base costs. Top level, just before `opens`: `costs_used` (the costs as loaded) and `cost_model`
(engine.broker.COST_MODEL). The baselines are not run at doubled costs. Every older field is as it was.
AI trader (plan/12): with --ai-decisions <folder>, the decision log in that folder (engine/ai_trader.py) is
replayed through the same engine, capital, limits and costs, and scored as one more entry of `results`, the
last: `"kind": "ai_trader"`, `"rule": null`, `"label": "AI trader"`, `"current": false`, every other key a
rule's entry has (`stressed` and `fragile` too), then `decisions` (files replayed). A top-level
`ai_trader_note`, just before `costs_used`, is null, or one line saying why there is no entry or which files
were not replayed. A bad log never stops the rules from being scored, and the exit is still 0. Without the
flag the file is byte for byte what it was. Contract: docs/specs/loop-log.md, "AI trader in the forward file".
After tax (plan/14): each result ends with `realised_pnl` (net realised P&L of its base run, in dollars),
`start_equity` and `end_equity` (its curve's first and last points, not rounded); the AI trader's entry has
them before `decisions`. The benchmark's three are the top-level `benchmark_result`, just after
`benchmark_curve`. No tax rate is read or applied here: scripts/loop_scorecard.py --tax works out the
after-tax return from these. Every older field is as it was. Contract: docs/specs/loop-log.md, "After-tax
fields in the forward file".
Shadow (plan/18, chunk 18.8): a top-level `shadow`, the last key: SHADOW_RULE, the rule in force on the loop's day one,
scored like a candidate at the base costs and never changed, so a rule change can be compared with never changing
(scripts/loop_decision.py's evidence bar, scripts/loop_scorecard.py's `shadow` section). Contract: docs/specs/loop-log.md.
Trial registry (plan/18, chunk 18.1): with --trials <file>, each entry of `results` that the registry has not
counted yet (engine/trials.py: same rule, same forward start) is added to it, once. The forward file is the same.
Generated rules (plan/19, chunk 19.3): with --generated <file> (generated.yaml on paper-config, written by
scripts/loop_generate.py), its entries are checked like candidates and scored like them, after the candidates; a
missing file is an empty list. An entry that trades as the rule in force or a candidate does (engine.loop_log.rule_key)
is scored once, as that entry. A generated entry of `results` ends with `"generated": true`; no other entry has the
key, so without the flag (or with an empty file) the forward file is byte for byte what it was. With --trials each
scored generated entry is a registry line like any other result, so N counts it.
Crypto drawdown (plan/27, chunk 27.9): a crypto entry of `results` and the btc-trend baseline row also carry
`max_drawdown_all_days`, the drawdown of the curve before the cut to the benchmark's dates. Reported only.
Idle cash in a T-bill fund (plan/23, chunk 23.2; ADR-0043): with --cash-symbol BIL every entry of `results` (the rule
in force, each candidate, each generated rule, the AI trader's replay) and the shadow hold their idle share in BIL: a rule
runs as engine.strategies.Rotate(rule, "BIL") through run_multi on {symbol, BIL}, so a rule at 100% holds no BIL; the AI
trader's targets get the rest of 1 in BIL (`IdleIn`). The benchmark (SPY held) and the fixed baselines hold no idle cash
and are the same on both bases. The file then has a top-level `cash_basis: "bil"`, just before `costs_used`. One basis for
the whole file: when BIL's bars cannot serve every forward day (no file, a missing or extra date, another clock, another
adjustment than the benchmark's), every entry is scored on basis none, there is no `cash_basis`, and `cash_basis_note`
says why. A crypto pair holds no BIL (another asset class and calendar): with the flag on, a crypto entry is not run,
with that reason, so no entry of the file is on basis none. The flag never enters a rule (results[].rule and
engine.loop_log.rule_key are the same). Without the flag the file is byte for byte what it was. BIL's bars come from
<bars-dir>/BIL.csv like any symbol's; --list-symbols names it when the flag is given.
Paper simulation only; no orders, no keys.
"""
import argparse
import copy
import json
import sys
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from functools import partial  # noqa: E402

import yaml  # noqa: E402

from engine import ai_trader, baselines, loop_log, paper_rules, trials, warmup  # noqa: E402
from engine.backtest import run, run_multi  # noqa: E402
from engine.broker import COST_MODEL, SimBroker, load_costs, scale_costs  # noqa: E402
from engine.data import DataError, SessionClock, load_bars_csv  # noqa: E402
from engine.fetch import includes_dividends, meta_path  # noqa: E402
from engine.governor import load_limits  # noqa: E402
from engine.ledger import Ledger  # noqa: E402
from engine.metrics import compare, max_drawdown  # noqa: E402
from engine.strategies import Rotate  # noqa: E402

FORWARD_START = date(2026, 12, 3)
CAPITAL = 2000.0
GATE_DD = 0.75
STRESS_MULTIPLIER = 2       # the second run of each rule and of the benchmark: this many times the costs
UNKNOWN = "unknown"
TOO_FEW = "too few days: {n} forward day, a return needs at least 2"      # 26.4: an entry's reason (A12)
AI_KIND, AI_LABEL = "ai_trader", "AI trader"    # the AI trader's entry of `results` (plan/12)
# The never-change shadow (plan/18, chunk 18.8; ADR-0036): the rule in force on the loop's day one, the first line of
# log/decisions.jsonl on paper-config (2026-12-05), carried forward without change. Fixed here: no file or flag moves it.
SHADOW_RULE = {"symbol": "QQQ", "strategy": "buyhold", "vol_target": 0.15}
SHADOW_SINCE = "2026-12-05"


class IdleIn:
    """The AI trader's replay with its idle share in `alt` (23.2): its targets, and `alt` gets the rest of 1 on top of
    any weight the targets give it. `{}` (cash) is all `alt`. Rotate is this for a one-symbol rule."""

    def __init__(self, inner, alt):
        self.inner, self.alt = inner, alt

    def target_weights(self, bars, ctx):
        w = dict(self.inner.target_weights(bars, ctx))
        w[self.alt] = w.get(self.alt, 0.0) + max(0.0, 1.0 - sum(w.values()))
        return w


def candidates(path, rules_path, generated_path=None):
    """[(rule, current)] for the rule in force and each candidate, then [(rule, False, True)] for each entry of
    `generated_path` (19.3) that trades as none of those (engine.loop_log.rule_key). A missing generated file is
    empty. Every entry is checked by engine.paper_rules.check; a bad one raises RulesError."""
    out = []
    cur = paper_rules.load(rules_path) if rules_path else None
    if cur:
        out.append(({k: v for k, v in cur.items() if k not in ("set_on", "set_by", "reason")}, True))
    seen = {loop_log.rule_key(o[0]) for o in out}         # 26.4: a rule written another way is the same rule
    for c in paper_rules.read(path) or []:
        paper_rules.check({**c, "set_on": FORWARD_START, "reason": "candidate"})
        k = loop_log.rule_key(c)
        if k not in seen:
            seen.add(k)
            out.append((c, False))
    if generated_path is not None and Path(generated_path).exists():
        for c in paper_rules.read(generated_path) or []:
            paper_rules.check({**c, "set_on": FORWARD_START, "reason": "generated"}, strict=False)  # stored history (D19)
            k = loop_log.rule_key(c)
            if k not in seen:
                seen.add(k)
                out.append((c, False, True))
    return out


def _all_days_drawdown(curve):
    """The deepest fall from a running peak over a curve of every calendar day (27.9, D106), before the cut."""
    return max_drawdown([float(p.equity) for p in curve])


def decision_weights(led, curve):
    """The target weights after each session's decision, `[[date, {symbol: weight}], ...]` for each date of `curve`
    (26.13, TW-2, D91). The engine writes a `decision` record only when the targets change, so a session without
    one keeps the targets before it; a session before any decision holds `{}`. Read from the run's own ledger,
    not recomputed from bars."""
    by_day = {r["payload"]["sim_date"]: r["payload"]["targets"] for r in led if r["kind"] == "decision"}
    held, out = {}, []
    for p in curve:
        held = by_day.get(p.date.isoformat(), held)
        out.append([p.date.isoformat(), {k: round(float(v), 6) for k, v in held.items()}])
    return out


def _curve(rule, bars, end, limits, costs, pnl=False, keep=None, all_days=False, *, weights=None, cash=None):
    """`_run` of the rule's strategy. A crypto pair runs as crypto, as the btc-trend baseline does (20.6): the run
    steps through every calendar day, then the curve is cut to the dates in `keep` (the benchmark's), so the base
    run and the doubled-cost run both cover exactly those dates. With `all_days`, a crypto rule's answer has one
    more item at the end: the drawdown of the curve before that cut (27.9).
    `cash`, (symbol, bars) of the cash fund (23.2): the rule runs as Rotate(rule, symbol) through run_multi on
    {rule's symbol: bars, symbol: its bars}, so its idle share is held in the fund. Never for a crypto pair."""
    crypto = paper_rules.is_crypto(rule["symbol"])
    extra = {"runner": partial(run, asset_class="crypto")} if crypto else {}   # equity keeps `_run`'s own default
    strategy = paper_rules.build({**rule, "set_on": FORWARD_START, "reason": "-"})
    if cash is not None:
        if crypto:
            raise ValueError(f"{rule['symbol']}: a crypto pair holds no {cash[0]}")
        strategy, bars = Rotate(strategy, cash[0]), {rule["symbol"]: bars, cash[0]: cash[1]}
        extra = {"runner": run_multi}
    got = _run(strategy, bars, end, limits, costs, pnl=pnl, weights=weights, **extra)
    full = _all_days_drawdown(got[0]) if crypto else None
    if crypto and keep is not None:
        got = ([p for p in got[0] if p.date in keep],) + got[1:]
        if weights is not None and weights[0] is not None:
            weights[0] = [x for x in weights[0] if date.fromisoformat(x[0]) in keep]
    return got + (full,) if all_days and crypto else got


def candidate_gap(rule, read, want, costs):
    """Why `rule` cannot be scored, or None. `read(sym, asset_class)` gives its symbol's bars; `want` is the
    benchmark's forward dates. Same answers as a baseline's (`score_baselines`): the file, the crypto costs, and a
    completed bar on every benchmark date; then, for a stock, no bar on another forward date (26.4); then
    engine.warmup's: bars back to the first month or week the rule reads before FORWARD_START. A gap is the
    entry's alone, never the file's."""
    sym = rule["symbol"]
    crypto = paper_rules.is_crypto(sym)
    try:
        mine = read(sym, "crypto" if crypto else "us_equity")
    except (OSError, DataError, ValueError) as e:
        missing = isinstance(e, FileNotFoundError) or isinstance(e.__context__, FileNotFoundError)
        return f"{sym}: " + ("no bars file" if missing else f"bars file not readable ({type(e).__name__}: {e})")
    if crypto and "crypto" not in costs:
        return f"{sym}: the costs file has no crypto section"
    have = {x.date for x in mine}
    lost = next((d for d in want if d not in have), None)
    if lost is not None:
        return f"{sym}: no completed bar on {lost.isoformat()}, a forward day of the benchmark's"
    if not crypto:                                        # a pair has a bar on weekends, a stock none off a session
        extra = next((d for d in sorted(have) if d >= FORWARD_START and d not in set(want)), None)
        if extra is not None:
            return f"{sym}: has a bar on {extra.isoformat()}, not a forward day of the benchmark's"
    return warmup.gap(rule, have, FORWARD_START)


def _run(strategy, bars, end, limits, costs, runner=run, pnl=False, *, weights=None):
    """One strategy from FORWARD_START to `end` on a fresh CAPITAL: (curve, fills, refusals).

    `bars` is one symbol's bars for `run`, or {symbol: bars} for `run_multi` (the AI trader's replay and a
    baseline over several symbols).
    With `pnl`, a fourth item: the run's net realised P&L in dollars (SimBroker.realised_pnl).
    `weights`, an empty list: `decision_weights` of the run is put in it as its one item (26.13).
    """
    with tempfile.TemporaryDirectory() as tmp:
        led = Ledger(Path(tmp) / "l.jsonl")
        broker = SimBroker(CAPITAL, limits, costs, led)
        curve = runner(strategy, bars, broker, led, FORWARD_START, end)
        if curve[0].date < FORWARD_START:
            raise RuntimeError("scored a date inside the holdout")
        if weights is not None:
            weights[:] = [decision_weights(led, curve)]
        out = (curve, sum(1 for r in led if r["kind"] == "fill"), sum(1 for r in led if "refus" in r["kind"]))
        return out + (float(broker.realised_pnl),) if pnl else out


def bars_file(bars_dir, sym):
    """Where a symbol's bars are: <bars-dir>/<SYMBOL>.csv, a `/` in the symbol written as `_` (BTC_USD.csv)."""
    return Path(bars_dir) / f"{sym.replace('/', '_')}.csv"


def price_series(csv_path, sym):
    """Which price series a bars file holds, from the meta JSON engine.fetch.write_bars wrote beside it.

    {"symbol", "feed", "adjustment", "dividends"}. `dividends` is True or False for an adjustment
    fetch_bars.py takes, and None with adjustment "unknown" when the meta file is missing, is not
    JSON, describes another symbol or a crypto fetch (no adjustment applies there), or names no
    such adjustment. Unknown is never reported as True.

    A crypto pair (`paper_rules.is_crypto`) is described as crypto (20.7): its entry has adjustment "unknown",
    dividends None and the extra key `asset_class: "crypto"`, whatever its meta file says; only its feed is read.
    """
    out = {"symbol": sym, "feed": UNKNOWN, "adjustment": UNKNOWN, "dividends": None}
    crypto = paper_rules.is_crypto(sym)
    try:
        meta = json.loads(Path(meta_path(csv_path)).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {**out, "asset_class": "crypto"} if crypto else out
    if crypto:      # 20.7: a pair's entry says crypto; no adjustment applies to it, so the scorecard skips that check
        feed = meta.get("feed") if isinstance(meta, dict) and meta.get("symbol") == sym else None
        return {**out, "feed": feed if isinstance(feed, str) and feed else UNKNOWN, "asset_class": "crypto"}
    if not isinstance(meta, dict) or meta.get("symbol") != sym or meta.get("asset_class", "us_equity") != "us_equity":
        return out
    div = includes_dividends(meta.get("adjustment"))
    if div is None:
        return out
    feed = meta.get("feed")
    return {**out, "feed": feed if isinstance(feed, str) and feed else UNKNOWN,
            "adjustment": meta["adjustment"], "dividends": div}


def score_baselines(read, bcurve, limits, costs):
    """The forward file's `baselines` list: every entry of engine.baselines.BASELINES, in its order.

    `read(sym, asset_class)` gives a symbol's completed bars; `bcurve` is the benchmark's curve, or None
    when there are no forward days. Nothing here reads the candidates or the rules file. An entry that ran
    has total_return, max_drawdown, fills, refusals and curve; any other has `reason` instead.

    A baseline's symbols are read in its own order and the first that cannot be used gives the reason.
    One US equity symbol runs through `run`, as a candidate does; several through `run_multi`, the first
    symbol's dates being the sessions. A crypto symbol runs through `run` on every calendar day it has a
    bar, and its curve is then cut to the benchmark's dates; it needs a completed bar on each of them.
    """
    out = []
    for b in baselines.BASELINES:
        row = {"id": b.id, "label": b.label, "symbols": list(b.symbols), "parameters": dict(b.parameters)}
        out.append(row)
        if not b.built:
            row.update(status="not built", reason="its strategy has not shipped yet")
            continue
        if not bcurve:
            row.update(status="no bars", reason="no forward days yet")
            continue
        if len(bcurve) < 2:
            row.update(status="no bars", reason=TOO_FEW.format(n=len(bcurve)))
            continue
        crypto = b.asset_class == "crypto"
        feeds, gap = {}, None
        for sym in b.symbols:
            try:
                feeds[sym] = read(sym, b.asset_class)
            except (OSError, DataError, ValueError) as e:     # load_bars_csv turns a missing file into a DataError
                missing = isinstance(e, FileNotFoundError) or isinstance(e.__context__, FileNotFoundError)
                gap = f"{sym}: " + ("no bars file" if missing else f"bars file not readable ({type(e).__name__})")
                break
        if gap is None:
            gap = baselines.history_gap(b.id, [x for mine in feeds.values() for x in mine], FORWARD_START)
        if gap is None and crypto and "crypto" not in costs:  # the broker would refuse every order: not a run
            gap = f"{b.symbols[0]}: the costs file has no crypto section"
        want = [p.date for p in bcurve]
        for sym, mine in feeds.items() if gap is None else ():
            if crypto:                                        # bars every calendar day: each session needs one
                have = {x.date for x in mine}
                lost = next((d for d in want if d not in have), None)
                if lost is not None:
                    gap = f"{sym}: no completed bar on {lost.isoformat()}, a forward day of the benchmark's"
            elif [x.date for x in mine if x.date >= FORWARD_START] != want:
                gap = f"{sym}: its forward dates are not the benchmark's"
            if gap:
                break
        if gap:
            row.update(status="no bars", reason=gap)
            continue
        strategy = baselines.build(b.id)
        if crypto:
            curve, fills, refusals = _run(strategy, feeds[b.symbols[0]], want[-1], limits, costs,
                                          partial(run, asset_class="crypto"))
            keep = set(want)
            all_days = _all_days_drawdown(curve)              # 27.9: before the cut; reported only
            curve = [p for p in curve if p.date in keep]      # as engine/grid.py: the benchmark's sessions only
        elif len(feeds) > 1:
            curve, fills, refusals = _run(strategy, feeds, want[-1], limits, costs, run_multi)
        else:
            curve, fills, refusals = _run(strategy, feeds[b.symbols[0]], want[-1], limits, costs)
        m = compare(curve, [(p.date, p.equity) for p in bcurve])["strategy"]
        row.update(status="ran", total_return=m["total_return"], max_drawdown=m["max_drawdown"], fills=fills,
                   refusals=refusals, curve=[[p.date.isoformat(), round(p.equity, 2)] for p in curve])
        if crypto:
            row["max_drawdown_all_days"] = all_days
    for row, b in zip(out, baselines.BASELINES):
        if b.asset_class == "crypto":                     # 20.9: crypto costs are guesses; the key is last, any status
            row["costs_assumed"] = True
    return out


def _result(rule, label, current, base, curve2, bcurve, bcurve2):
    """One entry of `results`. `base` is `_run`'s answer with `pnl` at the costs as loaded; `curve2` and
    `bcurve2` are the entry's curve and the benchmark's at STRESS_MULTIPLIER times those costs."""
    curve, fills, refusals, realised = base
    m = compare(curve, [(p.date, p.equity) for p in bcurve])
    s, bm = m["strategy"], m["benchmark"]
    m2 = compare(curve2, [(p.date, p.equity) for p in bcurve2])
    beats = s["total_return"] >= bm["total_return"]
    beats2 = m2["strategy"]["total_return"] >= m2["benchmark"]["total_return"]      # the same rule as `beats`
    return {
        "rule": rule, "label": label, "current": current,
        "total_return": s["total_return"], "max_drawdown": s["max_drawdown"],
        "benchmark_return": bm["total_return"], "benchmark_max_drawdown": bm["max_drawdown"],
        "beats_return": s["total_return"] >= bm["total_return"],
        "drawdown_ok": s["max_drawdown"] <= GATE_DD * bm["max_drawdown"] if bm["max_drawdown"] else None,
        "fills": fills, "refusals": refusals,
        "curve": [[p.date.isoformat(), round(p.equity, 2)] for p in curve],
        # the two below are new with the cost sweep; every key above is as it was
        "stressed": {"cost_multiplier": STRESS_MULTIPLIER, "total_return": m2["strategy"]["total_return"],
                     "max_drawdown": m2["strategy"]["max_drawdown"],
                     "benchmark_return": m2["benchmark"]["total_return"], "beats_return": beats2},
        "fragile": (not beats2) if beats else None,
        # the three below are new with the after-tax line (14.5), the grid's names; no rate is applied here
        "realised_pnl": realised, "start_equity": s["start_equity"], "end_equity": s["end_equity"]}


def list_symbols(cands, ai_dir=None, bench="SPY", cash=None):
    """26.6 (D70): the sorted symbols the daily simulation must fetch, from the one place that knows what it scores:
    the benchmark, every rule in `cands` (the rule in force, the candidates, the generated rules) and every symbol
    a decision file in `ai_dir` names, whether or not it is still a candidate. A log that cannot be loaded
    (no folder, a refused file) adds none: ai_replay says why in ai_trader_note and scores the rules alone.
    `cash`: the --cash-symbol (23.2), fetched too when given."""
    out = {bench} | {c[0]["symbol"] for c in cands} | ({cash} if cash else set())
    if ai_dir is not None:
        try:
            out |= {sym for d in ai_trader.load_dir(ai_dir) for sym in d["targets"]}
        except ai_trader.AITraderError:
            pass
    return sorted(out)


def _left_out(replay, fwd):
    """One line naming each decision file the replay did not use, and why."""
    first, last = fwd[0].isoformat(), fwd[-1].isoformat()
    parts = []
    for session, why in replay.unused:
        if session == first:
            why = "the first forward day, which has no close before it"
        elif isinstance(session, str) and session > last:           # ISO dates sort as text
            why = "after the last forward day"
        elif isinstance(session, str) and first < session < last:
            why = "not a forward day of the benchmark's"
        parts.append(f"{session} ({why})")
    n = len(parts)
    return f"{n} decision file{'' if n == 1 else 's'} not replayed: " + "; ".join(parts)


def ai_replay(folder, bench, fwd, read, describe):
    """Get the AI trader's decision log ready to run: (replay, feeds, series, note).

    `folder` holds the decision files (engine.ai_trader.load_dir); `fwd` is the benchmark's forward dates;
    `read(sym)` gives a symbol's completed bars and `describe(sym)` its price series. `feeds` has the
    benchmark first, then every other symbol a replayed file names, and `series` their price series.
    When the log cannot be scored, `replay` is None and `note` is one line saying why: the folder is
    missing or empty, a file is refused, there are no forward days, no file can be replayed yet, or a
    symbol of a replayed file has no bars, bars on other forward days than the benchmark's, or bars
    fetched with another adjustment than the benchmark's. Otherwise `note` is None, or names the files
    left out of the replay. Nothing here raises for a bad log.
    """
    try:
        decisions = ai_trader.load_dir(folder)
        if not decisions:
            return None, None, None, "no decision file in the folder"
        if not fwd:
            return None, None, None, "no forward days yet"
        replay = ai_trader.Replay(decisions, fwd)
    except ai_trader.AITraderError as e:
        return None, None, None, f"decision log refused: {e}"
    if not replay.used:
        return None, None, None, "no decision file can be replayed yet: " + _left_out(replay, fwd)
    named = {sym for d in decisions if d["session"] in replay.used for sym in d["targets"]}
    feeds, series = {}, {}
    for sym in [bench] + sorted(named - {bench}):
        try:
            mine = read(sym)
        except (OSError, DataError, ValueError):          # a missing file is a DataError from load_bars_csv
            return None, None, None, f"{sym}: no bars file that can be read"
        if [x.date for x in mine if x.date >= FORWARD_START] != fwd:
            return None, None, None, f"{sym}: its forward dates are not the benchmark's"
        feeds[sym], series[sym] = mine, describe(sym)
        if series[sym]["adjustment"] != series[bench]["adjustment"]:
            return None, None, None, (f"{sym}: its bars' adjustment is {series[sym]['adjustment']!r}, the "
                                      f"benchmark's is {series[bench]['adjustment']!r}")
    return replay, feeds, series, (_left_out(replay, fwd) if replay.unused else None)


def score_shadow(read, bcurve, limits, costs, cash=None):
    """The forward file's `shadow` (18.8): SHADOW_RULE scored from FORWARD_START at the base costs, as a candidate is.
    `cash`: (symbol, bars) of the cash fund, as for a candidate (23.2), or None.

    {rule, label, since, status, ...}: with status "ran", total_return, max_drawdown, fills, refusals and curve on the
    benchmark's dates; otherwise "no bars" and `reason`. It never stops the rules from being scored."""
    row = {"rule": dict(SHADOW_RULE), "label": paper_rules.label(SHADOW_RULE), "since": SHADOW_SINCE}
    if not bcurve:
        return {**row, "status": "no bars", "reason": "no forward days yet"}
    if len(bcurve) < 2:
        return {**row, "status": "no bars", "reason": TOO_FEW.format(n=len(bcurve))}
    want = [p.date for p in bcurve]
    sym = SHADOW_RULE["symbol"]
    try:
        bars = read(sym)
    except (OSError, DataError, ValueError) as e:
        return {**row, "status": "no bars", "reason": f"{sym}: bars file not readable ({type(e).__name__})"}
    if [x.date for x in bars if x.date >= FORWARD_START] != want:
        return {**row, "status": "no bars", "reason": f"{sym}: its forward dates are not the benchmark's"}
    curve, fills, refusals = _curve(SHADOW_RULE, bars, want[-1], limits, costs, cash=cash)
    m = compare(curve, [(p.date, p.equity) for p in bcurve])["strategy"]
    return {**row, "status": "ran", "total_return": m["total_return"], "max_drawdown": m["max_drawdown"],
            "fills": fills, "refusals": refusals, "curve": [[p.date.isoformat(), round(p.equity, 2)] for p in curve]}


def forward_opens(load):
    """The forward file's `opens`: {symbol: [[date, open], ...]} for each symbol in `load`, its forward days only."""
    return {sym: [[x.date.isoformat(), float(x.open)] for x in bars if x.date >= FORWARD_START]
            for sym, bars in load.items()}


def last_bars(bars):
    """The benchmark's last two completed bars as [{date, close, volume}], oldest first (20.1).

    Two runs on neighbouring days can be compared on the date they share (scripts/compare_forward_bars.py).
    """
    return [{"date": x.date.isoformat(), "close": float(x.close), "volume": float(x.volume)} for x in bars[-2:]]


class ForwardDataError(Exception):
    """The benchmark is not the complete series of sessions the file must be scored on (26.3, D65)."""


def last_completed_session(now, clock):
    """The last XNYS session whose close is at or before `now` (a timezone-aware instant). At 23:43 UTC and at
    00:10 UTC the day after, it is the same session: a date is complete only after its own close."""
    today = now.astimezone(timezone.utc).date()
    for s in reversed(clock.sessions(today - timedelta(days=10), today)):
        if clock.close(s) <= now:
            return s
    raise ForwardDataError(f"no XNYS session closed in the 10 days before {now.isoformat()}")


def check_benchmark(bars_dir, bench, now):
    """Refuse a benchmark that is not every completed session from FORWARD_START to the last one at `now`.

    Stale: its last completed bar is not the last completed session (both dates are named). A hole or an extra
    date inside the forward window names the date. Without exchange_calendars the sessions are not known, so
    nothing is checked (the loader itself is then as lax). Raises ForwardDataError; returns None."""
    clock = SessionClock(min(FORWARD_START, now.date() - timedelta(days=20)), now.date())
    if not clock.uses_calendar:
        return
    path = bars_file(bars_dir, bench)
    try:
        bars = [x for x in load_bars_csv(str(path), symbol=bench) if x.known_at <= now]
    except DataError as e:
        raise ForwardDataError(f"benchmark {bench} ({path}): {e}") from e
    want = last_completed_session(now, clock)
    have = bars[-1].date if bars else None
    if have != want:
        raise ForwardDataError(f"benchmark {bench} is stale or ahead: its last completed bar is "
                               f"{have.isoformat() if have else 'none'}, the last completed XNYS session at "
                               f"{now.isoformat()} is {want.isoformat()}")
    got = {x.date for x in bars if x.date >= FORWARD_START}
    sessions = set(clock.sessions(FORWARD_START, want)) if want >= FORWARD_START else set()
    for d in sorted(sessions - got):
        raise ForwardDataError(f"benchmark {bench} misses the XNYS session {d.isoformat()} inside the forward window")
    for d in sorted(got - sessions):
        raise ForwardDataError(f"benchmark {bench} has an extra date {d.isoformat()} that is not an XNYS session")


def cash_refusal(rule, cash):
    """Why a rule cannot hold its idle share in the fund `cash`, or None (23.2). A crypto pair: another asset class
    and calendar (the grid refuses such an `out` too). A rule on the fund itself: Rotate needs another symbol."""
    sym = rule["symbol"]
    if paper_rules.is_crypto(sym):
        return (f"{sym}: a crypto pair holds no {cash} (another asset class and calendar), and this file is on the "
                f"{cash} cash basis; it is scored on basis none, in a run without --cash-symbol")
    if sym == cash:
        return f"{sym}: the rule trades the cash fund itself, so its idle share has no other place on the {cash} basis"
    return None


def _on(cash):
    """The `cash` keyword for a call, only when the run is on a cash basis: off, every call is the one it was."""
    return {} if cash is None else {"cash": cash}


def _basis(res, cash, note):
    """23.2: `cash_basis` when the run is on the fund, `cash_basis_note` when it was asked for and fell back; neither
    without the flag. Just before `costs_used`."""
    if cash is not None:
        res["cash_basis"] = cash[0].lower()
    elif note is not None:
        res["cash_basis_note"] = note


def cash_gap(cash, mine, bench_bars, fwd, mine_series, bench_series):
    """Why the cash fund's bars cannot serve this run, or None (23.2, decision 7). `mine`: its completed bars; `fwd`:
    the benchmark's forward dates; `*_series`: `price_series` of the fund and of the benchmark. It needs exactly the
    benchmark's forward dates, the benchmark's clock on each (run_multi sizes on one clock) and the benchmark's
    adjustment (the scorecard refuses a file that mixes them)."""
    have = {x.date: x for x in mine}
    lost = next((d for d in fwd if d not in have), None)
    if lost is not None:
        return f"{cash}: no completed bar on {lost.isoformat()}, a forward day of the benchmark's"
    extra = next((d for d in sorted(have) if d >= FORWARD_START and d not in set(fwd)), None)
    if extra is not None:
        return f"{cash}: has a bar on {extra.isoformat()}, not a forward day of the benchmark's"
    clock = {x.date: x.known_at for x in bench_bars}
    off = next((d for d in fwd if have[d].known_at != clock[d]), None)
    if off is not None:
        return f"{cash}: its bar of {off.isoformat()} is complete at another time than the benchmark's"
    if mine_series["adjustment"] != bench_series["adjustment"]:
        return (f"{cash}: its bars' adjustment is {mine_series['adjustment']!r}, the benchmark's is "
                f"{bench_series['adjustment']!r}")
    return None


def simulate(cands, bars_dir, limits, costs, bench="SPY", now=None, ai_dir=None, cash_symbol=None):
    """The forward file as a dict. `ai_dir`: the AI trader's decision folder, or None to leave it out.
    `cash_symbol` (23.2): hold every entry's idle share in this fund (BIL), or None for basis none, as before."""
    now = now or datetime.now(timezone.utc)
    load, series = {}, {}

    def read(sym, asset_class="us_equity"):               # a baseline's bars: loaded, never added to `series`
        if sym not in load:
            load[sym] = tuple(x for x in load_bars_csv(str(bars_file(bars_dir, sym)), symbol=sym,
                                                       asset_class=asset_class)
                              if x.known_at <= now)       # drop today's bar before it is complete
        return load[sym]

    def bars(sym, asset_class="us_equity"):
        if sym not in series:
            series[sym] = price_series(bars_file(bars_dir, sym), sym)
        return read(sym, asset_class)

    used = copy.deepcopy(costs)                           # the costs as loaded, for `costs_used`
    b = bars(bench)
    fwd = [x.date for x in b if x.date >= FORWARD_START]
    cash, cash_note = None, None                          # 23.2: (symbol, bars) when on; one basis for the whole file
    if cash_symbol is not None:
        had = set(load)
        try:
            mine = read(cash_symbol)
        except (OSError, DataError, ValueError) as e:     # load_bars_csv turns a missing file into a DataError
            missing = isinstance(e, FileNotFoundError) or isinstance(e.__context__, FileNotFoundError)
            cash_note = f"{cash_symbol}: " + ("no bars file" if missing else f"bars file not readable ({type(e).__name__})")
        else:
            cash_note = cash_gap(cash_symbol, mine, b, fwd, price_series(bars_file(bars_dir, cash_symbol), cash_symbol),
                                 series[bench])
        if cash_note is None:
            bars(cash_symbol)                             # in `series`, so the scorecard checks its adjustment
            cash = (cash_symbol, read(cash_symbol))
        else:
            cash_note = f"basis none for every entry: {cash_note}"
            for sym in set(load) - had:                   # loaded for the fund alone: as if never asked for
                del load[sym]
    res = {"forward_start": FORWARD_START.isoformat(), "last_date": fwd[-1].isoformat() if fwd else None,
           "days": len(fwd), "benchmark": bench, "benchmark_series": series[bench], "series": series,
           "results": []}
    if not fwd:
        rows = score_baselines(read, None, limits, costs)
        if ai_dir is not None:
            res["ai_trader_note"] = ai_replay(ai_dir, bench, fwd, read, None)[3]
        _basis(res, cash, cash_note)
        res["costs_used"], res["cost_model"] = used, COST_MODEL
        res["opens"], res["baselines"] = forward_opens(load), rows
        res["last_bars"] = last_bars(b)                   # 20.1: additive, before the shadow, which stays last
        res["shadow"] = score_shadow(read, None, limits, costs, **_on(cash))
        return res
    bcurve, _, _, bpnl = _curve({"symbol": bench, "strategy": "buyhold"}, b, fwd[-1], limits, costs, pnl=True)
    res["benchmark_curve"] = [[p.date.isoformat(), round(p.equity, 2)] for p in bcurve]
    res["benchmark_result"] = {"realised_pnl": bpnl, "start_equity": float(bcurve[0].equity),
                               "end_equity": float(bcurve[-1].equity)}      # 14.5: the base run, not rounded
    doubled = scale_costs(costs, STRESS_MULTIPLIER)
    bcurve2, _, _ = _curve({"symbol": bench, "strategy": "buyhold"}, b, fwd[-1], limits, doubled)
    keep, not_run, few = set(fwd), [], len(fwd) < 2       # one day has no return: every entry says so (26.4)
    for c, current, *made in cands:                      # a third item, true: a generated rule (19.3)
        gap = TOO_FEW.format(n=len(fwd)) if few else candidate_gap(c, read, fwd, costs)   # 20.6, 26.4: this entry's alone
        if not gap and cash is not None:                  # 23.2: never scored on basis none in a file on the cash basis
            gap = cash_refusal(c, cash[0])
        if gap:
            not_run.append({"rule": c, "label": paper_rules.label(c), "current": current, "reason": gap})
            continue
        asset_class = "crypto" if paper_rules.is_crypto(c["symbol"]) else "us_equity"
        wt = []
        base = _curve(c, bars(c["symbol"], asset_class), fwd[-1], limits, costs, pnl=True, keep=keep, all_days=True,
                      weights=wt, cash=cash)
        full = base[4] if len(base) > 4 else None         # 27.9: a pair's drawdown before the cut
        base = base[:4]
        curve2, _, _ = _curve(c, bars(c["symbol"], asset_class), fwd[-1], limits, doubled, keep=keep, cash=cash)
        res["results"].append(_result(c, paper_rules.label(c), current, base, curve2, bcurve, bcurve2))
        if wt and wt[0] is not None:                      # 26.13: right after the tax fields; `generated` stays last
            res["results"][-1]["weights"] = wt[0]
        if paper_rules.is_crypto(c["symbol"]):            # 20.9: its costs are guesses (config/costs.yaml); no evidence
            res["results"][-1]["costs_assumed"] = True
            res["results"][-1]["max_drawdown_all_days"] = full     # 27.9: reported only, after costs_assumed
        if made and made[0]:
            res["results"][-1]["generated"] = True        # additive, last: every other key is as it was
    if ai_dir is not None:                                # after every rule: a bad log costs them nothing
        had = set(load)
        replay, feeds, described, note = (None, None, None, TOO_FEW.format(n=len(fwd))) if few else \
            ai_replay(ai_dir, bench, fwd, read, lambda sym: price_series(bars_file(bars_dir, sym), sym))
        if replay is not None:
            strategy = replay
            if cash is not None:                          # 23.2: the rest of its targets in the fund, as a rule's
                strategy, feeds = IdleIn(replay, cash[0]), {**feeds, cash[0]: cash[1]}
            try:
                base = _run(strategy, feeds, fwd[-1], limits, costs, run_multi, pnl=True)
                curve2, _, _ = _run(strategy, feeds, fwd[-1], limits, doubled, run_multi)
            except (DataError, ValueError) as e:          # an AITraderError is a ValueError
                replay, note = None, f"replay failed ({type(e).__name__}: {e})"
        if replay is None:
            for sym in set(load) - had:                   # bars loaded for the log alone: as if never asked for
                del load[sym]
        else:
            series.update((sym, d) for sym, d in described.items() if sym not in series)
            res["results"].append({"kind": AI_KIND,
                                   **_result(None, AI_LABEL, False, base, curve2, bcurve, bcurve2),
                                   "decisions": len(replay.used)})
        res["ai_trader_note"] = note
    if not_run:                                           # 20.6: only when there is one, so older files keep their keys
        res["not_run"] = not_run
    rows = score_baselines(read, bcurve, limits, costs)                 # at the base costs only
    _basis(res, cash, cash_note)
    res["costs_used"], res["cost_model"] = used, COST_MODEL
    res["opens"], res["baselines"] = forward_opens(load), rows          # every field above is as before
    res["last_bars"] = last_bars(b)                                    # 20.1: additive, before the shadow, which stays last
    res["shadow"] = score_shadow(read, bcurve, limits, costs, **_on(cash))   # 18.8: last, after `opens`, as it was
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--bars-dir")
    ap.add_argument("--out")
    ap.add_argument("--candidates", default=str(ROOT / "config" / "candidates.yaml"))
    ap.add_argument("--rules", default=str(ROOT / "config" / "paper_rules.yaml"))
    ap.add_argument("--limits", default=str(ROOT / "config" / "limits.yaml"))
    ap.add_argument("--costs", default=str(ROOT / "config" / "costs.yaml"))
    ap.add_argument("--now", type=datetime.fromisoformat, help="replay as of this UTC time (default: now)")
    ap.add_argument("--ai-decisions", help="optional: the AI trader's decision folder (ai_trader/); its log is "
                                           "replayed and scored as one more entry of results")
    ap.add_argument("--trials", help="optional: the trial registry (log/trials.jsonl, plan/18); each entry of "
                                     "results not yet counted is added to it. The forward file is the same with "
                                     "or without it")
    ap.add_argument("--generated", help="optional: generated.yaml (plan/19); its entries are scored like candidates "
                                        "and marked \"generated\": true. A missing file is an empty list")
    ap.add_argument("--cash-symbol", help="optional (plan/23, ADR-0043): hold every rule's idle share in this fund, "
                                          "e.g. BIL; the file gets cash_basis. Default: off, idle cash earns nothing")
    ap.add_argument("--list-symbols", action="store_true",
                    help="print the symbols to fetch, one per line (the benchmark, every rule, every symbol the "
                         "AI decisions name), and exit; needs no bars or --out")
    a = ap.parse_args(argv)
    if a.cash_symbol is not None and (not paper_rules.is_equity_ticker(a.cash_symbol) or a.cash_symbol == "SPY"):
        ap.error("--cash-symbol must be a US equity ticker other than the benchmark (SPY), e.g. BIL")
    if a.list_symbols:                                    # 26.6 (D70): one source for what is scored and fetched
        print("\n".join(list_symbols(candidates(a.candidates, a.rules, a.generated), a.ai_decisions,
                                      cash=a.cash_symbol)))
        return 0
    if not (a.bars_dir and a.out):
        ap.error("--bars-dir and --out are required (unless --list-symbols)")
    now = a.now.replace(tzinfo=timezone.utc) if a.now and a.now.tzinfo is None else a.now
    try:                                                  # 26.3: before anything is scored or written
        check_benchmark(a.bars_dir, "SPY", now or datetime.now(timezone.utc))
    except ForwardDataError as e:
        print(f"REFUSED: {e}; no forward file is written", file=sys.stderr)
        return 1
    res = simulate(candidates(a.candidates, a.rules, a.generated), a.bars_dir, load_limits(a.limits), load_costs(a.costs),
                   now=now, ai_dir=a.ai_decisions, cash_symbol=a.cash_symbol)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(res, indent=1, default=str))
    if a.trials:
        added = trials.append(a.trials, trials.from_forward(json.loads(json.dumps(res, default=str))))
        print(f"trial registry: {len(added)} line{'' if len(added) == 1 else 's'} added -> {a.trials}")
    print(f"forward days {res['days']} (from {res['forward_start']} to {res['last_date']}); "
          f"{sum(1 for r in res['results'] if r.get('kind') != AI_KIND)} rules scored -> {a.out}")
    bs = res["benchmark_series"]
    print(f"benchmark {bs['symbol']}: feed {bs['feed']}, adjustment {bs['adjustment']}, "
          f"dividends {({True: 'yes', False: 'no'}).get(bs['dividends'], 'unknown')}")
    if a.cash_symbol is not None:
        print(f"cash basis: {res['cash_basis']}" if "cash_basis" in res else f"cash basis: none ({res['cash_basis_note']})")
    for r in res["results"]:
        print(f"  {'*' if r['current'] else ' '} {r['label']}{' (generated)' if r.get('generated') else ''}: {r['total_return']:+.2%} vs SPY "
              f"{r['benchmark_return']:+.2%}, drop {r['max_drawdown']:.2%}; at {r['stressed']['cost_multiplier']}x "
              f"costs {r['stressed']['total_return']:+.2%} vs SPY {r['stressed']['benchmark_return']:+.2%}"
              + (" FRAGILE" if r["fragile"] else ""))
    if a.ai_decisions is not None:
        scored = any(r.get("kind") == AI_KIND for r in res["results"])
        print(f"    AI trader: {'scored' if scored else 'not scored'}"
              + (f" ({res['ai_trader_note']})" if res["ai_trader_note"] else ""))
    sh = res["shadow"]
    print(f"    never-change shadow {sh['label']}: " + (f"{sh['total_return']:+.2%}" if sh["status"] == "ran"
                                                      else f"{sh['status']} ({sh['reason']})"))
    for n in res.get("not_run", []):
        print(f"    {n['label']}: not run ({n['reason']})")
    for b in res["baselines"]:
        print(f"    baseline {b['label']}: " + (f"{b['total_return']:+.2%}, drop {b['max_drawdown']:.2%}"
                                                if b["status"] == "ran" else f"{b['status']} ({b['reason']})"))
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Scorecard of the daily loop's rule changes (plan/08, ADR-0030): did each change help?

  python3 scripts/loop_scorecard.py --decisions log/decisions.jsonl \
      --forward results/forward/2026-12-04.json --out results/scorecard.json

Exit 0: scorecard written (also when no change helped, or none can be scored yet).
Exit 2: bad input; a message on stderr, and the output file is not written or changed.

Reads the decision record (engine/loop_log.py) and the newest forward file (scripts/forward_sim.py).
For each `changed` decision it reports the return of the new rule, of the old rule and of the
benchmark from the close of the decision's day to the forward file's last day, and `helped`
(the new rule's return is greater than the old rule's). A rule with no curve in the forward file
reads "not tracked", never zero. A change with no forward day after it reads "not scored yet".
Information only (ADR-0030): it never blocks a change. Spec: docs/specs/loop-log.md, "Scorecard".

A decision's rule is matched to a curve with `engine.loop_log.rule_key`. A return is the ratio of
two points on a curve: every forward curve starts on 2026-12-03, so the file's `total_return` is
the return since that day, not since the change, and is not read.

Benchmark series (chunk 08.4): `forward.benchmark_series` and `forward.benchmark_note` say which
price series the benchmark is and whether it counts dividends in, from the forward file's
`benchmark_series`. Unless that says dividends are in, every `beat_benchmark` is null: no beat is
claimed against a benchmark without dividends or of an unknown series (a forward file from before
the field reads as unknown). A symbol fetched with another adjustment than the benchmark's is bad input.

Luck panel (chunk 08.5): the top-level `luck` section is about the rule in use (`results[].current`
in the forward file; on a day the rule changes, the new rule, see below): forward days, rules ever tried (the last decision line's `attempt_count`), its
forward return, the gap to its backtest return (each per year; the backtest figure comes from the
optional `--backtest`, a scripts/run_grid.py output, and is labelled "not evidence"), and one plain
sentence: "too early to tell" under 20 forward days, then how many more months of the same daily
lead over the benchmark would be needed before luck is an unlikely explanation. The test is the
one-sample test of the mean daily lead against zero at the 5% level, two-sided, at 5% divided by
the rules tried (Bonferroni), with the normal distribution's critical value. Formula, sources and
weaknesses: docs/specs/loop-log.md, "Luck panel". No lead figure and no verdict unless the
benchmark's series includes dividends.

Months needed (chunk 16.1): `days_needed` and `months_needed` are for a 9 in 10 chance that a real
lead of the size seen passes the test (`power`, 0.9), from the sample-size formula of the
NIST/SEMATECH e-Handbook, 7.2.2.2. The figure with no such allowance, which a real lead of that
size reaches only about half the time, stays as `days_needed_floor` and `months_needed_floor`.

Small samples (chunk 16.2): under 60 forward days (`TRUSTED_DAYS`) a lead that passes the test gets no
verdict: `verdict` is null and the sentence says the pass is not trusted yet, because the normal
distribution's critical value is too low for so few days. The statistic and the critical value are
still given. From 60 days the verdict is "luck is an unlikely explanation", as before.

The rule in use (chunk 16.3): when the last decision line is dated on or after the forward file's last
day and its `rule_after` is another rule than the one the forward file marks, the panel is about that
rule and `rule_note` says so. If the forward file has no curve for it, every forward figure and the
verdict are null and the sentence says there is no curve yet. Otherwise `rule_note` is null.

Baselines (chunk 15.4, plan 15 A3): the last section, `baselines`, says for each entry of the forward file's
`baselines` list whether the rule in use (the luck panel's) is ahead of it: the baseline's return and the
rule's over the forward days, each the ratio of its curve's last point to its first, and `ahead` (true, false,
or null with `note` saying why it is not known). A forward file with no `baselines` list gives no entries.
A baseline that ran with a curve on other dates than the benchmark's is bad input.

AI trader (chunk 12.3, plan 12 A2): an entry of `results` with `"kind": "ai_trader"` (scripts/forward_sim.py
--ai-decisions) is taken in: its `rule` is null and is not read, and its curve must have the benchmark curve's
dates, as a rule's must. It is no rule: it is never the rule in use, it is in no change, and no luck test is
run on it. Every section but `ai_trader` is byte for byte the same with and without it.

AI trader's section (chunk 12.5, plan 12 A3): the last section, `ai_trader`, is always there. With the entry:
`tracked` true, the forward days, the decision files replayed, the AI trader's return and the benchmark's over
the whole curve (each the ratio of its curve's last point to its first; the entry's `total_return` is not
read), `ahead` (true or false only when the benchmark's series includes dividends, else null, as
`beat_benchmark` is), fills and refusals. Without it: `tracked` false, every figure null, and `note` is the
forward file's `ai_trader_note` or "not in the forward file". Never a zero for what is not known. No luck test
is run on it and the section claims nothing more than "ahead". Spec: docs/specs/loop-log.md, "AI trader in the
scorecard".

After tax (chunk 14.5, plan 14 A3): with the optional `--tax <file>`, a last section, `after_tax`: the rate
read from that file (engine.tax.load_rate), and for each rule in the forward file and for the benchmark the
return before and after tax, by engine.metrics.after_tax_return on the forward file's `realised_pnl`,
`start_equity` and `end_equity` (ADR-0025: net realised gains only, open positions untaxed, losses give no
credit). With no rate (no file, or a file that is wrong) the section holds a null rate and the reason, and no
figures. A forward file without the three fields gives null figures and a note, not an error. The rate is
written to the output file and never printed. Without the flag there is no section, no file is read, and the
scorecard is byte for byte what it was. Spec: docs/specs/loop-log.md, "After tax in the scorecard".
Never-change shadow (chunk 18.8, plan 18 A8): when the forward file has `shadow` (the rule in force on the loop's
day one, carried forward unchanged), a `shadow` section after `ai_trader`: its return and the rule in use's over the
forward days, `ahead`, and for each change the new rule's return and the shadow's since the change's close, with
`beat_shadow`. A forward file without `shadow` gives no section, so older files score byte for byte as before.
Overfitting (chunk 18.2, plan 18 A2): with the optional `--trials <file>` (the trial registry, engine/trials.py),
an `overfit` section before `after_tax`: the registry's N, distinct N and effective N (today's forward entries
counted as if added; nothing is written), each rule's annualised Sharpe and Deflated Sharpe at N and at effective
N (engine/overfit.py, the Sharpes of the forward file's rules spreading the bar), and the PBO of picking the best
of them (CSCV). Every change record gets `overfit` too: the new rule's two DSRs and the PBO. Under 20 forward
days every figure is null with a note. Without the flag the scorecard is byte for byte what it was.
No network, no market data, no git. The same inputs give the same bytes.
"""
import argparse
import json
import math
import os
import statistics
import sys
import tempfile
from bisect import bisect_right
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import loop_log, overfit, paper_rules, trials  # noqa: E402
from engine.fetch import includes_dividends  # noqa: E402
from engine.metrics import after_tax_return  # noqa: E402
from engine.tax import load_rate  # noqa: E402

SCHEMA = 3               # 3 since 16.1: `luck.days_needed` and `luck.months_needed` allow for a 9 in 10 chance to
#                          pass (2 since 08.4: `beat_benchmark` true or false also says the benchmark has dividends).
#                          15.4 added the `baselines` section and left it at 3: nothing that was there changed.
#                          12.5 added the `ai_trader` section and left it at 3, for the same reason
#                          14.5 added the `after_tax` section (only with --tax) and left it at 3, for the same reason
UNKNOWN = "unknown"
MIN_DAYS = 20            # about one month of trading days: CHARTER.md stage 3's minimum paper period
TRUSTED_DAYS = 60        # forward days from which a passed luck test is said (16.2): under it the normal
#                          distribution's bar is too low for the sample. The builder's setting (plan/AUDIT.md)
PLACES = 6
TRACKED, NOT_TRACKED = "tracked", "not tracked"
RAN, NO_BARS, NOT_BUILT = "ran", "no bars", "not built"      # a baseline's `status` in the forward file (15.1)
AI_KIND = "ai_trader"    # `kind` of the AI trader's entry of the forward file's `results` (12.3); a rule has no `kind`
AI_LABEL = "AI trader"   # the section's `label` (12.5): the one forward_sim.py gives the entry, tracked or not
AI_ABSENT = "not in the forward file"                        # the section's `note` with no entry and no note to copy
SCORED, NOT_SCORED_YET = "scored", "not scored yet"
TAX_FIELDS = ("realised_pnl", "start_equity", "end_equity")  # read for the `after_tax` section only (14.5)
TAX_BASIS = ("Tax at the rate on net realised gains only: open positions are untaxed and a net realised loss gives "
             "no credit (ADR-0025). Reports only; not tax advice.")
TAX_NO_FIELDS = ("the forward file has no realised_pnl, start_equity and end_equity here: it was written before "
                 "they were added")
TAX_BAD_FIELDS = "realised_pnl, start_equity or end_equity is not a usable number in the forward file"
TAX_ONE_DAY = "under two forward days: a return needs two closes"

# Luck panel (08.5). Formula and sources: docs/specs/loop-log.md, "Luck panel".
ALPHA = 0.05             # the 5% level, before it is divided by the rules tried
POWER = 0.9              # the chance a real lead of the size seen passes the test by `days_needed` (16.1)
MONTH = 21               # trading days in a month, for "months needed"
LEAD_PLACES = 8          # a daily lead is a small number: 0.0001 is one hundredth of a percent
STAT_PLACES = 4
TINY = 1e-12             # a mean or a spread of daily leads at or under this is rounding noise, read as zero
TUNING_END = "2024-12-02"                    # the last day before the sealed holdout (ADR-0019, ADR-0030)
BACKTEST_LABEL = "not evidence: only forward days count"
TOO_EARLY, NO_LEAD = "too early to tell", "no lead"
UNLIKELY, MORE_MONTHS = "luck is an unlikely explanation", "more months needed"


class ScorecardError(ValueError):
    """The forward file is not what scripts/forward_sim.py writes. The message starts with the field."""


def _bad(field, why):
    return ScorecardError(f"{field}: {why}")


def _iso(field, v):
    try:
        if isinstance(v, str) and date.fromisoformat(v).isoformat() == v:
            return v
    except ValueError:
        pass
    raise _bad(field, "must be a date as a string, YYYY-MM-DD")


def _points(field, curve):
    """([date...], [equity...]) from a list of [date, equity] pairs, checked."""
    if not isinstance(curve, list):
        raise _bad(field, "must be a list of [date, equity] pairs")
    ds, eq = [], []
    for p in curve:
        if not isinstance(p, list) or len(p) != 2:
            raise _bad(field, "must be a list of [date, equity] pairs")
        d, e = _iso(field, p[0]), p[1]
        if isinstance(e, bool) or not isinstance(e, (int, float)) or not math.isfinite(e) or e <= 0:
            raise _bad(field, f"equity on {d} must be a number above 0")
        if ds and d <= ds[-1]:                      # ISO dates sort as text
            raise _bad(field, f"dates must go forward, {d} follows {ds[-1]}")
        ds.append(d)
        eq.append(e)
    return ds, eq


def is_ai(r):
    """True for the AI trader's entry of `results` (12.3): `"kind": "ai_trader"`. Every other entry is a rule."""
    return isinstance(r, dict) and r.get("kind") == AI_KIND


def load_forward(f):
    """Check a forward file. Returns (dates, benchmark equities, {rule_key: equities}).

    Every curve must have the benchmark curve's dates, so one pair of days serves all three returns.
    The AI trader's entry (`is_ai`) is checked the same way, except that its `rule` must be null and is
    not handed to `rule_key`; its curve is not in the answer, which holds rules only. At most one.
    """
    if not isinstance(f, dict):
        raise _bad("forward file", "must be a JSON object")
    for k in ("forward_start", "last_date", "days", "benchmark", "results"):
        if k not in f:
            raise _bad(k, "missing")
    _iso("forward_start", f["forward_start"])
    n = f["days"]
    if isinstance(n, bool) or not isinstance(n, int) or n < 0:
        raise _bad("days", "must be an integer, 0 or more")
    if not isinstance(f["benchmark"], str) or not f["benchmark"]:
        raise _bad("benchmark", "must be a symbol")
    if not isinstance(f["results"], list):
        raise _bad("results", "must be a list")
    if n and "benchmark_curve" not in f:
        raise _bad("benchmark_curve", "missing")
    ds, bench = _points("benchmark_curve", f.get("benchmark_curve", []))
    if len(ds) != n:
        raise _bad("days", f"is {n}, but benchmark_curve has {len(ds)} days")
    last = ds[-1] if ds else None
    if f["last_date"] != last:
        raise _bad("last_date", f"is {f['last_date']!r}, but benchmark_curve ends on {last!r}")
    curves, where, ai_at = {}, {}, None
    for i, r in enumerate(f["results"]):
        name = f"results[{i}]"
        if not isinstance(r, dict):
            raise _bad(name, "must be an object")
        for k in ("rule", "curve"):
            if k not in r:
                raise _bad(f"{name}.{k}", "missing")
        if is_ai(r):
            if r["rule"] is not None:
                raise _bad(f"{name}.rule", "must be null for the AI trader's entry")
            if ai_at is not None:
                raise _bad(name, f"a second AI trader entry; results[{ai_at}] is the first")
            ai_at = i
            rd, _ = _points(f"{name}.curve", r["curve"])
            if rd != ds:
                raise _bad(f"{name}.curve", f"its dates are not the benchmark curve's ({len(rd)} days against "
                                            f"{len(ds)}{'' if len(rd) != len(ds) else ', different days'})")
            continue
        try:
            key = loop_log.rule_key(r["rule"])
        except loop_log.LoopLogError as e:
            raise _bad(f"{name}.rule", str(e).split(": ", 1)[-1]) from None
        rd, eq = _points(f"{name}.curve", r["curve"])
        if rd != ds:
            raise _bad(f"{name}.curve", f"its dates are not the benchmark curve's ({len(rd)} days against {len(ds)}"
                                        f"{'' if len(rd) != len(ds) else ', different days'})")
        if key in curves and curves[key] != eq:
            raise _bad(f"{name}.curve", f"differs from results[{where[key]}].curve, the same rule ({key})")
        curves.setdefault(key, eq)
        where.setdefault(key, i)
    return ds, bench, curves


def _one_series(field, s, symbol):
    """A checked copy of one price-series object: symbol, feed, adjustment, dividends, in that order."""
    if not isinstance(s, dict):
        raise _bad(field, "must be an object with symbol, feed, adjustment and dividends")
    for k in ("symbol", "feed", "adjustment", "dividends"):
        if k not in s:
            raise _bad(field, f"{k} is missing")
    if s["symbol"] != symbol:
        raise _bad(field, f"is for {s['symbol']!r}, not {symbol!r}")
    for k in ("feed", "adjustment"):
        if not isinstance(s[k], str) or not s[k]:
            raise _bad(field, f"{k} must be a word")
    if s["dividends"] is not includes_dividends(s["adjustment"]):
        raise _bad(field, f"dividends is {s['dividends']!r}, but adjustment {s['adjustment']!r} means "
                          f"{includes_dividends(s['adjustment'])!r} (true, false, or null for unknown)")
    out = {k: s[k] for k in ("symbol", "feed", "adjustment", "dividends")}
    if "asset_class" in s:          # 20.7: a crypto pair's entry says so; no other value is known
        if s["asset_class"] != "crypto":
            raise _bad(field, f"asset_class must be 'crypto' when it is there, not {s['asset_class']!r}")
        if not paper_rules.is_crypto(symbol):
            raise _bad(field, f"asset_class 'crypto' is for a pair such as BTC/USD, not {symbol!r}")
        out["asset_class"] = "crypto"
    return out


def benchmark_series(f):
    """The benchmark's price series from a forward file, checked. Call after `load_forward`.

    A file without `benchmark_series` and `series` (written before chunk 08.4) reads as unknown.
    Raises ScorecardError when a symbol in `series` was fetched with another adjustment than the
    benchmark's: its rules' returns and the benchmark's would not be the same kind of number.
    """
    bench = f["benchmark"]
    if "benchmark_series" not in f:
        if "series" in f:
            raise _bad("benchmark_series", "missing, but series is there")
        return {"symbol": bench, "feed": UNKNOWN, "adjustment": UNKNOWN, "dividends": None}
    bs = _one_series("benchmark_series", f["benchmark_series"], bench)
    if "series" not in f:
        return bs
    series = f["series"]
    if not isinstance(series, dict):
        raise _bad("series", "must be an object, one price series per symbol")
    if bench not in series:
        raise _bad("series", f"has no entry for the benchmark, {bench}")
    if _one_series("series", series[bench], bench) != bs:
        raise _bad("series", f"its entry for {bench} is not benchmark_series")
    for r in f["results"]:
        if is_ai(r):                                 # its symbols are not in the entry; forward_sim.py lists them
            continue
        if r["rule"]["symbol"] not in series:
            raise _bad("series", f"has no entry for {r['rule']['symbol']}, a rule's symbol")
    for sym in sorted(series):
        s = _one_series(f"series.{sym}", series[sym], sym)
        if s.get("asset_class") != "crypto" and s["adjustment"] != bs["adjustment"]:   # no adjustment applies to crypto
            raise _bad(f"series.{sym}", f"adjustment is {s['adjustment']!r} but the benchmark's ({bench}) is "
                                        f"{bs['adjustment']!r}: fetch every symbol with the same adjustment")
    return bs


def cash_basis(f):
    """Where the forward file's idle cash sits (plan/23, chunk 23.3, A5): the file's `cash_basis` ("bil" when idle
    cash is held in BIL), or "none" when the key is absent (idle cash at zero, a file from before the switch or a
    run that fell back). Anything but a non-empty string is bad input. Call after `load_forward`."""
    if "cash_basis" not in f:
        return "none"
    v = f["cash_basis"]
    if not isinstance(v, str) or not v or v == "none":
        raise _bad("cash_basis", "must be a fund's symbol in lower case (\"bil\"), or absent for basis none")
    return v


def benchmark_note(bs):
    """One plain sentence on the benchmark's price series."""
    how = f"({bs['feed']}, adjustment {bs['adjustment']})"
    if bs["dividends"] is True:
        return f"{bs['symbol']} with dividends reinvested {how}"
    if bs["dividends"] is False:
        return f"{bs['symbol']} without dividends {how}: this understates the benchmark, so no beat is claimed"
    return f"{bs['symbol']}, price series unknown: no beat is claimed"


def base_index(ds, day):
    """The base point of a decision dated `day`: the index of the last curve day on or before it, -1 when the
    curve starts after it. The scorecard's own rule, and the weekly readback's (31.7)."""
    return bisect_right(ds, day) - 1


def _ret(eq, i):
    return round(eq[-1] / eq[i] - 1, PLACES)


COSTS_ASSUMED_NOTE = ("Every entry marked costs_assumed is a crypto entry whose spread and slippage are guesses "
                      "(config/costs.yaml): it is not cited as evidence until the costs are measured.")


def _assumed(rule):
    """`{"costs_assumed": True}` for a crypto pair's entry (20.9), else nothing: an equity entry keeps its keys."""
    return {"costs_assumed": True} if isinstance(rule, dict) and paper_rules.is_crypto(rule.get("symbol")) else {}


def _rule(rule, curves, i):
    eq = curves.get(loop_log.rule_key(rule))
    return {"rule": rule, "label": paper_rules.label(rule), "status": NOT_TRACKED if eq is None else TRACKED,
            "return": None if eq is None or i is None else _ret(eq, i), **_assumed(rule)}


HELPED_NOTE = ("helped is return only: it leaves out the cost and the tax of the switch itself, which neither "
               "curve carries.")


def _beat(a, b):
    return None if a is None or b is None else a > b


def critical_value(rules_tried):
    """The value the test statistic must pass: the standard normal quantile at 1 - ALPHA / (2 * rules tried).

    Two-sided 5% test, with the level divided by the number of rules tried (Bonferroni). 1.96 for one
    rule; it rises with the count. From Python's statistics.NormalDist, never a typed-in constant.
    """
    return statistics.NormalDist().inv_cdf(1 - ALPHA / (2 * max(1, rules_tried)))


def power_value():
    """The allowance for an unlucky run: the standard normal quantile at POWER, `z_{1-beta}` with beta 1 - POWER.

    1.282 for 0.9. From Python's statistics.NormalDist, never a typed-in constant.
    """
    return statistics.NormalDist().inv_cdf(POWER)


def days_to_pass(z, sd, mean):
    """The sample size `N = z ** 2 * (sd / mean) ** 2`, rounded up: NIST/SEMATECH e-Handbook 7.2.2.2.

    `z` is the handbook's `z_{1-alpha/2} + z_{1-beta}`: `critical_value(m) + power_value()` for a POWER
    chance to pass, `critical_value(m)` alone for the floor (`z_{1-beta}` is 0 at an even chance).
    `sd` is its sigma and `mean` its delta, the shift to detect; `mean` must be above 0.
    """
    return math.ceil((z * sd / mean) ** 2)


def _marked(forward):
    """{rule_key: rule} of every result marked `current` in the forward file: one entry when all is well."""
    seen = {}
    for r in forward["results"]:
        if r.get("current") is True and not is_ai(r):      # the AI trader is never the rule in use (12.3)
            seen.setdefault(loop_log.rule_key(r["rule"]), r["rule"])
    return seen


def _current(forward):
    """(rule, why not): the one rule marked `current` in the forward file, or None and a plain sentence."""
    seen = _marked(forward)
    if len(seen) == 1:
        return next(iter(seen.values())), None
    if not seen:
        return None, "No rule is marked as the one in use in the forward file, so there is no luck panel today."
    return None, (f"{len(seen)} rules are marked as the one in use in the forward file, so there is no luck panel "
                  f"today.")


def rule_in_use(decisions, forward):
    """(rule, note, why not): the rule the luck panel is about (16.3).

    The forward file's `current` mark, unless the last decision line is dated on or after the forward
    file's last day and its `rule_after` is another rule (by `rule_key`): then that rule, with one
    sentence saying so in `note`. A forward file newer than the last line already read the rules the
    loop left, so its mark stands. With no single marked rule there is nothing to compare with, and
    the panel does not guess: None, None and `_current`'s sentence.
    """
    rule, why = _current(forward)
    if rule is None or not decisions or forward["last_date"] is None:
        return rule, None, why
    last = decisions[-1]
    key = loop_log.rule_key(last["rule_after"])
    if last["date"] < forward["last_date"] or key == loop_log.rule_key(rule):      # ISO dates sort as text
        return rule, None, None
    new, marked = paper_rules.label(last["rule_after"]), paper_rules.label(rule)
    note = (f"The decision record's last line ({last['date']}) has {new} as the rule in use, not {marked} as the "
            f"forward file marks, and this panel is about {new}.")
    for d in reversed(decisions):                    # the line that brought this rule in, kept lines passed over
        if loop_log.rule_key(d["rule_after"]) != key:
            break
        if d["action"] == "changed":
            note = (f"The rule changed on {d['date']} from {paper_rules.label(d['rule_before'])} to {new}, and "
                    f"this panel is about the new rule.")
            break
    return dict(last["rule_after"]), note, None


def backtest_figure(backtest, rule):
    """(return per year, window, note) of `rule` in a backtest file; the first two are None with a note why.

    `backtest` is a scripts/run_grid.py output, loaded, or None. Read: `results[].combo` and
    `results[].metrics.cagr`, `.start`, `.end`. A row counts when its combo is the rule and nothing
    else: `cost_multiplier` absent or 1, no other dial, and the same `rule_key`. Raises ScorecardError
    when the file is not that shape. A window ending after TUNING_END is never shown.
    """
    if backtest is None:
        return None, None, "no backtest file was given"
    if not isinstance(backtest, dict):
        raise _bad("backtest file", "must be a JSON object, as scripts/run_grid.py writes it")
    rows = backtest.get("results")
    if not isinstance(rows, list):
        raise _bad("backtest results", "must be a list, as scripts/run_grid.py writes it")
    key, found = (None if rule is None else loop_log.rule_key(rule)), []
    for i, r in enumerate(rows):
        name = f"backtest results[{i}]"
        if not isinstance(r, dict):
            raise _bad(name, "must be an object")
        for k in ("combo", "metrics"):
            if not isinstance(r.get(k), dict):
                raise _bad(f"{name}.{k}", "must be an object")
        combo = {k: v for k, v in r["combo"].items() if k != "cost_multiplier"}
        if r["combo"].get("cost_multiplier", 1) != 1:
            continue                                 # a costs-doubled run is not the rule as the loop trades it
        try:
            if loop_log.rule_key(combo) != key:
                continue
        except loop_log.LoopLogError:
            continue                                 # another dial (out, a limit) or a symbol no paper rule can hold
        m = r["metrics"]
        g = m.get("cagr")
        if isinstance(g, bool) or not isinstance(g, (int, float)) or not math.isfinite(g):
            raise _bad(f"{name}.metrics.cagr", "must be a number")
        for k in ("start", "end"):
            _iso(f"{name}.metrics.{k}", m.get(k))
        found.append((round(g, PLACES), m["start"], m["end"]))
    if rule is None:
        return None, None, "no rule in use to look up"
    found = sorted(set(found))
    if not found:
        return None, None, "the backtest file has no result for this rule"
    if len(found) > 1:
        return None, None, f"the backtest file has {len(found)} different results for this rule"
    g, start, end = found[0]
    if end > TUNING_END:
        return None, None, (f"the backtest's window ends {end}, after {TUNING_END}: it reaches the sealed holdout "
                            f"or the forward days, so it is not shown")
    return g, f"{start} to {end}", None


def _months(n):
    return f"{n:,} more month{'' if n == 1 else 's'}" + (f" (about {round(n / 12):,} years)" if n >= 24 else "")


def luck(decisions, forward, ds, bench, curves, bs, backtest=None):
    """The luck panel for the rule in use. Spec: docs/specs/loop-log.md, "Luck panel".

    `ds`, `bench`, `curves` are `load_forward`'s; `bs` is `benchmark_series`'s. Every key is always
    there; what cannot be said is null and the sentence says why.
    """
    n = forward["days"]
    tried = decisions[-1]["attempt_count"] if decisions else None
    rule, note, why = rule_in_use(decisions, forward)
    g, window, bnote = backtest_figure(backtest, rule)
    out = {"rule": rule, "label": None if rule is None else paper_rules.label(rule), "rule_note": note,
           "forward_days": n, "rules_tried": tried,
           "rules_tried_note": None if decisions else "no decision lines yet, so the count of rules tried is not known",
           "forward_return": None, "forward_return_per_year": None,
           "backtest_return_per_year": g, "backtest_window": window, "backtest_note": bnote,
           "backtest_label": BACKTEST_LABEL, "gap_per_year": None,
           "lead_days": None, "mean_daily_lead": None, "daily_lead_stdev": None,
           "alpha": ALPHA, "power": POWER, "critical_value": None, "t_statistic": None,
           "verdict": None, "days_needed": None, "months_needed": None,
           "days_needed_floor": None, "months_needed_floor": None, "sentence": why, **_assumed(rule)}
    if rule is None:
        return out
    eq = curves.get(loop_log.rule_key(rule))
    if eq is None:                                   # only a rule from the decision record can lack a curve (16.3)
        out["sentence"] = (f"The forward file has no curve yet for the rule in use, {out['label']}, so there is no "
                           f"forward return and no luck test for it today.")
        return out
    out["forward_return"] = _ret(eq, 0) if len(eq) >= 2 else None       # a return needs two closes (A46)
    span = (date.fromisoformat(ds[-1]) - date.fromisoformat(ds[0])).days if ds else 0
    if n >= MIN_DAYS and span > 0:                   # a few days, annualised, is a wild number: not given
        out["forward_return_per_year"] = round((eq[-1] / eq[0]) ** (365.25 / span) - 1, PLACES)
        if g is not None:
            out["gap_per_year"] = round(g - out["forward_return_per_year"], PLACES)
    sym = forward["benchmark"]
    if bs["dividends"] is not True:
        out["sentence"] = (f"No lead over the benchmark is claimed, so there is no luck test: "
                           f"{benchmark_note(bs)}.")
        return out
    leads = [(eq[i] / eq[i - 1]) - (bench[i] / bench[i - 1]) for i in range(1, len(eq))]
    k = len(leads)
    mean = math.fsum(leads) / k if k else None
    sd = statistics.stdev(leads) if k >= 2 else None
    if sd is not None and sd <= TINY:
        sd = 0.0
    out["lead_days"] = k
    out["mean_daily_lead"] = None if mean is None else round(mean, LEAD_PLACES)
    out["daily_lead_stdev"] = None if sd is None else round(sd, LEAD_PLACES)
    if n < MIN_DAYS:
        out["verdict"] = TOO_EARLY
        out["sentence"] = (f"Too early to tell: {n} forward day{'' if n == 1 else 's'}. "
                           f"Under {MIN_DAYS} days the numbers are mostly noise.")
        return out
    if mean <= TINY:
        out["verdict"] = NO_LEAD
        out["sentence"] = (f"No lead over {sym} in {n} forward days: the rule's average daily return is not above "
                           f"{sym}'s, so no number of months would make it look like more than luck.")
        return out
    if not sd:
        out["sentence"] = (f"The rule led {sym} by the same amount on every one of {n} forward days, so the luck "
                           f"test cannot be run: it needs days that differ.")
        return out
    if tried is None:
        out["sentence"] = (f"The number of rules tried is not known (no decision lines yet), so the luck test is "
                           f"not run on these {n} forward days.")
        return out
    z = critical_value(tried)
    t = mean / (sd / math.sqrt(k))
    out["critical_value"], out["t_statistic"] = round(z, STAT_PLACES), round(t, STAT_PLACES)
    counting = f"counting the {tried:,} rule{'' if tried == 1 else 's'} tried"
    if t > z and n < TRUSTED_DAYS:                   # passed, on too few days for the normal bar: no verdict (16.2)
        left = TRUSTED_DAYS - n
        out["sentence"] = (f"The lead over {sym} passes the rough test after {n} forward days, {counting}, but that "
                           f"is not trusted yet: under {TRUSTED_DAYS} forward days the test's bar is too low for so "
                           f"few days, and {TRUSTED_DAYS} is {left} more day{'' if left == 1 else 's'} away.")
        return out
    if t > z:
        out["verdict"] = UNLIKELY
        out["sentence"] = (f"Luck is an unlikely explanation for this lead over {sym} after {n} forward days, "
                           f"{counting}. The test is rough: it treats every day as independent of the others.")
        return out
    out["verdict"] = MORE_MONTHS
    # Daily leads in all: for a POWER chance that a true lead of this mean and spread passes z, and, as the
    # floor, for the same mean and spread to just reach z (which a true lead of that size does half the time).
    for key, need in (("", days_to_pass(z + power_value(), sd, mean)), ("_floor", days_to_pass(z, sd, mean))):
        need = max(k, need)
        out["days_needed" + key] = need
        out["months_needed" + key] = max(1, math.ceil((need - k) / MONTH))
    out["sentence"] = (f"At this lead it would take about {_months(out['months_needed'])} for a "
                       f"{round(POWER * 10)} in 10 chance that luck is then an unlikely explanation, {counting}.")
    return out


def load_baselines(f, ds):
    """Check a forward file's `baselines` list (15.1). Returns [(id, label, status, reason, equities or None)].

    `ds` is `load_forward`'s dates. A file without the key (every file before 15.1) has no baselines.
    A baseline that ran must have a curve on exactly the benchmark curve's dates, as a result must.
    """
    if "baselines" not in f:
        return []
    if not isinstance(f["baselines"], list):
        raise _bad("baselines", "must be a list")
    out, seen = [], set()
    for i, b in enumerate(f["baselines"]):
        name = f"baselines[{i}]"
        if not isinstance(b, dict):
            raise _bad(name, "must be an object")
        for k in ("id", "label", "status"):
            if k not in b:
                raise _bad(f"{name}.{k}", "missing")
        for k in ("id", "label"):
            if not isinstance(b[k], str) or not b[k]:
                raise _bad(f"{name}.{k}", "must be a word or more")
        if b["id"] in seen:
            raise _bad(f"{name}.id", f"{b['id']!r} is listed twice")
        seen.add(b["id"])
        if b["status"] not in (RAN, NO_BARS, NOT_BUILT):
            raise _bad(f"{name}.status", f"must be {RAN!r}, {NO_BARS!r} or {NOT_BUILT!r}")
        if b["status"] != RAN:
            if not isinstance(b.get("reason"), str) or not b["reason"]:
                raise _bad(f"{name}.reason", f"must say why, for a baseline that reads {b['status']!r}")
            out.append((b["id"], b["label"], b["status"], b["reason"], None))
            continue
        if "curve" not in b:
            raise _bad(f"{name}.curve", "missing")
        rd, eq = _points(f"{name}.curve", b["curve"])
        if rd != ds:
            raise _bad(f"{name}.curve", f"its dates are not the benchmark curve's ({len(rd)} days against {len(ds)}"
                                        f"{'' if len(rd) != len(ds) else ', different days'})")
        out.append((b["id"], b["label"], RAN, None, eq))
    return out


def baselines(decisions, forward, ds, curves):
    """The `baselines` section (15.4): is the rule in use ahead of each baseline over the forward days?

    `ds` and `curves` are `load_forward`'s. The rule in use is the luck panel's (`rule_in_use`). A return is
    the ratio of a curve's last point to its first; the forward file's `total_return` is not read and no
    equity level is compared. `ahead` is null, with `note` saying why, whenever one of the two returns is
    not known; false only when both are known and the rule's is not the greater.
    """
    n = forward["days"]
    rows = load_baselines(forward, ds)
    rule, rule_note, _ = rule_in_use(decisions, forward)
    label = None if rule is None else paper_rules.label(rule)
    eq = None if rule is None else curves.get(loop_log.rule_key(rule))
    unknown = "so it is not known whether the rule in use is ahead of a baseline."
    if rule is None:
        k = len(_marked(forward))
        note = (f"{'No rule is' if not k else f'{k} rules are'} marked as the one in use in the forward file, "
                f"{unknown}")
    elif n < 2:
        note = (f"{n} forward day{'' if n == 1 else 's'}: a return needs two closes, {unknown}")
    elif eq is None:
        note = f"The forward file has no curve yet for the rule in use, {label}, {unknown}"
    else:
        note = None
    mine = None if n < 2 or eq is None else _ret(eq, 0)
    assumed = {x["id"] for x in forward.get("baselines", []) if x.get("costs_assumed") is True}
    entries = []
    for bid, blabel, status, reason, beq in rows:
        theirs = None if n < 2 or beq is None else _ret(beq, 0)
        why = note
        if status != RAN:
            why = (f"This baseline {'has no bars' if status == NO_BARS else 'is not built'} ({reason}), so it is "
                   f"not known whether the rule in use is ahead of it.")
        entries.append({"id": bid, "label": blabel, "status": status, "reason": reason, "return": theirs,
                        "rule_return": mine, "ahead": _beat(mine, theirs),
                        "note": None if mine is not None and theirs is not None else why,
                        **({"costs_assumed": True} if bid in assumed else {})})
    return {"rule": rule, "label": label, "rule_note": rule_note, "forward_days": n, "too_few_days": n < MIN_DAYS,
            "from_date": ds[0] if n >= 2 else None, "to_date": ds[-1] if n >= 2 else None, "note": note,
            "entries": entries}


def _count(v):
    """`v` when it is a whole number, 0 or more; else None (not known, never a zero)."""
    return v if isinstance(v, int) and not isinstance(v, bool) and v >= 0 else None


def ai_trader(forward, bench, bs):
    """The `ai_trader` section (12.5): the AI paper trader beside the rules. Call after `load_forward`.

    `bench` is `load_forward`'s benchmark equities; `bs` is `benchmark_series`'s. The entry is found with
    `is_ai`, and looked for before the note is read: `ai_trader_note` may be set beside an entry (files
    left out). Every key is always there. A return is the ratio of a curve's last point to its first; the
    entry's `total_return` and `benchmark_return` are not read. `ahead` is null unless the benchmark's
    series includes dividends, as `beat_benchmark` is, and no luck test is run.
    """
    said = forward.get("ai_trader_note")
    said = said if isinstance(said, str) and said else None
    entry = next((r for r in forward["results"] if is_ai(r)), None)
    out = {"tracked": entry is not None, "label": AI_LABEL, "days": None, "decisions": None,
           "forward_return": None, "benchmark_return": None, "ahead": None, "fills": None, "refusals": None,
           "note": said or AI_ABSENT}
    if entry is None:
        return out
    n, why = forward["days"], [said] if said else []
    out["days"] = n
    for k in ("decisions", "fills", "refusals"):
        out[k] = _count(entry.get(k))
    if n < 2:
        why.append(f"{n} forward day{'' if n == 1 else 's'}: a return needs two closes")
    else:
        out["forward_return"] = _ret([p[1] for p in entry["curve"]], 0)
        out["benchmark_return"] = _ret(bench, 0)
        if bs["dividends"] is True:
            out["ahead"] = _beat(out["forward_return"], out["benchmark_return"])
    lost = [k for k in ("decisions", "fills", "refusals") if out[k] is None]
    if lost:
        names = lost[0] if len(lost) == 1 else f"{', '.join(lost[:-1])} and {lost[-1]}"
        why.append(f"{names} {'is' if len(lost) == 1 else 'are'} not given as a count in the forward file")
    out["note"] = "; ".join(why) or None
    return out


def _taxed(src, rate, n):
    """(return before tax, return after tax, note) from an object holding TAX_FIELDS; nulls with a note why."""
    if not isinstance(src, dict) or not all(k in src for k in TAX_FIELDS):
        return None, None, TAX_NO_FIELDS
    pnl, start, end = (src[k] for k in TAX_FIELDS)
    for v in (pnl, start, end):
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
            return None, None, TAX_BAD_FIELDS
    if start <= 0 or end < 0:
        return None, None, TAX_BAD_FIELDS
    if n < 2:
        return None, None, TAX_ONE_DAY
    return (round(after_tax_return(start, end, pnl, 0.0), PLACES),
            round(after_tax_return(start, end, pnl, rate), PLACES), None)


def after_tax(forward, tax):
    """The `after_tax` section (14.5). `tax` is `engine.tax.load_rate`'s answer: (rate, None) or (None, reason).

    Call after `load_forward`. Every key is always there. With no rate: the reason, and no figures at all.
    With one: the benchmark's two returns from the forward file's `benchmark_result`, and one entry for each
    rule of `results`, in the file's order (the AI trader's entry is no rule and is left out). The figures
    come from TAX_FIELDS alone; no curve and no `total_return` is read.
    """
    rate, reason = tax
    out = {"rate": rate, "reason": reason, "basis": TAX_BASIS, "benchmark": None, "entries": []}
    if rate is None:
        return out
    n = forward["days"]
    before, after, note = _taxed(forward.get("benchmark_result"), rate, n)
    out["benchmark"] = {"symbol": forward["benchmark"], "return_before_tax": before, "return_after_tax": after,
                        "note": note}
    for r in forward["results"]:
        if is_ai(r):
            continue
        before, after, note = _taxed(r, rate, n)
        out["entries"].append({"rule": r["rule"], "label": paper_rules.label(r["rule"]),
                               "current": r.get("current") is True, "return_before_tax": before,
                               "return_after_tax": after, "note": note, **_assumed(r["rule"])})
    return out


def shadow_section(decisions, forward, ds, curves):
    """The `shadow` section (18.8): the loop against never changing. Only when the forward file has `shadow`.

    The shadow is the rule in force on the loop's day one, carried forward unchanged (scripts/forward_sim.py).
    `forward_return` is its return over the forward days; `rule_in_use_return` the luck panel's rule's; `ahead`
    true when the rule in use's is greater (null when either is not known). Each change gets the new rule's
    return and the shadow's from the close of the change's day, and `beat_shadow`. A return is the ratio of
    two curve points; a curve on other dates than the benchmark's is bad input.
    """
    sh = forward["shadow"]
    if not isinstance(sh, dict):
        raise _bad("shadow", "must be an object")
    eq = None
    if sh.get("status") == RAN:
        sd_, eq = _points("shadow.curve", sh.get("curve"))
        if sd_ != ds:
            raise _bad("shadow.curve", "its dates are not the benchmark curve's")
    n = forward["days"]
    rule, _, _ = rule_in_use(decisions, forward)
    mine = None if rule is None else curves.get(loop_log.rule_key(rule))
    srule = sh.get("rule")
    out = {"rule": srule, "label": sh.get("label"), "since": sh.get("since"), "tracked": eq is not None,
           "forward_return": None if eq is None or n < 2 else _ret(eq, 0),
           "rule_in_use": None if rule is None else paper_rules.label(rule),
           "rule_in_use_return": None if mine is None or n < 2 else _ret(mine, 0), "ahead": None,
           "note": None if eq is not None else f"no shadow curve: {sh.get('reason') or 'not scored'}", "changes": []}
    out["ahead"] = _beat(out["rule_in_use_return"], out["forward_return"])
    for d in decisions:
        if d["action"] != "changed":
            continue
        i = bisect_right(ds, d["date"]) - 1
        if i < 0 or i >= len(ds) - 1 or eq is None:
            out["changes"].append({"date": d["date"], "new_rule_return": None, "shadow_return": None,
                                   "beat_shadow": None})
            continue
        new = curves.get(loop_log.rule_key(d["rule_after"]))
        a, b = (None if new is None else _ret(new, i)), _ret(eq, i)
        out["changes"].append({"date": d["date"], "new_rule_return": a, "shadow_return": b, "beat_shadow": _beat(a, b)})
    return out


def _daily(eq):
    return [eq[i] / eq[i - 1] - 1 for i in range(1, len(eq))]


PBO_ODD_NOTE = ("pbo counts the splits where the best rule lands below the middle of the field out of sample and "
                "pbo_le_median also those where it lands on the middle, which an odd number of rules makes possible, "
                "so the two differ here; neither is in the evidence bar.")


def overfit_section(forward, ds, curves, counted, rule=None):
    """The `overfit` section (18.2): Deflated Sharpe of each rule in the forward file at the registry's N and
    at its effective N, and the PBO of picking the best of them (engine/overfit.py). Information, as the
    rest of the scorecard; the evidence bar in scripts/loop_decision.py is the gate (ADR-0036).

    `counted` is `engine.loop_log.trial_counts`'s answer. The trials whose Sharpes spread the bar are the
    forward file's rules over the same days. Under MIN_DAYS forward days every figure is null, with a note.
    `rule` is the rule in use as `rule_in_use` gives it (the luck panel's, A24); None marks no rule, and
    `score` passes it always.
    """
    n = forward["days"]
    keys = list(curves)
    series = {k: _daily(curves[k]) for k in keys}
    few = n < MIN_DAYS
    note = (f"{n} forward day{'' if n == 1 else 's'}: under {MIN_DAYS} the Deflated Sharpe and the PBO are not "
            f"worked out, they would be noise." if few else None)
    marked = set() if rule is None else {loop_log.rule_key(rule)}
    rules = []
    for r in forward["results"]:
        if is_ai(r):
            continue
        k = loop_log.rule_key(r["rule"])
        if any(x["key"] == k for x in rules):
            continue
        rets = series[k]
        rd = {"key": k, "rule": r["rule"], "label": paper_rules.label(r["rule"]), "current": k in marked,
              "sharpe_ann": None, "dsr_at_n": None, "dsr_at_n_effective": None, **_assumed(r["rule"])}
        if not few and len(rets) >= 2 and statistics.stdev(rets) > 0:
            rd["sharpe_ann"] = round(overfit.sharpe(rets, 252), STAT_PLACES)
            allr = [series[x] for x in keys]
            for f, m in (("dsr_at_n", counted["n"]), ("dsr_at_n_effective", counted["effective"])):
                v = overfit.dsr_of(rets, allr, m)
                rd[f] = None if v is None else round(v, STAT_PLACES)
        rules.append(rd)
    p = None if few else overfit.pbo_of([series[k] for k in keys])
    pbo = None if p is None else p["pbo"]
    for rd in rules:
        del rd["key"]
    return {"n": counted["n"], "distinct": counted["distinct"], "effective": counted["effective"],
            "cut": counted["cut"], "forward_days": n, "rules": rules,
            "pbo": None if pbo is None else round(pbo, STAT_PLACES),
            "pbo_le_median": None if pbo is None else round(p["pbo_le_median"], STAT_PLACES),
            "pbo_blocks": None if pbo is None else p["blocks"],
            "pbo_note": (PBO_ODD_NOTE if pbo is not None and p["pbo_le_median"] != pbo else
                         None if pbo is not None else p["note"] if p is not None else
                         note or f"under 2 rules, or too few days for 4 blocks of {overfit.MIN_BLOCK}"),
            "note": note}


def _change_overfit(section, rule):
    k = loop_log.rule_key(rule)
    mine = next((r for r in section["rules"] if loop_log.rule_key(r["rule"]) == k), None)
    return {"dsr_at_n": None if mine is None else mine["dsr_at_n"],
            "dsr_at_n_effective": None if mine is None else mine["dsr_at_n_effective"],
            "n": section["n"], "effective": section["effective"], "pbo": section["pbo"]}


def forward_age(forward, ds, as_of):
    """(stale, note) for a forward file judged on the day `as_of` (A21, D41, P2-E). `stale` is true when `last_date` is
    before the last US session before `as_of`; `note` is one string of plain sentences naming that, any weekday
    session between the first and last curve dates that has no point, and a `forward_start` that is not the first
    curve date; None when there is nothing to say."""
    notes = []
    prior = loop_log.last_session_before(as_of)
    last = forward["last_date"]
    stale = last is None or last < prior
    if stale:
        notes.append(f"forward file is stale: its last date is {last}, before {prior}, the last US session before {as_of}.")
    if ds:
        from engine.data import SessionClock
        have = set(ds)
        gone = [d.isoformat() for d in SessionClock(date.fromisoformat(ds[0]), date.fromisoformat(ds[-1]))
                .sessions(date.fromisoformat(ds[0]), date.fromisoformat(ds[-1])) if d.isoformat() not in have]
        if gone:
            shown = ", ".join(gone[:5]) + (f" and {len(gone) - 5} more" if len(gone) > 5 else "")
            notes.append(f"{len(gone)} session{'' if len(gone) == 1 else 's'} missing from the curve: {shown}.")
        if forward["forward_start"] != ds[0]:
            notes.append(f"forward_start {forward['forward_start']} is not the first curve date, {ds[0]}.")
    return stale, " ".join(notes) or None


def score(decisions, forward, backtest=None, tax=None, counted=None, as_of=None):
    """The scorecard as a dict. `decisions` is `loop_log.read`'s list; `forward` is a forward file, loaded;
    `backtest` is a scripts/run_grid.py output, loaded, or None (the luck panel's backtest figure);
    `tax` is `engine.tax.load_rate`'s answer, or None for no `after_tax` section (no --tax).
    `as_of` is the loop's day (--date): with it the `forward` section also says whether the file is stale and
    names a missing session or a forward_start that is not the first curve date (A21); without it the card
    is byte for byte what it was.

    Raises ScorecardError on a bad forward or backtest file. Does not change its arguments.
    """
    ds, bench, curves = load_forward(forward)
    bs = benchmark_series(forward)
    claim = bs["dividends"] is True                  # a beat is claimed only against a benchmark with dividends
    changes, counts = [], {SCORED: 0, NOT_TRACKED: 0, NOT_SCORED_YET: 0}
    helped = 0
    for d in decisions:
        if d["action"] != "changed":
            continue
        i = base_index(ds, d["date"])               # the last curve day on or before the decision's day
        after = len(ds) - 1 - i if i >= 0 else 0     # forward days after that close
        if not after:
            i = None
        new, old = _rule(d["rule_after"], curves, i), _rule(d["rule_before"], curves, i)
        b = None if i is None else _ret(bench, i)
        status = (NOT_SCORED_YET if i is None else
                  NOT_TRACKED if NOT_TRACKED in (new["status"], old["status"]) else SCORED)
        c = {"date": d["date"], "reason": d["reason"], "status": status,
             "from_date": None if i is None else ds[i], "to_date": None if i is None else ds[-1],
             "days_scored": after, "new_rule": new, "old_rule": old,
             "benchmark": {"symbol": forward["benchmark"], "return": b},
             "helped": _beat(new["return"], old["return"]), "beat_benchmark": _beat(new["return"], b) if claim else None}
        if status == SCORED:                         # only a scored change: the others stay byte for byte (A47)
            c["helped_note"] = HELPED_NOTE
        counts[status] += 1
        helped += c["helped"] is True
        changes.append(c)
    n = forward["days"]
    card = {
        "schema": SCHEMA,
        "forward": {"forward_start": forward["forward_start"], "last_date": forward["last_date"], "days": n,
                    "benchmark": forward["benchmark"], "min_days": MIN_DAYS,
                    "benchmark_series": bs, "benchmark_note": benchmark_note(bs)},
        "totals": {"decisions": len(decisions), "kept": len(decisions) - len(changes),
                   "changes_made": len(changes), "changes_scored": counts[SCORED], "changes_helped": helped,
                   "changes_not_tracked": counts[NOT_TRACKED], "changes_not_scored_yet": counts[NOT_SCORED_YET],
                   "forward_days": n, "too_few_days": n < MIN_DAYS},
        "luck": luck(decisions, forward, ds, bench, curves, bs, backtest),
        "changes": changes,
        "baselines": baselines(decisions, forward, ds, curves),
        "ai_trader": ai_trader(forward, bench, bs),
    }
    if "cash_basis" in forward:                      # 23.3: only a file on the cash basis; absent reads as "none"
        card["forward"]["cash_basis"] = cash_basis(forward)
    if "cash_basis_note" in forward:                 # asked for and fell back (23.2): the reason, word for word
        card["forward"]["cash_basis_note"] = forward["cash_basis_note"]
    if as_of is not None:                            # only with --date (25.12): without it the card is what it was
        card["forward"]["stale"], card["forward"]["note"] = forward_age(forward, ds, as_of)
    if "shadow" in forward:                          # 18.8: a forward file without it gives no section
        card["shadow"] = shadow_section(decisions, forward, ds, curves)
    if counted is not None:                          # only with --trials (18.2): without it the card is what it was
        card["overfit"] = overfit_section(forward, ds, curves, counted, rule_in_use(decisions, forward)[0])
        for c in changes:                            # the new rule's DSR range and the PBO beside every change
            c["overfit"] = _change_overfit(card["overfit"], c["new_rule"]["rule"])
    if tax is not None:                              # only with --tax: without it the scorecard is what it was
        card["after_tax"] = after_tax(forward, tax)
    # Only with a crypto rule in `results`: the btc-trend baseline row is in every forward file and carries
    # its own mark, so counting it here would put the note on every card.
    if any(_assumed(r.get("rule")) for r in forward["results"]):
        card["costs_assumed_note"] = COSTS_ASSUMED_NOTE
    return card


def dumps(card):
    """The file's text: keys in the order `score` builds them, LF line ends, one final newline."""
    return json.dumps(card, indent=1, ensure_ascii=False, allow_nan=False) + "\n"


def write(path, text):
    """Write the whole file or nothing: a temporary file in the same folder, then a rename over `path`."""
    folder = os.path.dirname(os.path.abspath(path))
    os.makedirs(folder, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=folder, prefix=".scorecard-", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(text.encode("utf-8"))
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--decisions", required=True, help="decisions.jsonl; a file that does not exist is no decisions")
    ap.add_argument("--forward", required=True, help="the newest forward JSON from scripts/forward_sim.py")
    ap.add_argument("--out", required=True, help="where to write the scorecard JSON")
    ap.add_argument("--backtest", help="optional: a scripts/run_grid.py output holding the rule in use; its "
                                       "return per year goes in the luck panel, labelled not evidence")
    ap.add_argument("--tax", help="optional: a YAML file holding short_term_tax_rate (see config/tax.example.yaml); "
                                  "adds the after_tax section. No file is read without it")
    ap.add_argument("--trials", help="optional: the trial registry (log/trials.jsonl, plan/18); adds the overfit "
                                     "section (Deflated Sharpe at N and effective N, PBO) and the same beside every "
                                     "change. The registry is read, never written")
    ap.add_argument("--date", help="optional: the loop day, YYYY-MM-DD; adds `forward.stale` and `forward.note` "
                                   "(a forward file older than the last session before the day, a session missing "
                                   "from the curve, a forward_start that is not the first curve date)")
    a = ap.parse_args(argv)
    try:
        try:
            decisions = loop_log.read(a.decisions)
        except (OSError, ValueError) as e:
            raise ValueError(f"decisions file: {e}") from None
        try:
            with open(a.forward, encoding="utf-8") as f:
                forward = json.load(f)
        except (OSError, ValueError) as e:
            raise ValueError(f"forward file: {e}") from None
        backtest = None
        if a.backtest:
            try:
                with open(a.backtest, encoding="utf-8") as f:
                    backtest = json.load(f)
            except (OSError, ValueError) as e:
                raise ValueError(f"backtest file: {e}") from None
        counted = None
        if a.trials:
            try:
                counted = loop_log.trial_counts(a.trials, trials.from_forward(forward))
            except (OSError, ValueError, KeyError, TypeError) as e:
                raise ValueError(f"trials file: {e}") from None
        text = dumps(score(decisions, forward, backtest, load_rate(a.tax) if a.tax is not None else None, counted, a.date))
    except ValueError as e:
        print(f"loop_scorecard: bad input: {e}", file=sys.stderr)
        return 2
    write(a.out, text)
    card = json.loads(text)
    t = card["totals"]
    print(f"loop_scorecard: {t['changes_helped']} of {t['changes_scored']} scored changes helped; "
          f"{t['changes_made']} made, {t['changes_not_tracked']} not tracked, "
          f"{t['changes_not_scored_yet']} not scored yet; {t['forward_days']} forward days"
          f"{' (too few to judge)' if t['too_few_days'] else ''} -> {a.out}")
    print(f"loop_scorecard: benchmark: {card['forward']['benchmark_note']}")
    basis = card["forward"].get("cash_basis", "none")
    note = f"cash basis {basis}" + (" (idle cash at zero)" if basis == "none" else " (idle cash held in the fund)")
    if card["forward"].get("cash_basis_note"):
        note += f" ({card['forward']['cash_basis_note']})"
    print(f"loop_scorecard: {note}; every return below is on it, and a number logged on another basis "
          f"(before the switch date it is none) is not comparable")
    tag = f" [cash basis {basis}]"
    if card["forward"].get("note"):
        print(f"loop_scorecard: forward file: {card['forward']['note']}")
    print(f"loop_scorecard: luck: {card['luck']['sentence']}")
    b = card["baselines"]
    few = f"; {b['forward_days']} forward days: too few to judge" if b["too_few_days"] else ""
    for e in b["entries"]:
        if e["ahead"] is None:
            print(f"loop_scorecard: baseline {e['label']}: not known. {e['note']}")
        else:
            print(f"loop_scorecard: baseline {e['label']}: {b['label']} is {'' if e['ahead'] else 'not '}ahead so far "
                  f"({e['rule_return']:+.2%} against {e['return']:+.2%}){tag}{few}")
    if "shadow" in card:
        s = card["shadow"]
        print(f"loop_scorecard: never-change shadow {s['label']}: "
              + (f"not known ({s['note']})" if s["ahead"] is None else
                 f"{s['rule_in_use']} is {'' if s['ahead'] else 'not '}ahead of it so far "
                 f"({s['rule_in_use_return']:+.2%} against {s['forward_return']:+.2%}){tag}"))
    if "overfit" in card:
        o = card["overfit"]
        cur = next((r for r in o["rules"] if r["current"]), None)
        def f2(v):
            return "not known" if v is None else f"{v:.2f}"
        rng = ("not worked out" if cur is None or cur["dsr_at_n"] is None else
               f"{f2(cur['dsr_at_n'])} at N={o['n']} to {f2(cur['dsr_at_n_effective'])} at N={o['effective']}")
        print(f"loop_scorecard: overfit: {o['n']} trials, {o['distinct']} distinct, {o['effective']} effective; "
              f"rule in use{'' if cur is None else ' (' + cur['label'] + ')'} Deflated Sharpe {rng}; PBO {'not worked out' if o['pbo'] is None else o['pbo']}"
              + ("" if o["pbo"] is None or o["pbo_le_median"] == o["pbo"] else
                 f" ({o['pbo_le_median']} counting a tie at the middle)"))
    if "after_tax" in card:                          # the rate goes to the file, never to the screen
        t = card["after_tax"]
        k = len(t["entries"])
        print("loop_scorecard: after tax: " + (f"no rate ({t['reason']})" if t["rate"] is None else
                                               f"a rate was read; {k} rule{'' if k == 1 else 's'} and the benchmark"))
    return 0


if __name__ == "__main__":
    sys.exit(main())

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
No network, no market data, no git. The same inputs give the same bytes.
"""
import argparse
import json
import math
import os
import sys
import tempfile
from bisect import bisect_right
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import loop_log, paper_rules  # noqa: E402
from engine.fetch import includes_dividends  # noqa: E402

SCHEMA = 2               # 2 since 08.4: `beat_benchmark` true or false now also says the benchmark has dividends
UNKNOWN = "unknown"
MIN_DAYS = 20            # about one month of trading days: CHARTER.md stage 3's minimum paper period
PLACES = 6
TRACKED, NOT_TRACKED = "tracked", "not tracked"
SCORED, NOT_SCORED_YET = "scored", "not scored yet"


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


def load_forward(f):
    """Check a forward file. Returns (dates, benchmark equities, {rule_key: equities}).

    Every curve must have the benchmark curve's dates, so one pair of days serves all three returns.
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
    curves, where = {}, {}
    for i, r in enumerate(f["results"]):
        name = f"results[{i}]"
        if not isinstance(r, dict):
            raise _bad(name, "must be an object")
        for k in ("rule", "curve"):
            if k not in r:
                raise _bad(f"{name}.{k}", "missing")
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
    return {k: s[k] for k in ("symbol", "feed", "adjustment", "dividends")}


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
        if r["rule"]["symbol"] not in series:
            raise _bad("series", f"has no entry for {r['rule']['symbol']}, a rule's symbol")
    for sym in sorted(series):
        s = _one_series(f"series.{sym}", series[sym], sym)
        if s["adjustment"] != bs["adjustment"]:
            raise _bad(f"series.{sym}", f"adjustment is {s['adjustment']!r} but the benchmark's ({bench}) is "
                                        f"{bs['adjustment']!r}: fetch every symbol with the same adjustment")
    return bs


def benchmark_note(bs):
    """One plain sentence on the benchmark's price series."""
    how = f"({bs['feed']}, adjustment {bs['adjustment']})"
    if bs["dividends"] is True:
        return f"{bs['symbol']} with dividends reinvested {how}"
    if bs["dividends"] is False:
        return f"{bs['symbol']} without dividends {how}: this understates the benchmark, so no beat is claimed"
    return f"{bs['symbol']}, price series unknown: no beat is claimed"


def _ret(eq, i):
    return round(eq[-1] / eq[i] - 1, PLACES)


def _rule(rule, curves, i):
    eq = curves.get(loop_log.rule_key(rule))
    return {"rule": rule, "label": paper_rules.label(rule), "status": NOT_TRACKED if eq is None else TRACKED,
            "return": None if eq is None or i is None else _ret(eq, i)}


def _beat(a, b):
    return None if a is None or b is None else a > b


def score(decisions, forward):
    """The scorecard as a dict. `decisions` is `loop_log.read`'s list; `forward` is a forward file, loaded.

    Raises ScorecardError on a bad forward file. Does not change its arguments.
    """
    ds, bench, curves = load_forward(forward)
    bs = benchmark_series(forward)
    claim = bs["dividends"] is True                  # a beat is claimed only against a benchmark with dividends
    changes, counts = [], {SCORED: 0, NOT_TRACKED: 0, NOT_SCORED_YET: 0}
    helped = 0
    for d in decisions:
        if d["action"] != "changed":
            continue
        i = bisect_right(ds, d["date"]) - 1          # the last curve day on or before the decision's day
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
        counts[status] += 1
        helped += c["helped"] is True
        changes.append(c)
    n = forward["days"]
    return {
        "schema": SCHEMA,
        "forward": {"forward_start": forward["forward_start"], "last_date": forward["last_date"], "days": n,
                    "benchmark": forward["benchmark"], "min_days": MIN_DAYS,
                    "benchmark_series": bs, "benchmark_note": benchmark_note(bs)},
        "totals": {"decisions": len(decisions), "kept": len(decisions) - len(changes),
                   "changes_made": len(changes), "changes_scored": counts[SCORED], "changes_helped": helped,
                   "changes_not_tracked": counts[NOT_TRACKED], "changes_not_scored_yet": counts[NOT_SCORED_YET],
                   "forward_days": n, "too_few_days": n < MIN_DAYS},
        "changes": changes,
    }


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
        text = dumps(score(decisions, forward))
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
    return 0


if __name__ == "__main__":
    sys.exit(main())

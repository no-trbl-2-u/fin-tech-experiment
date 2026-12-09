"""The bar watch (plan/26, chunk 26.12, finding TW-1, D90): each day, every forward rule dry-run through the evidence bar.

  python3 scripts/bar_watch.py --forward <tmp>/forward.json --trials <pc>/log/trials.jsonl \
      --log <pc>/log/bar-watch.jsonl --date 2026-12-09 [--decisions <pc>/log/decisions.jsonl] \
      [--results-dir <main>/results]

Takes the newest forward file and the trial registry, runs the bar of `scripts/loop_decision.py` (`evidence`) read-only
for every forward rule as if it were the challenger, and appends one line per rule per day to --log. Reports only:
it changes no rule, no limit and no threshold, and writes nothing but --log (not the registry, not the decisions file).

One line per rule per day: a second run on the same day adds none. A line holds `date`, `rule` (`rule_key`), `limbs`
(each limb's value, the bar's own), `limb4_with` (limb 4 with the rule in the spread of Sharpes, as the bar works it)
and `limb4_without` (the same with the rule left out of it), `first_scored` (the date the registry first has the rule;
a rule not in it is first scored today, as `loop_decision.py` counts it), `sessions_from_first_scored` (its curve's
dates on or after that date), `stale` (the words when the forward file is older than the last session before --date,
else null; every value is then null) and `flags`:
- `limb1_from_before_added`: the curve meets the 60-session limb, and fewer than 60 of its sessions are on or after
  the first scored date.
- `dsr_moves`: limb 4 differs by more than 0.2 between the two spreads.
A flag is not evidence and stops nothing.

Exit 0: written, or already there. Exit 2: bad input or a corrupt --log; a message on stderr; nothing written.
No network, no market data, no git. Spec: docs/specs/loop-log.md, "The bar watch".
"""
import argparse
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import loop_decision as ld  # noqa: E402

from engine import loop_log, overfit, trials  # noqa: E402

DSR_MOVES = 0.2                    # D90: a flag at 0.2 of limb 4 between the two spreads


def flags(limbs, sessions_from, with_, without):
    """The flags of one line. `limbs` holds each limb's value; `sessions_from` the curve's sessions from the first
    scored date (None: not known); `with_` and `without` limb 4 with the rule in the spread and left out."""
    out = []
    n = limbs.get("challenger_sessions")
    if isinstance(n, int) and n >= ld.MIN_CHALLENGER_SESSIONS and sessions_from is not None \
            and sessions_from < ld.MIN_CHALLENGER_SESSIONS:
        out.append("limb1_from_before_added")
    if with_ is not None and without is not None and abs(with_ - without) > DSR_MOVES:
        out.append("dsr_moves")
    return out


def _without(rules, key, ch, n):
    """Limb 4 with the rule `key` left out of the spread (the same working as the bar's, `evidence`)."""
    allr = [ld._rets(ld._curve("curve", r.get("curve") or [])) for r in rules if loop_log.rule_key(r["rule"]) != key]
    v = overfit.dsr_of(ld._rets(ch), [r for r in allr if len(r) == len(ch) - 1], n)
    return None if v is None else round(v, 4)


def watch(day, fdoc, existing, counted, registry, stale=None):
    """The lines of `day`, one per forward rule, not yet written. Pure: reads no file."""
    rules = [r for r in fdoc.get("results") or [] if isinstance(r, dict) and r.get("kind") != "ai_trader"]
    out = []
    for r in rules:
        rule, key = r["rule"], loop_log.rule_key(r["rule"])
        scored = ld.first_scored(registry, rule)
        ev = ld.evidence(existing, rule, rule, fdoc, counted, False, scored, stale)
        limbs = {k: v["value"] for k, v in ev["limbs"].items()}
        curve = r.get("curve") or []
        have = bool(curve) and not stale
        sess = len([p for p in curve if p[0] >= scored]) if have and scored else None
        w_with = limbs["deflated_sharpe"]
        w_without = None
        if have and counted is not None and w_with is not None:
            w_without = _without(rules, key, ld._curve("challenger curve", curve), counted["n"])
        out.append({"date": day, "rule": key, "limbs": limbs, "limb4_with": w_with, "limb4_without": w_without,
                    "first_scored": scored, "sessions_from_first_scored": sess, "stale": stale or None,
                    "flags": flags(limbs, sess, w_with, w_without)})
    return out


def _seen(path):
    """The (date, rule) pairs already in the log; raises ValueError on a corrupt log or one with no final newline."""
    seen = set()
    p = Path(path)
    if not p.exists():
        return seen, True
    raw = p.read_bytes()
    text = raw.decode("utf-8")
    for n, line in enumerate(text.splitlines(), 1):
        try:
            d = json.loads(line)
            seen.add((d["date"], d["rule"]))
        except (ValueError, KeyError, TypeError):
            raise ValueError(f"log: line {n} is not a bar-watch line") from None
    return seen, (not raw or raw.endswith(b"\n"))


def main(argv=None, now=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--forward", required=True, help="the newest forward file")
    ap.add_argument("--trials", required=True, help="the trial registry (read only)")
    ap.add_argument("--log", required=True, help="bar-watch.jsonl; made if it does not exist")
    ap.add_argument("--date", required=True, help="the loop day, YYYY-MM-DD (the ET date)")
    ap.add_argument("--decisions", help="decisions.jsonl (read only): without it limbs 2 and 3 count no change")
    ap.add_argument("--results-dir", help="stored result files, counted into N as loop_decision.py counts them")
    a = ap.parse_args(argv)
    try:
        try:
            ok = date.fromisoformat(a.date).isoformat() == a.date
        except ValueError:
            ok = False
        if not ok:
            raise ValueError(f"date: {a.date!r} is not a date, YYYY-MM-DD")
        if a.date > loop_log.today_ny(now):
            raise ValueError(f"date: {a.date} is after today's New York date; nothing written")
        fdoc = ld.load_forward(a.forward)
        existing = loop_log.read(a.decisions) if a.decisions else []
        pending = ld.registry_lines(fdoc, a.results_dir, a.date)
        stored = trials.read(a.trials)
        registry = stored + trials.new_lines(stored, pending)           # as loop_decision counts it, nothing written
        counted = trials.counts(registry)
        lines = watch(a.date, fdoc, existing, counted, registry, ld._stale(fdoc, a.date))
        seen, complete = _seen(a.log)
        if not complete:
            raise ValueError("log: the last line does not end in a newline; fix the file first")
    except (OSError, ValueError, KeyError, TypeError, ld.DecisionError, loop_log.LoopLogError) as e:
        print(f"bar_watch: bad input: {' '.join(str(e).split())}", file=sys.stderr)
        return 2
    new = [l for l in lines if (l["date"], l["rule"]) not in seen]
    if new:
        with open(a.log, "a", encoding="utf-8", newline="\n") as f:
            f.write("".join(json.dumps(l, sort_keys=False) + "\n" for l in new))
    flagged = [l for l in lines if l["flags"]]
    print(f"bar_watch: {a.date}: {len(new)} lines written, {len(lines) - len(new)} already there -> {a.log}")
    for l in flagged:
        print(f"bar_watch: flag (not evidence): {l['rule']}: {', '.join(l['flags'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

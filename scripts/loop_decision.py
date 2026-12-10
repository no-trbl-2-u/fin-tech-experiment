"""Log the daily loop's decision for one day (plan/08, ADR-0030): one line in decisions.jsonl.

  python3 scripts/loop_decision.py --log log/decisions.jsonl --date 2026-12-07 \
      --before before.yaml --after paper_rules.yaml --reason "one line" \
      --forward results/forward/2026-12-07.json --trials log/trials.jsonl

Exit 0: one line written; one line on stdout says what was logged.
Exit 10: already logged today (the log's last line has this date and --after is that line's rule_after
        by rule_key); nothing written. With a different --after it is exit 2 ("already logged today",
        naming both rules): a second run cannot change the rules file unseen (D38).
Exit 2: bad input, or the log itself is corrupt; a message on stderr naming the flag, the field
        or the log's line number; nothing written. A log whose last line has no newline is exit 2 before the
        registry or the log is touched. Also exit 2 on a change the evidence bar refuses
        (ADR-0036, plan/18 chunk 18.7): the message starts "evidence bar refused" and names each limb
        that failed; nothing is written, neither the line nor the registry.

  python3 scripts/loop_decision.py --check-rules paper_rules.yaml --log log/decisions.jsonl --date 2026-12-07

--check-rules (D39, P1-A, P1-C) writes nothing. Exit 0 only when the rules file's `rule_key` equals the log's
last line's `rule_after` and that line is dated --date. Otherwise exit 2, naming both rules: after a change
the bar refused and a rule not put back, a corrupt or newline-less log, or an empty or missing log ("no logged
day"). The skill runs it just before it commits `paper_rules.yaml`.

--expect, --expect-sessions and --expect-confidence (31.6, A14) go together, all three or none; one or two of
them is exit 2 with nothing written. They store the loop's prediction in the line as `expected` (see
engine.loop_log); it gates nothing.

The evidence bar: a `changed` line is written only when the challenger (--after) has at least 60
forward sessions, the rule in force has been in place at least 20 sessions, there is at most 1 change
in the last 20 sessions (this one included), the challenger's Deflated Sharpe is at least 0.95 at the
registry's N (--trials), it beats the forward file's never-change `shadow` over the same sessions, and
it is not marked fragile at 2x costs. A limb that cannot be judged fails. --owner-override (the
owner's flag; the skill never passes it) logs the change anyway. Every changed line carries
`evidence`: passed, owner_override and each limb's value, bar and note.

The daily-loop skill calls this and never writes a line by hand. The script works out two fields
itself, so the loop cannot get them wrong:
- `action`: `kept` when --before and --after are the same rule by `engine.loop_log.rule_key`
  (a new `reason` or `set_on`, or a default written out, is not a change), else `changed`.
- `attempt_count`: the last line's count plus --new-rules-tried. On the first line it is
  --first-count plus --new-rules-tried, and --first-count is required. On every later line
  --first-count is ignored, and the output says so; the loop may pass it every day.
  With --trials (the trial registry, plan/18 chunk 18.1) the count is the registry's N instead (never
  below the last line's), after the forward file's rules and the stored result files in --results-dir
  are added to the registry; --new-rules-tried and --first-count are then not read. The registry is
  written only when the decision line is.

--before and --after are rules files as `config/paper_rules.yaml` (set_on, set_by and reason are
dropped: a line stores the trading keys only) or one candidate-style mapping.
Forward days come from --forward (the forward file's `days`) or --forward-days, one of the two.
Checking and writing are `engine.loop_log.append`'s. No network, no market data, no git.
Spec: docs/specs/loop-log.md, "Writing a line".
"""
import argparse
import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import yaml  # noqa: E402

from engine import loop_log, overfit, paper_rules, trials  # noqa: E402

ALREADY_LOGGED = 10


class RefusedError(ValueError):
    """A change the evidence bar refuses (ADR-0036)."""


class AlreadyLoggedError(ValueError):
    """A second run on a logged day whose --after is not the logged rule (D38)."""


class DecisionError(ValueError):
    """Bad input. The message starts with the flag at fault."""


def _clock():
    """The clock `--date` is held against: now, in UTC. A test replaces it, or passes `now` to `main`."""
    return datetime.now(timezone.utc)


def _stale(fdoc, day):
    """None when the forward file's `last_date` is on or after the last US session before `day`; else the words
    saying how far behind it is (D41, P1-D). A file with no usable `last_date` is stale: its age is not known."""
    last = fdoc.get("last_date")
    prior = loop_log.last_session_before(day)
    if isinstance(last, str) and last >= prior:
        return None
    return f"last_date {last if isinstance(last, str) else 'not known'} is before {prior}, the last US session before {day}"


def _count(flag, v):
    if isinstance(v, bool) or not isinstance(v, int) or v < 0:
        raise DecisionError(f"{flag}: must be an integer, 0 or more")
    return v


def load_rule(flag, path, refuse_pair=False):
    """The trading keys of the rules file at `path`, checked. `flag` names it in an error. With `refuse_pair` a
    crypto pair is refused (crypto is simulate only): `--after` and `--check-rules` set it, since they name the file
    the paper bot reads; `--before` only reads what was there, so a pair in it does not stop the log being fixed."""
    try:
        r = paper_rules.read(path)
    except (OSError, ValueError, yaml.YAMLError, paper_rules.RulesError) as e:
        raise DecisionError(f"{flag}: cannot read {path} ({e})") from None
    if not isinstance(r, dict):
        raise DecisionError(f"{flag}: {path} must hold one rule, as config/paper_rules.yaml")
    try:
        # a new rules file is checked strictly (A6): a key its strategy does not read is refused. A candidate-style
        # mapping has no set_on or reason; they are not part of the trading rule, so they are filled for the check only.
        paper_rules.check({"set_on": date.min, "reason": "-", **r})
        loop_log.rule_key(r)
        if refuse_pair:
            paper_rules.refuse_crypto(r["symbol"])
    except paper_rules.RulesError as e:
        raise DecisionError(f"{flag}: {path}: {e}") from None
    except loop_log.LoopLogError as e:
        raise DecisionError(f"{flag}: {path}: {str(e).split(': ', 1)[-1]}") from None
    return loop_log.trading_rule(r)


def load_forward(path):
    """The forward file at `path`, loaded."""
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        if not isinstance(d, dict):
            raise ValueError("not a JSON object")
        return d
    except (OSError, ValueError) as e:
        raise DecisionError(f"forward: cannot read {path} ({e})") from None


def forward_days(path):
    """`days` of the forward file at `path`."""
    try:
        return _count("forward: days", load_forward(path)["days"])
    except (KeyError, TypeError) as e:
        raise DecisionError(f"forward: cannot take days from {path} ({e})") from None


def decide(existing, day, before, after, reason, forward_days, new_rules_tried, first_count=None, registry_n=None):
    """The decision line for `day`, not yet written. `existing` is `loop_log.read`'s list.

    `action` and `attempt_count` are worked out here. With `registry_n` (the trial registry's `n`,
    chunk 18.1) the attempt count is that, never below the last line's; `new_rules_tried` and
    `first_count` are then not read. Raises DecisionError on a bad count; every other check is
    `loop_log.append`'s. Does not change its arguments.
    """
    _count("forward-days", forward_days)
    if registry_n is not None:
        count = max(_count("trials", registry_n), existing[-1]["attempt_count"] if existing else 0)
    else:
        if new_rules_tried is None:
            raise DecisionError("new-rules-tried: needed when --trials is not given")
        _count("new-rules-tried", new_rules_tried)
        if existing:
            base = existing[-1]["attempt_count"]
        elif first_count is None:
            raise DecisionError("first-count: needed for the log's first line (the attempt count in "
                                "docs/experiments/README.md)")
        else:
            base = _count("first-count", first_count)
        count = base + new_rules_tried
    same = loop_log.rule_key(before) == loop_log.rule_key(after)
    return {"date": day, "action": "kept" if same else "changed", "rule_before": before, "rule_after": after,
            "reason": reason, "forward_days": forward_days, "attempt_count": count}


# The evidence bar (ADR-0036). Numbers are the ADR's; a chunk changes none.
MIN_CHALLENGER_SESSIONS = 60     # 1. the challenger has at least this many forward sessions
MIN_DWELL = 20                   # 2. the rule in force has been in place at least this many sessions
CHANGE_WINDOW, MAX_CHANGES = 20, 1   # 3. no more than 1 change in any 20 sessions
DSR_BAR = 0.95                   # 4. the challenger's Deflated Sharpe, at the registry's N
LIMBS = ("challenger_sessions", "dwell", "change_budget", "deflated_sharpe", "beats_shadow", "not_fragile")


def _curve(field, pts):
    if not isinstance(pts, list) or any(not isinstance(p, list) or len(p) != 2 for p in pts):
        raise DecisionError(f"forward: {field} must be a list of [date, equity] pairs")
    return [(str(p[0]), float(p[1])) for p in pts]


def _rets(curve):
    return [b / a - 1 for (_, a), (_, b) in zip(curve, curve[1:])]


def first_scored(lines, rule):
    """The date `rule` was first scored: the earliest `recorded` of its forward lines in the registry `lines`,
    or None when it has none. A rule added to the candidates is scored from the file's forward_start, so this
    is later than its curve's first date (P1-B)."""
    key = trials.distinct_key(rule)
    days = [l["recorded"] for l in lines if l["source"] == "forward" and l["key"] == key]
    return min(days) if days else None


def evidence(existing, before, after, fdoc, counted, override=False, first_scored=None, stale=None):
    """The evidence bar for a change from `before` to `after` (ADR-0036): {passed, owner_override, limbs}.

    Each limb is {ok, value, bar, note}. `fdoc` is the forward file read today (None: no forward file);
    `counted` the registry's counts (None: no --trials); `stale` the words from `_stale` when the forward file is older
    than the last session before the day (every limb is then not known and fails, D41); `first_scored` the date the challenger's first forward
    line was recorded (None: not in the registry), shown in limb 1's note. A limb that cannot be judged is not ok: a missing
    curve, shadow, fragile mark or trial count never passes. Pure; reads no file.
    """
    limbs = {k: {"ok": False, "value": None, "bar": None, "note": None} for k in LIMBS}
    limbs["challenger_sessions"]["bar"] = MIN_CHALLENGER_SESSIONS
    limbs["dwell"]["bar"] = MIN_DWELL
    limbs["change_budget"]["bar"] = f"at most {MAX_CHANGES} change in {CHANGE_WINDOW} sessions"
    limbs["deflated_sharpe"]["bar"] = DSR_BAR
    limbs["beats_shadow"]["bar"] = "challenger's return above the never-change shadow's, same sessions"
    limbs["not_fragile"]["bar"] = "fragile is not true at 2x costs"
    if fdoc is None:
        for v in limbs.values():
            v["note"] = "no forward file"
    elif stale:                                      # D41: what cannot be judged fails, as the bar already says
        for v in limbs.values():
            v["note"] = f"forward file is stale: {stale}"
    else:
        key = loop_log.rule_key(after)
        rules = [r for r in fdoc.get("results") or [] if isinstance(r, dict) and r.get("kind") != "ai_trader"]
        mine = next((r for r in rules if loop_log.rule_key(r["rule"]) == key), None)
        days = [d for d, _ in _curve("benchmark_curve", fdoc.get("benchmark_curve") or [])]
        ch = None if mine is None else _curve("challenger curve", mine.get("curve") or [])
        # 1. forward sessions of the challenger
        L = limbs["challenger_sessions"]
        L["value"] = 0 if ch is None else len(ch)
        L["ok"] = L["value"] >= MIN_CHALLENGER_SESSIONS
        if ch is None:
            L["note"] = "the forward file has no curve for the challenger"
        else:                                                    # P1-B: its curve starts at forward_start, not here
            L["note"] = (f"first scored {first_scored}" if first_scored else "first scored: not known (not in the "
                         "registry)") + f"; {max(len(ch) - 1, 0)} forward returns"
        # 2. sessions the rule in force has been in place: forward sessions after the last change's day
        changes = [d["date"] for d in existing if d["action"] == "changed"]
        L = limbs["dwell"]
        L["value"] = len([d for d in days if not changes or d > changes[-1]])
        L["ok"] = L["value"] >= MIN_DWELL
        if not changes:
            L["note"] = "no change logged yet: in place since before the forward start"
        # 3. changes in the last CHANGE_WINDOW sessions, this one included
        L = limbs["change_budget"]
        start = days[-CHANGE_WINDOW] if len(days) >= CHANGE_WINDOW else (days[0] if days else "")
        L["value"] = 1 + len([d for d in changes if d >= start])
        L["ok"] = L["value"] <= MAX_CHANGES
        # 4. Deflated Sharpe at the registry's N, the Sharpes of the forward file's rules spreading the bar
        L = limbs["deflated_sharpe"]
        if counted is None:
            L["note"] = "no trial registry (--trials): N is not known"
        elif ch is None:
            L["note"] = "no challenger curve"
        else:
            allr = [_rets(_curve("curve", r.get("curve") or [])) for r in rules]
            v = overfit.dsr_of(_rets(ch), [r for r in allr if len(r) == len(ch) - 1], counted["n"])
            L["value"] = None if v is None else round(v, 4)
            L["ok"] = v is not None and v >= DSR_BAR
            veff = overfit.dsr_of(_rets(ch), [r for r in allr if len(r) == len(ch) - 1], counted["effective"])
            L["note"] = (f"N={counted['n']}; at effective N={counted['effective']}: "
                         f"{'not known' if veff is None else round(veff, 4)}"
                         + ("" if v is not None else "; too few returns or rules to work it out"))
        # 5. beats the never-change shadow over the same sessions
        L = limbs["beats_shadow"]
        sh = fdoc.get("shadow")
        if not isinstance(sh, dict) or not sh.get("curve"):
            L["note"] = "the forward file has no never-change shadow"
        elif ch is None:
            L["note"] = "no challenger curve"
        else:
            sc = dict(_curve("shadow curve", sh["curve"]))
            both = [(d, e) for d, e in ch if d in sc]
            if len(both) < 2:
                L["note"] = "the challenger and the shadow share under two sessions"
            else:
                mine_r = both[-1][1] / both[0][1] - 1
                theirs = sc[both[-1][0]] / sc[both[0][0]] - 1
                L["value"] = {"challenger": round(mine_r, 6), "shadow": round(theirs, 6), "sessions": len(both)}
                L["ok"] = mine_r > theirs
        # 6. not fragile at 2x costs (the forward file's mark; scale_costs scales crypto too)
        L = limbs["not_fragile"]
        if mine is None or "fragile" not in mine:
            L["note"] = "no fragile mark for the challenger: not known is not 'not fragile'"
        else:
            L["value"] = mine["fragile"]
            L["ok"] = mine["fragile"] is not True
    passed = all(v["ok"] for v in limbs.values())
    return {"passed": passed, "owner_override": bool(override), "limbs": limbs}


def registry_lines(forward_doc, results_dir, recorded=None):
    """The registry lines the loop adds on a logged day (18.1): every rule of the forward file it read and
    every stored result file on main. `engine.trials.append` skips those already counted.
    `recorded` is the loop's date (`--date`), written on every line (25.6, D45); None reads the machine's clock."""
    out = trials.from_forward(forward_doc, recorded=recorded) if forward_doc is not None else []
    return out + (trials.from_results_dir(results_dir, recorded=recorded) if results_dir else [])


def check_rules(rules_path, log, day):
    """`--check-rules`: exit 0 when `rules_path` is the rule the log's last line, dated `day`, ended on; else 2."""
    try:
        try:
            existing, complete = loop_log._load(log)
        except (OSError, ValueError) as e:
            raise ValueError(f"decisions file: {e}") from None
        if not complete:
            raise ValueError("decisions file: the last line does not end in a newline; fix the file first")
        rule = load_rule("check-rules", rules_path, refuse_pair=True)
        if not existing:
            raise ValueError(f"check-rules: no logged day: {log} has no line, so {paper_rules.label(rule)} in "
                             f"{rules_path} has no decision behind it; push no rule change")
        last = existing[-1]
        if last["date"] != day or loop_log.rule_key(rule) != loop_log.rule_key(last["rule_after"]):
            raise ValueError(f"check-rules: {rules_path} is {paper_rules.label(rule)}, but the last line of {log} is "
                             f"dated {last['date']} (want {day}) with rule_after "
                             f"{paper_rules.label(last['rule_after'])}; put the rules file back and push no rule change")
    except (OSError, ValueError) as e:
        print(f"loop_decision: bad input: {' '.join(str(e).split())}", file=sys.stderr)
        return 2
    print(f"loop_decision: rules ok: {rules_path} is {paper_rules.label(rule)}, the rule logged on {day}")
    return 0


def main(argv=None, now=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--log", required=True, help="decisions.jsonl; made if it does not exist")
    ap.add_argument("--date", required=True, help="the loop day, YYYY-MM-DD")
    ap.add_argument("--before", help="rules file in use when the loop started")
    ap.add_argument("--after", help="rules file in use now")
    ap.add_argument("--reason", help="one line")
    ap.add_argument("--check-rules", metavar="RULES",
                    help="write nothing: exit 0 only when RULES is the rule of the log's last line, dated --date; "
                         "else exit 2 naming both rules (run just before committing paper_rules.yaml)")
    fd = ap.add_mutually_exclusive_group()
    fd.add_argument("--forward", help="the forward JSON read today; its `days` is logged")
    fd.add_argument("--forward-days", type=int, help="forward trading days, when there is no forward file")
    ap.add_argument("--new-rules-tried", type=int,
                    help="rules tried today that were never tried before; not read with --trials")
    ap.add_argument("--first-count", type=int, help="attempt count before the log's first line; ignored afterwards")
    ap.add_argument("--trials", help="the trial registry (log/trials.jsonl, plan/18): the attempt count is its N; "
                                     "the forward file's rules and the stored result files are added to it first")
    ap.add_argument("--results-dir", default=str(ROOT / "results"),
                    help="with --trials: stored result files to count (default: results/ of this checkout)")
    ap.add_argument("--scripts-commit", metavar="SHA",
                    help='the commit of origin/main the loop ran its scripts from (26.21, A50), or "checkout" when '
                         'it ran them from the checkout; stored in the line')
    ap.add_argument("--expect", metavar="CLAIM", help="the loop's prediction (31.6, A14): beats_before (a changed line) "
                    "or beats_benchmark; with --expect-sessions and --expect-confidence, all three or none; stored in "
                    "the line as `expected`; it gates nothing")
    ap.add_argument("--expect-sessions", type=int, metavar="N", help="the prediction's horizon: sessions after the "
                    "base point, 1 to 252")
    ap.add_argument("--expect-confidence", type=int, metavar="P", help="the loop's percent chance the claim holds, "
                    "0 to 100")
    ap.add_argument("--owner-override", action="store_true",
                    help="the owner's alone: log a change the evidence bar refuses; the line records it. "
                         "The daily-loop skill never passes it")
    a = ap.parse_args(argv)
    if a.check_rules:
        return check_rules(a.check_rules, a.log, a.date)
    for flag, v in (("--before", a.before), ("--after", a.after), ("--reason", a.reason)):
        if v is None:
            ap.error(f"{flag} is required")
    if a.forward is None and a.forward_days is None:
        ap.error("one of --forward or --forward-days is required")
    counted, stale = None, None
    given = [f for f, v in (("--expect", a.expect), ("--expect-sessions", a.expect_sessions),
                            ("--expect-confidence", a.expect_confidence)) if v is not None]
    if given and len(given) != 3:                                    # 31.6: all three or none, before anything is read
        print(f"loop_decision: bad input: expect: --expect, --expect-sessions and --expect-confidence go "
              f"together, all three or none; got only {' '.join(given)}; nothing written", file=sys.stderr)
        return 2
    try:
        try:                                                         # a date that is not a date is loop_log.check's
            day_ok = date.fromisoformat(a.date).isoformat() == a.date
        except ValueError:
            day_ok = False
        if day_ok:
            today = loop_log.today_ny(now if now is not None else _clock())
            if a.date > today:                                       # D42 (P1-D): one future line wedges every real day
                raise DecisionError(f"date: {a.date} is after today's New York date, {today}; nothing written")
        try:
            existing, complete = loop_log._load(a.log)
        except (OSError, ValueError) as e:
            raise ValueError(f"decisions file: {e}") from None
        if not complete:                                             # before anything is written (P1-I)
            raise ValueError("decisions file: the last line does not end in a newline; fix the file first")
        before, after = load_rule("before", a.before), load_rule("after", a.after, refuse_pair=True)
        if existing and existing[-1]["date"] == a.date:
            last = existing[-1]["rule_after"]
            if loop_log.rule_key(after) != loop_log.rule_key(last):  # D38 (P1-A): not 'nothing to do'
                raise AlreadyLoggedError(f"already logged today: {a.date} has a line in {a.log} whose rule_after is "
                                 f"{paper_rules.label(last)}, but --after is {paper_rules.label(after)}; nothing "
                                 f"written. Put the rules file back to the logged rule")
            print(f"loop_decision: already logged today: {a.date} has a line in {a.log}; nothing written")
            return ALREADY_LOGGED
        fdoc = load_forward(a.forward) if a.forward else None
        if fdoc is not None and day_ok:
            stale = _stale(fdoc, a.date)
        days = forward_days(a.forward) if a.forward else a.forward_days
        pending, scored = [], None
        if a.trials:
            try:
                pending = registry_lines(fdoc, a.results_dir, a.date)
                counted = loop_log.trial_counts(a.trials, pending)
                stored = trials.read(a.trials)
                scored = first_scored(stored + trials.new_lines(stored, pending), after)
            except (OSError, ValueError, KeyError, TypeError) as e:
                raise DecisionError(f"trials: {e}") from None
        d = decide(existing, a.date, before, after, a.reason, days, a.new_rules_tried, a.first_count,
                   None if counted is None else counted["n"])
        if d["action"] == "changed":                                 # the evidence bar (ADR-0036, 18.7)
            d["evidence"] = evidence(existing, before, after, fdoc, counted, a.owner_override, scored, stale)
            if not d["evidence"]["passed"] and not a.owner_override:
                raise RefusedError("; ".join(
                    f"{k}: {v['value']!r} against {v['bar']!r}" + (f" ({v['note']})" if v["note"] else "")
                    for k, v in d["evidence"]["limbs"].items() if not v["ok"]))
        if a.scripts_commit is not None:
            d["scripts_commit"] = a.scripts_commit
        if given:                                                    # 31.6: written after the other fields, never edited
            d["expected"] = {"claim": a.expect, "horizon_sessions": a.expect_sessions,
                             "confidence": a.expect_confidence}
        loop_log.check(d, existing[-1] if existing else None)       # nothing is written before the line passes
        if a.trials:
            trials.append(a.trials, pending)
        rec = loop_log.append(a.log, d)
    except AlreadyLoggedError as e:
        print(f"loop_decision: {' '.join(str(e).split())}", file=sys.stderr)
        return 2
    except RefusedError as e:
        print(f"loop_decision: evidence bar refused the change (ADR-0036); nothing written. Keep the rule in "
              f"force and log a kept line. Failing: {' '.join(str(e).split())}", file=sys.stderr)
        return 2
    except (OSError, ValueError) as e:
        print(f"loop_decision: bad input: {' '.join(str(e).split())}", file=sys.stderr)
        return 2
    b, n = paper_rules.label(rec["rule_before"]), paper_rules.label(rec["rule_after"])
    what = f"changed: {b} -> {n}" if rec["action"] == "changed" else f"kept: {n}"
    if counted is not None:
        how = (f"from the trial registry: {counted['n']} evaluations, {counted['distinct']} distinct rules, "
               f"{counted['effective']} effective")
        ignored = [f for f, v in (("--new-rules-tried", a.new_rules_tried), ("--first-count", a.first_count))
                   if v is not None]
        note = f" ({' and '.join(ignored)} not read: the registry counts)" if ignored else ""
    else:
        how = f"{rec['attempt_count'] - a.new_rules_tried} + {a.new_rules_tried}"
        note = " (--first-count ignored: the log already has lines)" if existing and a.first_count is not None else ""
    print(f"loop_decision: logged {rec['date']} {what}; attempt count {rec['attempt_count']} "
          f"({how}){note}; {rec['forward_days']} forward days -> {a.log}")
    if stale:
        print(f"loop_decision: forward file is stale: {stale}")
    if "evidence" in rec:
        ev = rec["evidence"]
        print("loop_decision: evidence bar " + ("met" if ev["passed"] else
                                                "NOT met; logged on the owner's override, recorded in the line"))
    return 0


if __name__ == "__main__":
    sys.exit(main())

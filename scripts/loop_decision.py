"""Log the daily loop's decision for one day (plan/08, ADR-0030): one line in decisions.jsonl.

  python3 scripts/loop_decision.py --log log/decisions.jsonl --date 2026-12-07 \
      --before before.yaml --after paper_rules.yaml --reason "one line" \
      --forward results/forward/2026-12-07.json --new-rules-tried 2 --first-count 154

Exit 0: one line written; one line on stdout says what was logged.
Exit 10: already logged today (the log's last line has this date); nothing written.
Exit 2: bad input, or the log itself is corrupt; a message on stderr naming the flag, the field
        or the log's line number; nothing written.

The daily-loop skill calls this and never writes a line by hand. The script works out two fields
itself, so the loop cannot get them wrong:
- `action`: `kept` when --before and --after are the same rule by `engine.loop_log.rule_key`
  (a new `reason` or `set_on`, or a default written out, is not a change), else `changed`.
- `attempt_count`: the last line's count plus --new-rules-tried. On the first line it is
  --first-count plus --new-rules-tried, and --first-count is required. On every later line
  --first-count is ignored, and the output says so; the loop may pass it every day.

--before and --after are rules files as `config/paper_rules.yaml` (set_on, set_by and reason are
dropped: a line stores the trading keys only) or one candidate-style mapping.
Forward days come from --forward (the forward file's `days`) or --forward-days, one of the two.
Checking and writing are `engine.loop_log.append`'s. No network, no market data, no git.
Spec: docs/specs/loop-log.md, "Writing a line".
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import yaml  # noqa: E402

from engine import loop_log, paper_rules  # noqa: E402

ALREADY_LOGGED = 10


class DecisionError(ValueError):
    """Bad input. The message starts with the flag at fault."""


def _count(flag, v):
    if isinstance(v, bool) or not isinstance(v, int) or v < 0:
        raise DecisionError(f"{flag}: must be an integer, 0 or more")
    return v


def load_rule(flag, path):
    """The trading keys of the rules file at `path`, checked. `flag` names it in an error."""
    try:
        with open(path, encoding="utf-8") as f:
            r = yaml.safe_load(f)
    except (OSError, ValueError, yaml.YAMLError) as e:
        raise DecisionError(f"{flag}: cannot read {path} ({e})") from None
    if not isinstance(r, dict):
        raise DecisionError(f"{flag}: {path} must hold one rule, as config/paper_rules.yaml")
    try:
        loop_log.rule_key(r)
    except loop_log.LoopLogError as e:
        raise DecisionError(f"{flag}: {path}: {str(e).split(': ', 1)[-1]}") from None
    return loop_log.trading_rule(r)


def forward_days(path):
    """`days` of the forward file at `path`."""
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        return _count("forward: days", d["days"])
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise DecisionError(f"forward: cannot take days from {path} ({e})") from None


def decide(existing, day, before, after, reason, forward_days, new_rules_tried, first_count=None):
    """The decision line for `day`, not yet written. `existing` is `loop_log.read`'s list.

    `action` and `attempt_count` are worked out here. Raises DecisionError on a bad count; every
    other check is `loop_log.append`'s. Does not change its arguments.
    """
    _count("forward-days", forward_days)
    _count("new-rules-tried", new_rules_tried)
    if existing:
        base = existing[-1]["attempt_count"]
    elif first_count is None:
        raise DecisionError("first-count: needed for the log's first line (the attempt count in "
                            "docs/experiments/README.md)")
    else:
        base = _count("first-count", first_count)
    same = loop_log.rule_key(before) == loop_log.rule_key(after)
    return {"date": day, "action": "kept" if same else "changed", "rule_before": before, "rule_after": after,
            "reason": reason, "forward_days": forward_days, "attempt_count": base + new_rules_tried}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--log", required=True, help="decisions.jsonl; made if it does not exist")
    ap.add_argument("--date", required=True, help="the loop day, YYYY-MM-DD")
    ap.add_argument("--before", required=True, help="rules file in use when the loop started")
    ap.add_argument("--after", required=True, help="rules file in use now")
    ap.add_argument("--reason", required=True, help="one line")
    fd = ap.add_mutually_exclusive_group(required=True)
    fd.add_argument("--forward", help="the forward JSON read today; its `days` is logged")
    fd.add_argument("--forward-days", type=int, help="forward trading days, when there is no forward file")
    ap.add_argument("--new-rules-tried", type=int, required=True, help="rules tried today that were never tried before")
    ap.add_argument("--first-count", type=int, help="attempt count before the log's first line; ignored afterwards")
    a = ap.parse_args(argv)
    try:
        try:
            existing = loop_log.read(a.log)
        except (OSError, ValueError) as e:
            raise ValueError(f"decisions file: {e}") from None
        if existing and existing[-1]["date"] == a.date:
            print(f"loop_decision: already logged today: {a.date} has a line in {a.log}; nothing written")
            return ALREADY_LOGGED
        before, after = load_rule("before", a.before), load_rule("after", a.after)
        days = forward_days(a.forward) if a.forward else a.forward_days
        d = decide(existing, a.date, before, after, a.reason, days, a.new_rules_tried, a.first_count)
        rec = loop_log.append(a.log, d)
    except (OSError, ValueError) as e:
        print(f"loop_decision: bad input: {' '.join(str(e).split())}", file=sys.stderr)
        return 2
    b, n = paper_rules.label(rec["rule_before"]), paper_rules.label(rec["rule_after"])
    what = f"changed: {b} -> {n}" if rec["action"] == "changed" else f"kept: {n}"
    base = rec["attempt_count"] - a.new_rules_tried
    note = " (--first-count ignored: the log already has lines)" if existing and a.first_count is not None else ""
    print(f"loop_decision: logged {rec['date']} {what}; attempt count {rec['attempt_count']} "
          f"({base} + {a.new_rules_tried}){note}; {rec['forward_days']} forward days -> {a.log}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

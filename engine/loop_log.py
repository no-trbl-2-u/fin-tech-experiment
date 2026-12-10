"""Decision record of the daily loop (plan/08, ADR-0030): one JSON line per loop day.

The loop keeps or changes the paper rules each day and appends one line to `log/decisions.jsonl`
on the `paper-config` branch. This module is given a file path; it never touches git.
Spec: docs/specs/loop-log.md.

    {"date": "2026-12-07", "action": "changed",
     "rule_before": {"strategy": "buyhold", "symbol": "QQQ", "vol_target": 0.15},
     "rule_after": {"strategy": "trend_weekly", "symbol": "QQQ", "weeks": 26},
     "reason": "one line", "forward_days": 3, "attempt_count": 32}

Contract:
- `check(line, prev=None)` refuses a bad line with a LoopLogError whose message starts with the
  field's name (`e.field`). All seven fields are required; the one optional field is `evidence`
  (18.7, a changed line's evidence bar, ADR-0036) and `scripts_commit` (26.21, A50: the commit the loop's scripts ran
  from, 7 to 40 lowercase hex characters, or the word "checkout" when the fetch of `origin/main` failed) and
  `expected` (31.6, A14: the loop's prediction, written before the result exists: an object with exactly `claim`
  `beats_before` (a changed line only) or `beats_benchmark`, `horizon_sessions` 1 to 252 and `confidence` 0 to 100,
  integers). It gates nothing (ADR-0036). No other field is allowed.
- A rule holds the trading keys only (symbol, strategy, months, weeks, vol_target), the shape of
  `results[].rule` in a forward file. `rule_key(rule)` is the one way to compare two rules.
- `read(path)` returns every line, checked, oldest first. A missing file is an empty list. A bad
  line raises with its line number (`e.line`); no line is ever skipped.
- `append(path, decision)` checks the whole file and the new line before it writes anything, then
  writes exactly one UTF-8 line ending in a newline.
- `trial_counts(trials_path)` is where the attempt count comes from once the trial registry
  (engine/trials.py, plan/18) is given: its `n`, every evaluation ever recorded.
"""
import json
import os
import re
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from engine import paper_rules

FIELDS = ("date", "action", "rule_before", "rule_after", "reason", "forward_days", "attempt_count")
OPTIONAL = ("evidence", "scripts_commit", "expected")     # 18.7: the evidence bar's numbers on a `changed` line (ADR-0036); older lines lack it
ACTIONS = ("kept", "changed")
CLAIMS = ("beats_before", "beats_benchmark")
EXPECTED_KEYS = ("claim", "horizon_sessions", "confidence")
MAX_HORIZON = 252
RULE_META = ("set_on", "set_by", "reason")           # who, when, why: the decision line carries these itself
RULE_KEYS = tuple(sorted(paper_rules.KEYS - set(RULE_META)))


class LoopLogError(ValueError):
    def __init__(self, message, field=None, line=None):
        super().__init__(message)
        self.field = field
        self.line = line


def _bad(field, why):
    return LoopLogError(f"{field}: {why}", field=field)


def trading_rule(rule):
    """A rules object without set_on, set_by and reason: what a decision line stores."""
    return {k: v for k, v in rule.items() if k not in RULE_META}


def _key(rule):
    name = paper_rules.label({k: v for k, v in rule.items() if k != "vol_target"})
    return name + (f" + vol target {round(float(rule['vol_target']), 6):g}" if "vol_target" in rule else "")


def _check_rule(field, rule):
    if not isinstance(rule, dict):
        raise _bad(field, "must be a rule object")
    meta = sorted(set(rule) & set(RULE_META))
    if meta:
        raise _bad(field, f"holds trading keys only, not {meta}")
    try:
        paper_rules.check({**rule, "set_on": date.min, "reason": "-"}, strict=False)    # stored history reads (A7)
    except paper_rules.RulesError as e:
        raise _bad(field, str(e)) from None
    return _key(rule)


def rule_key(rule):
    """A string that is equal for two rules exactly when they trade the same way.

    Takes a decision's rule, a forward file's `results[].rule` or a full paper rules object.
    Key order, set_on/set_by/reason, a default written out (trend 10 months, momentum 12 months,
    weekly 40 weeks), a key the strategy does not read and the spelling of a number (0.15, 0.150,
    1, 1.0) make no difference. The names and defaults are `paper_rules.label`'s.
    """
    return _check_rule("rule", trading_rule(rule) if isinstance(rule, dict) else rule)


def _check_count(d, field):
    v = d[field]
    if isinstance(v, bool) or not isinstance(v, int) or v < 0:
        raise _bad(field, "must be an integer, 0 or more")


def _check_expected(d):
    """31.6 (A14): the prediction's shape. Gates nothing; the weekly readback checks it (31.7)."""
    ex = d["expected"]
    if not isinstance(ex, dict):
        raise _bad("expected", "must be an object with claim, horizon_sessions and confidence")
    extra = sorted(set(ex) - set(EXPECTED_KEYS), key=str)
    if extra:
        raise _bad("expected", f"unknown keys {extra}")
    for k in EXPECTED_KEYS:
        if k not in ex:
            raise _bad("expected", f"{k} is missing")
    if not isinstance(ex["claim"], str) or ex["claim"] not in CLAIMS:
        raise _bad("expected", f"claim must be one of {list(CLAIMS)}")
    if ex["claim"] == "beats_before" and d["action"] != "changed":
        raise _bad("expected", "claim beats_before needs a changed line: a kept line has no old rule to beat")
    for k, lo, hi in (("horizon_sessions", 1, MAX_HORIZON), ("confidence", 0, 100)):
        v = ex[k]
        if isinstance(v, bool) or not isinstance(v, int) or not lo <= v <= hi:
            raise _bad("expected", f"{k} must be an integer, {lo} to {hi}")


def check(d, prev=None):
    """Return `d` if it is a valid decision line, and a valid next line after `prev` when given."""
    if not isinstance(d, dict):
        raise LoopLogError("a decision line must be a JSON object")
    extra = sorted(set(d) - set(FIELDS) - set(OPTIONAL), key=str)
    if extra:
        raise LoopLogError(f"unknown fields: {extra}", field=str(extra[0]))
    for f in FIELDS:
        if f not in d:
            raise _bad(f, "missing")
    day = d["date"]
    try:
        ok = isinstance(day, str) and date.fromisoformat(day).isoformat() == day
    except ValueError:
        ok = False
    if not ok:
        raise _bad("date", "must be a date as a string, YYYY-MM-DD")
    if not isinstance(d["action"], str) or d["action"] not in ACTIONS:
        raise _bad("action", f"must be one of {list(ACTIONS)}")
    before, after = _check_rule("rule_before", d["rule_before"]), _check_rule("rule_after", d["rule_after"])
    if d["action"] == "kept" and before != after:
        raise _bad("action", f"kept, but the rule went from {before!r} to {after!r}")
    if d["action"] == "changed" and before == after:
        raise _bad("action", f"changed, but rule_before and rule_after are the same rule, {before!r}")
    r = d["reason"]
    if not isinstance(r, str) or not r.strip() or "\n" in r or "\r" in r:
        raise _bad("reason", "must be one line of text, not empty")
    try:
        r.encode("utf-8")
    except UnicodeEncodeError:
        raise _bad("reason", "must be text that UTF-8 can hold") from None
    _check_count(d, "forward_days")
    _check_count(d, "attempt_count")
    if "scripts_commit" in d:
        sc = d["scripts_commit"]
        if not isinstance(sc, str) or not (sc == "checkout" or re.fullmatch(r"[0-9a-f]{7,40}", sc)):
            raise _bad("scripts_commit", 'must be a commit id (7 to 40 lowercase hex characters) or "checkout"')
    if "expected" in d:
        _check_expected(d)
    if "evidence" in d:
        ev = d["evidence"]
        if not isinstance(ev, dict) or not isinstance(ev.get("passed"), bool)                 or not isinstance(ev.get("owner_override"), bool) or not isinstance(ev.get("limbs"), dict):
            raise _bad("evidence", "must be an object with passed, owner_override and limbs")
        if d["action"] != "changed":
            raise _bad("evidence", "only a changed line carries the evidence bar")
        if not ev["passed"] and not ev["owner_override"]:
            raise _bad("evidence", "a change the bar refused is logged only with the owner's override")
    if prev is not None:
        if day == prev["date"]:
            raise _bad("date", f"{day} already has a line; one line per loop day")
        if day < prev["date"]:                      # ISO dates sort as text
            raise _bad("date", f"{day} is before the last line's date, {prev['date']}")
        if d["attempt_count"] < prev["attempt_count"]:
            raise _bad("attempt_count", f"{d['attempt_count']} is less than the last line's {prev['attempt_count']}")
    return d


NY = ZoneInfo("America/New_York")


def today_ny(now=None):
    """Today's calendar date in New York, YYYY-MM-DD, from `now` (an aware datetime; the clock when None). The
    loop's day is this date (docs/specs/loop-log.md, D42): a `--date` after it is a day that has not come."""
    now = datetime.now(timezone.utc) if now is None else now
    return now.astimezone(NY).date().isoformat()


def last_session_before(day):
    """The last US equity session strictly before `day` (YYYY-MM-DD), as a date string: weekends and market
    holidays are skipped (engine.data.SessionClock's XNYS calendar, plain weekdays without it)."""
    from engine import data                        # data loads pandas lazily; this module stays light
    try:
        d = date.fromisoformat(day)
    except (TypeError, ValueError):
        raise _bad("date", "must be a date, YYYY-MM-DD") from None
    clock = data.SessionClock(d - timedelta(days=21), d)
    got = clock.sessions(d - timedelta(days=14), d - timedelta(days=1))
    if not got:
        raise _bad("date", f"no US session in the 14 days before {day}")
    return got[-1].isoformat()


def trial_counts(trials_path, pending=()):
    """The trial registry's counts (engine/trials.py, plan/18 chunk 18.1): {"n", "distinct", "effective",
    "cut"}, with the lines of `pending` that are not yet in the file counted as if written. `n` is the
    attempt count a decision line carries when the registry is given; nothing here writes."""
    from engine import trials                      # trials imports this module
    existing = trials.read(trials_path)
    return trials.counts(existing + trials.new_lines(existing, list(pending)))


def _load(path):
    """(checked lines, True unless the file's last line has no newline)."""
    if not os.path.exists(path):
        return [], True
    with open(path, "rb") as f:
        raw = f.read()
    parts = raw.split(b"\n")
    complete = parts[-1] == b""
    if complete:
        parts.pop()
    out = []
    for n, part in enumerate(parts, 1):
        try:
            try:
                d = json.loads(part.decode("utf-8"))
            except ValueError as e:                  # bad JSON, a blank line, or not UTF-8
                raise LoopLogError(f"not a JSON line ({e})") from None
            out.append(check(d, out[-1] if out else None))
        except LoopLogError as e:
            raise LoopLogError(f"line {n}: {e}", field=e.field, line=n) from None
    return out, complete


def read(path):
    """Every decision in the file, oldest first. No file: an empty list. A bad line: LoopLogError."""
    return _load(path)[0]


def append(path, decision):
    """Check `decision` against the file, then add it as one line. Returns the line as stored.

    For the caller's ease, `date` may be a `datetime.date` and a rule may be a full paper rules
    object: they are stored as an ISO string and as the trading keys. Nothing else is altered.
    """
    d = decision
    if isinstance(d, dict):
        d = dict(d)
        if isinstance(d.get("date"), date) and not isinstance(d["date"], datetime):
            d["date"] = d["date"].isoformat()
        for f in ("rule_before", "rule_after"):
            if isinstance(d.get(f), dict):
                d[f] = dict(sorted(trading_rule(d[f]).items()))
    existing, complete = _load(path)
    check(d, existing[-1] if existing else None)
    if not complete:
        raise LoopLogError("the file's last line does not end in a newline; fix the file first")
    rec = {f: d[f] for f in FIELDS + OPTIONAL if f in d}
    text = json.dumps(rec, ensure_ascii=False, allow_nan=False) + "\n"
    folder = os.path.dirname(os.path.abspath(path))
    os.makedirs(folder, exist_ok=True)
    with open(path, "ab") as f:
        f.write(text.encode("utf-8"))
        f.flush()
        os.fsync(f.fileno())
    return rec

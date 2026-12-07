"""The archive of generated rules (plan/19, chunk 19.4, acceptance A5): which generated rule leaves, and the floor.

Pure: no file, no git, no network. `scripts/loop_archive.py` reads and writes the files; `scripts/loop_generate.py`
reads the archive through `rule_of` so a rule that was archived is never proposed again.
Spec: docs/specs/loop-log.md, "Archived generated rules".

- An archive entry (`generated-archive.yaml`, a YAML list) is one mapping: the rule's trading keys (`symbol`,
  `strategy`, `months`, `weeks`, `regimes`, `vol_target`) and then FIELDS: `archived_on`, `reason`, `sessions`,
  `return`, `rule_in_force_return`. `rule_of(entry)` gives the rule; any other key is an ArchiveError.
- `judge(result, in_force, min_sessions)`: whether a generated rule's forward result trails the rule in force's
  over the same sessions, for at least `min_sessions` of them. Unknown is never underperforming: a missing result,
  a curve on other dates than the rule in force's, or a return that is null or not a number keeps the rule.
  Level or ahead keeps it too; only strictly behind archives it.
- `floor(entries)`: the archive's best `return`, with its rule and label; None when the archive has none.

MIN_SESSIONS = 40 is a builder default (19.4), not the owner's number: logged `[needs-user-call]` in
plan/AUDIT.md for the owner to confirm or change. 40 forward sessions is about two months of trading days.
"""
import math

from engine import loop_log, paper_rules

# Builder default, owner's to change: a generated rule is judged only after this many forward sessions
# (logged [needs-user-call], plan/19 A5: "long enough" is a builder default).
MIN_SESSIONS = 40
RULE_KEYS = ("symbol", "strategy", "months", "weeks", "regimes", "vol_target")
FIELDS = ("archived_on", "reason", "sessions", "return", "rule_in_force_return")


class ArchiveError(ValueError):
    pass


def rule_of(entry):
    """The trading keys of one archive entry. Keys other than RULE_KEYS and FIELDS: ArchiveError."""
    if not isinstance(entry, dict):
        raise ArchiveError("an archive entry must be a mapping")
    extra = sorted(set(entry) - set(RULE_KEYS) - set(FIELDS), key=str)
    if extra:
        raise ArchiveError(f"unknown keys {extra}; an entry is the rule's keys and {', '.join(FIELDS)}")
    return {k: entry[k] for k in RULE_KEYS if k in entry}


def key(rule):
    return loop_log.rule_key(rule)


def label(rule):
    return paper_rules.label(rule)


def _number(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) else None


def _dates(result):
    curve = result.get("curve") if isinstance(result, dict) else None
    if not isinstance(curve, list) or not all(isinstance(p, list) and p for p in curve):
        return None
    return [p[0] for p in curve]


def judge(result, in_force, min_sessions=MIN_SESSIONS):
    """{"archive": bool, "sessions", "return", "rule_in_force_return", "why"} for one generated rule.

    `result` and `in_force` are entries of a forward file's `results` (either may be None)."""
    out = {"archive": False, "sessions": None, "return": None, "rule_in_force_return": None}
    if result is None:
        return {**out, "why": "no result in the forward file yet"}
    if in_force is None:
        return {**out, "why": "the rule in force has no result in the forward file"}
    mine, theirs = _dates(result), _dates(in_force)
    if mine is None or theirs is None:
        return {**out, "why": "no curve to count its sessions"}
    out["sessions"] = len(mine)
    if mine != theirs:
        return {**out, "why": "its sessions are not the rule in force's sessions; not judged"}
    ret, rif = _number(result.get("total_return")), _number(in_force.get("total_return"))
    out["return"], out["rule_in_force_return"] = ret, rif
    if len(mine) < min_sessions:
        return {**out, "why": f"{len(mine)} forward sessions, under {min_sessions}"}
    if ret is None or rif is None:
        return {**out, "why": "a return is not known; not known is not underperforming"}
    if ret >= rif:
        return {**out, "why": f"{ret:+.2%} is {'level with' if ret == rif else 'ahead of'} the rule in force's "
                              f"{rif:+.2%} over {len(mine)} sessions"}
    return {**out, "archive": True,
            "why": f"trailed the rule in force over {len(mine)} forward sessions: {ret:+.2%} against {rif:+.2%} "
                   f"(at least {min_sessions} sessions, the builder default)"}


def protected(rule_in_force, decisions):
    """The keys never archived: the rule in force, and the old and new rule of every `changed` decision line."""
    keys = {key(rule_in_force)}
    for d in decisions:
        if d.get("action") == "changed":
            keys.add(key(d["rule_before"]))
            keys.add(key(d["rule_after"]))
    return keys


def entry(rule, day, verdict):
    """One archive entry: the rule's keys, then FIELDS."""
    rule = rule_of(rule)
    return {**{k: rule[k] for k in RULE_KEYS if k in rule}, "archived_on": day, "reason": verdict["why"],
            "sessions": verdict["sessions"], "return": verdict["return"],
            "rule_in_force_return": verdict["rule_in_force_return"]}


def floor(entries):
    """{"rule", "label", "return", "archived_on"} of the archive's best `return`; None with no entry that has one.
    Ties go to the earlier entry."""
    best = None
    for e in entries:
        r = _number(e.get("return")) if isinstance(e, dict) else None
        if r is not None and (best is None or r > best["return"]):
            rule = rule_of(e)
            best = {"rule": rule, "label": label(rule), "return": r, "archived_on": e.get("archived_on")}
    return best


def floor_line(entries):
    """The floor as one line for the page and the dashboard; never a zero when there is none."""
    f = floor(entries)
    return "no archived rules yet" if f is None else f"floor: best archived rule {f['label']} {f['return']:+.2%}"

"""The day's candidates file for the options pot: one line for each underlying the session looked at
(plan spec 40, chunk 40.?osp-candidates).

The pot's own copy of the module the other tracks have; it shares only engine.analytics_shapes with them. A pure local
file append: this module builds no broker, reads no key, reads and writes no ledger, no pot, no latch and no limit, and
uses no network. It writes to results/spreadtrade/candidates/<NY DATE>.jsonl, the pot's own results folder (git-ignored;
the session lands its day's file by name with `git add -f`).

A line is {"kind": "candidate", "record": {...}}, the record being exactly the engine.analytics_shapes shape of that
kind (a field outside the shape, a missing field, a reason code outside the closed list: all refused). The pot allows
only the subset of the closed list that fits a spread session (ALLOWED_SKIP_REASONS); the shared list is not changed.
The options session uses no helpers, so there is no helper line.

Reason codes for a skipped underlying (D?osp-skip-codes):
  no_setup          nothing worth a spread; also thin open interest or a stock under the price floor, seen before sending
                    (the session's note says which)
  spread            a leg too wide, crossed or stale
  cap               the pot's caps leave no room
  time              outside the window, or too late to open
  earnings_to_come  earnings before the expiry
  halt              a halt
"""
import json
from pathlib import Path

from engine import analytics_shapes

ROOT = Path(__file__).resolve().parent.parent.parent
CANDIDATES_DIR = ROOT / "results" / "spreadtrade" / "candidates"
ALLOWED_SKIP_REASONS = ("no_setup", "spread", "cap", "time", "earnings_to_come", "halt")


def build(candidate):
    """The validated line for one call. Raises analytics_shapes.ShapeError on a bad record."""
    rec = analytics_shapes.validate("candidate", candidate)
    if rec["outcome"] == "skipped" and rec["reason"] not in ALLOWED_SKIP_REASONS:
        raise analytics_shapes.ShapeError(
            f"candidate.reason: {rec['reason']!r} is not a reason for an options session; "
            f"allowed: {list(ALLOWED_SKIP_REASONS)}")
    return [{"kind": "candidate", "record": rec}]


def append(lines, candidates_dir, date):
    """Append the lines to <candidates_dir>/<date>.jsonl in one write. Returns the path."""
    text = "".join(json.dumps(x, sort_keys=True, allow_nan=False) + "\n" for x in lines)
    d = Path(candidates_dir)
    d.mkdir(parents=True, exist_ok=True)
    path = d / f"{date}.jsonl"
    with open(path, "a", encoding="utf-8") as f:
        f.write(text)
    return path

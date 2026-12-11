"""The day's candidates file: one line for each symbol the session looked at, and one for each helper answer
(plan spec 40, chunk 40.7, A11).

A pure local file append. This module builds no broker, reads no key, reads and writes no ledger, no pot, no latch and
no limit, and uses no network. It writes to results/cryptotrade/candidates/<DATE>.jsonl, the crypto track's own
results folder (the track's records are carried by the session's pull request, spec 40 open question 2).

A line is {"kind": "candidate" | "helper", "record": {...}}, the record being exactly the engine.analytics_shapes
shape of that kind (a field outside the shape, a missing field, a reason code outside the closed list: all refused).
All the records of one call are checked before the first byte is written, so a bad record writes nothing.
"""
import json
from pathlib import Path

from engine import analytics_shapes

ROOT = Path(__file__).resolve().parent.parent.parent
CANDIDATES_DIR = ROOT / "results" / "cryptotrade" / "candidates"


def build(candidate, helper=None):
    """The validated lines for one call. Raises analytics_shapes.ShapeError on the first bad record."""
    lines = [{"kind": "candidate", "record": analytics_shapes.validate("candidate", candidate)}]
    if helper is not None:
        lines.append({"kind": "helper", "record": analytics_shapes.validate("helper", helper)})
    return lines


def append(lines, candidates_dir, date):
    """Append the lines to <candidates_dir>/<date>.jsonl in one write. Returns the path."""
    text = "".join(json.dumps(x, sort_keys=True, allow_nan=False) + "\n" for x in lines)
    d = Path(candidates_dir)
    d.mkdir(parents=True, exist_ok=True)
    path = d / f"{date}.jsonl"
    with open(path, "a", encoding="utf-8") as f:
        f.write(text)
    return path

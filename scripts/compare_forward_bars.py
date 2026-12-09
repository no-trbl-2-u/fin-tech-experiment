"""Compare the benchmark's last bars in two forward files (plan/20, chunk 20.1, acceptance A1).

  python3 scripts/compare_forward_bars.py <older-forward.json> <newer-forward.json>

Each forward file (scripts/forward_sim.py) keeps `last_bars`: the benchmark's last two completed bars as
{date, close, volume}. A bar that was early on one day (not final yet) and settled on the next shows up
as the same date with a different close or volume.

Exit 0: every date the two files share has the same close and volume. Exit 1: some shared date differs;
each is printed. Exit 2: not checkable (a file missing, not JSON, with no `last_bars` key as before 20.1,
or the two share no date); the reason on stderr. Never a pass for a pair it could not check.
Information only: no network, no market data, no git.
"""
import json
import sys
from pathlib import Path

FIELDS = ("close", "volume")


def _bars(path):
    try:
        f = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise ValueError(f"{path}: cannot read ({type(e).__name__})")
    rows = f.get("last_bars") if isinstance(f, dict) else None
    if not isinstance(rows, list) or not rows:
        raise ValueError(f"{path}: no last_bars key (a file from before 20.1)")
    try:
        return {r["date"]: {k: r[k] for k in FIELDS} for r in rows}
    except (KeyError, TypeError):
        raise ValueError(f"{path}: last_bars is malformed")


def compare(a, b):
    """(shared dates, [(date, field, a value, b value), ...]) for two {date: {close, volume}} maps."""
    shared = sorted(set(a) & set(b))
    diffs = [(d, k, a[d][k], b[d][k]) for d in shared for k in FIELDS if a[d][k] != b[d][k]]
    return shared, diffs


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 2:
        print("usage: compare_forward_bars.py <older-forward.json> <newer-forward.json>", file=sys.stderr)
        return 2
    try:
        a, b = _bars(argv[0]), _bars(argv[1])
    except ValueError as e:
        print(str(e), file=sys.stderr)
        return 2
    shared, diffs = compare(a, b)
    if not shared:
        print("the two files share no bar date: nothing to compare", file=sys.stderr)
        return 2
    for d, k, x, y in diffs:
        print(f"DISAGREE {d} {k}: {x} in {argv[0]}, {y} in {argv[1]}")
    if diffs:
        return 1
    print(f"agree on {len(shared)} shared date{'' if len(shared) == 1 else 's'}: {', '.join(shared)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

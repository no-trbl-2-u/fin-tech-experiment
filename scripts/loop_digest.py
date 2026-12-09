"""Keep one digest line of the day's scorecard (plan/31, chunk 31.5, D148; spec: docs/specs/loop-log.md, "The kept digest").

  python3 scripts/loop_digest.py --scorecard <tmp>/scorecard.json --out log/scorecard.jsonl --date 2026-12-09

Appends one line to --out with numbers the scorecard already computed: copied, never recomputed. A section or
key the scorecard lacks reads null. Writes nothing but that line; makes the folder if it is missing.

Exit 0: one line written; one line on stdout.
Exit 10: --out already has a line for --date; nothing written, the line is never replaced.
Exit 2: bad input, one line on stderr starting "loop_digest: bad input:"; nothing written. A scorecard that
        is not a JSON object or has no `schema`, a --date that is not YYYY-MM-DD, or a digest file whose last
        line is corrupt or has no final newline.
No network, no market data, no git.
"""
import argparse
import json
import os
import sys
from datetime import date as _date

SCHEMA = 1
TOTALS = ("decisions", "kept", "changes_made", "changes_scored", "changes_helped")
LUCK = ("rules_tried", "forward_return", "forward_return_per_year", "backtest_return_per_year", "gap_per_year",
        "verdict", "t_statistic", "critical_value", "months_needed", "months_needed_floor")
BASELINE = ("id", "return", "rule_return", "ahead")
AI = ("tracked", "ahead")


def _get(d, key):
    return d.get(key) if isinstance(d, dict) else None


def _pick(section, keys):
    return {k: _get(section, k) for k in keys}


def digest(card, day):
    """The kept line for `card` (a loaded scorecard) on `day` (YYYY-MM-DD), keys in the spec's order."""
    totals, luck = _get(card, "totals"), _get(card, "luck")
    entries = _get(_get(card, "baselines"), "entries")
    return {
        "date": day,
        "schema": SCHEMA,
        "forward_days": _get(totals, "forward_days"),
        "too_few_days": _get(totals, "too_few_days"),
        "rule": _get(luck, "label"),
        "totals": _pick(totals, TOTALS),
        "luck": _pick(luck, LUCK),
        "baselines": [_pick(e, BASELINE) for e in entries] if isinstance(entries, list) else None,
        "ai_trader": _pick(_get(card, "ai_trader"), AI),
    }


def _check_out(path, day):
    """Read the digest file: return True when it already has `day`. Raise ValueError when it is corrupt."""
    if not os.path.exists(path):
        return False
    with open(path, "rb") as f:
        raw = f.read()
    if not raw:
        return False
    if not raw.endswith(b"\n"):
        raise ValueError("digest file: the last line has no final newline")
    lines = raw.split(b"\n")[:-1]
    seen = False
    for n, b in enumerate(lines, 1):
        try:
            rec = json.loads(b.decode("utf-8"))
            ok = isinstance(rec, dict) and isinstance(rec.get("date"), str)
        except ValueError:
            ok, rec = False, None
        if not ok:
            if n == len(lines):
                raise ValueError(f"digest file: line {n} is corrupt")
            continue
        seen = seen or rec["date"] == day
    return seen


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--scorecard", required=True, help="the day's scorecard JSON")
    ap.add_argument("--out", required=True, help="the kept digest, one JSON line a day")
    ap.add_argument("--date", required=True, help="the loop day, YYYY-MM-DD")
    a = ap.parse_args(argv)
    try:
        try:
            if _date.fromisoformat(a.date).isoformat() != a.date:
                raise ValueError
        except ValueError:
            raise ValueError(f"date: {a.date!r} is not YYYY-MM-DD") from None
        try:
            with open(a.scorecard, encoding="utf-8") as f:
                card = json.load(f)
        except (OSError, ValueError) as e:
            raise ValueError(f"scorecard: {e}") from None
        if not isinstance(card, dict):
            raise ValueError("scorecard: not a JSON object")
        if "schema" not in card:
            raise ValueError("scorecard: no `schema`")
        if _check_out(a.out, a.date):
            print(f"loop_digest: {a.date} is already in {a.out}; nothing written")
            return 10
        text = json.dumps(digest(card, a.date), separators=(",", ":"), ensure_ascii=False, allow_nan=False) + "\n"
    except (ValueError, OSError) as e:
        print(f"loop_digest: bad input: {e}", file=sys.stderr)
        return 2
    folder = os.path.dirname(os.path.abspath(a.out))
    os.makedirs(folder, exist_ok=True)
    with open(a.out, "ab") as f:
        f.write(text.encode("utf-8"))
    print(f"loop_digest: kept {a.date} -> {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

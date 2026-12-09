"""The daily loop's loss post-mortem and regime tags (plan/18, chunk 18.12, acceptance A12).

  python3 scripts/loop_postmortem.py --forward <tmp>/forward.json --out <pc>/log/postmortem.json

Reads the forward file (scripts/forward_sim.py) and, when --out already exists, the last post-mortem: the
next run reads what the last one wrote. It compares with the last one only when that is for the same rule
and not newer; a same-day rerun keeps the earlier `since_last`; a forward file older than the stored
post-mortem is exit 2 (chunk 25.13). Writes one JSON file: a price-only regime tag for every forward day
(from the benchmark's curve), the worst days and each drawdown episode of the rule in use (the forward
file's `current` rule), and `since_last`: the worst days and episodes that are new since the last file.

Exit 0: written; one line on stdout. Exit 2: bad input (a forward file it cannot read, no single rule in
use, a last post-mortem that is not JSON); a message on stderr and nothing written.
Information only: it changes no rule and no cost. No network, no market data, no git.
Spec: docs/specs/loop-log.md, "Regime tags and the loss post-mortem".
"""
import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import loop_log, paper_rules, regime  # noqa: E402

SCHEMA = 1


def build(forward, previous=None):
    """The post-mortem as a dict. Raises ValueError on a forward file it cannot use."""
    if not isinstance(forward, dict) or "results" not in forward:
        raise ValueError("forward: not a forward file")
    bench = forward.get("benchmark_curve") or []
    cur = [r for r in forward["results"] if isinstance(r, dict) and r.get("current") is True
           and r.get("kind") != "ai_trader"]
    keys = {loop_log.rule_key(r["rule"]) for r in cur}
    if len(keys) != 1:
        raise ValueError(f"forward: {len(keys)} rules are marked as the one in use; need exactly one")
    r = cur[0]
    curve = r.get("curve") or []
    if [d for d, _ in curve] != [d for d, _ in bench]:
        raise ValueError("forward: the rule in use's curve is not on the benchmark curve's dates")
    last_date = forward.get("last_date")
    same_day = None
    if isinstance(previous, dict) and previous.get("date") and last_date:
        if str(previous["date"]) > str(last_date):
            raise ValueError(f"forward: its last_date {last_date} is older than the stored post-mortem's "
                             f"{previous['date']}; the stored file is kept")
        try:
            same_rule = loop_log.rule_key(previous["rule"]) == loop_log.rule_key(r["rule"])
        except (KeyError, TypeError, ValueError):
            same_rule = False
        if not same_rule:
            previous = None
        elif str(previous["date"]) == str(last_date) and isinstance(previous.get("since_last"), dict):
            same_day = previous["since_last"]
    elif isinstance(previous, dict) and previous.get("date"):
        raise ValueError(f"forward: it has no last_date but the stored post-mortem is dated "
                         f"{previous['date']}; the stored file is kept")
    elif isinstance(previous, dict):
        previous = None                    # no date to compare: not a post-mortem this run can read
    pm = regime.postmortem(curve, bench, previous)
    if same_day is not None:
        pm["since_last"] = same_day        # a same-day rerun keeps what the first run of the day said
    return {"schema": SCHEMA, "date": forward.get("last_date"), "forward_days": forward.get("days"),
            "rule": r["rule"], "label": paper_rules.label(r["rule"]), "benchmark": forward.get("benchmark"),
            "regime_rule": (f"trend: close against the mean of the last {regime.TREND_DAYS} closes; volatility: "
                            f"annualised spread of the last {regime.VOL_DAYS} daily returns, volatile from "
                            f"{regime.VOLATILE:.0%}; from the benchmark's prices only"),
            **pm,
            "note": ("Information only: it changes no rule and no cost. Under 20 forward days the tags read "
                     "unknown and a few days of losses are mostly noise.")}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--forward", required=True, help="the forward JSON read today")
    ap.add_argument("--out", required=True, help="the post-mortem file; the last one there is read first")
    a = ap.parse_args(argv)
    try:
        try:
            with open(a.forward, encoding="utf-8") as f:
                forward = json.load(f)
        except (OSError, ValueError) as e:
            raise ValueError(f"forward: {e}") from None
        previous = None
        if os.path.exists(a.out):
            try:
                with open(a.out, encoding="utf-8") as f:
                    previous = json.load(f)
            except (OSError, ValueError) as e:
                raise ValueError(f"last post-mortem: {e}") from None
            if not isinstance(previous, dict):
                raise ValueError("last post-mortem: not a JSON object")
        pm = build(forward, previous)
    except (ValueError, KeyError, TypeError) as e:
        print(f"loop_postmortem: bad input: {e}", file=sys.stderr)
        return 2
    text = json.dumps(pm, indent=1, ensure_ascii=False, allow_nan=False) + "\n"
    folder = os.path.dirname(os.path.abspath(a.out))
    os.makedirs(folder, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=folder, prefix=".postmortem-", suffix=".tmp")
    with os.fdopen(fd, "wb") as f:
        f.write(text.encode("utf-8"))
    os.replace(tmp, a.out)
    s = pm["since_last"]
    today = pm["regimes"][-1][1] if pm["regimes"] else regime.UNKNOWN
    print(f"loop_postmortem: {pm['label']}: regime today {today}; {len(pm['episodes'])} drawdown episode(s), "
          f"{s['new_episodes']} new; new worst days {s['new_worst_days'] or 'none'}"
          + ("" if s["previous_date"] is None else f" (since {s['previous_date']})") + f" -> {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

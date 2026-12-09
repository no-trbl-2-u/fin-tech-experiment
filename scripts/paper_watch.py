"""The paper watch (plan/26, chunk 26.13, finding TW-2, D90, D91): the paper run's dollar target against the simulator's.

  python3 scripts/paper_watch.py --ledger <paper ledger .jsonl> --forward <forward JSON> --out <tmp>/watch.json

For each paper `decision` in the ledger, its targets times the $2,000 slice against the `weights` the forward
file holds for the same rule (matched by label) on the same signal date. A row is flagged when the dollar gap is
over $40 (2% of the slice) and when paper ordered on a date the rule's weights did not change. Reports only: it
sends nothing, changes no rule or limit, and writes --out and nothing else. A flag is not evidence.

Exit 0 with a report (no decision gives an empty one). Exit 2 on input it cannot read, one line on stderr
starting `paper_watch: bad input:`, nothing written. No network, no broker client.
Contract: docs/specs/sim-gap.md, "The paper watch".
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import sim_gap as runner  # noqa: E402

from engine import sim_gap  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ledger", required=True, help="the paper ledger (JSON lines)")
    ap.add_argument("--forward", required=True, help="the newest forward JSON file from scripts/forward_sim.py")
    ap.add_argument("--out", required=True, help="where to write watch.json")
    a = ap.parse_args(argv)
    try:
        records = runner.read_ledger(a.ledger)
        try:
            with open(a.forward, encoding="utf-8") as f:
                forward = json.load(f)
        except (OSError, ValueError) as e:
            raise ValueError(f"forward file: {e}") from None
        if not isinstance(forward, dict):
            raise ValueError(f"forward file {a.forward}: not a JSON object")
        report = sim_gap.paper_watch(records, forward)
    except ValueError as e:
        print(f"paper_watch: bad input: {e}", file=sys.stderr)
        return 2
    runner.write(a.out, runner.dumps(report))
    print(f"paper_watch: {len(report['rows'])} decision(s) compared, {report['flagged']} flagged, "
          f"{len(report['left_out'])} left out")
    for r in report["rows"]:
        if r["flags"]:
            print(f"  {r['signal_date']} {r['rule']}: gap ${r['gap_usd']:.2f}, {', '.join(r['flags'])} (not evidence)")
    for x in report["left_out"]:
        print(f"  {x['signal_date']} {x['rule']}: left out, {x['reason']}")
    print(report["what"])
    return 0


if __name__ == "__main__":
    sys.exit(main())

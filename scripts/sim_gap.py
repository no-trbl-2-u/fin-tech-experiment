"""Gap report: price each paper fill as the simulator would have (plan 14, chunk 14.1).

  python3 scripts/sim_gap.py --ledger <paper ledger .jsonl> --forward <forward JSON or folder> [<more> ...] \
      [--costs config/costs.yaml] --out <report JSON>

For each paper fill in the ledger (a `fill` record written by engine/alpaca_adapter.py), the price the
simulator would have assumed against the price paper gave, and the total of the difference. The opens
come from the forward files' `opens` (scripts/forward_sim.py), each fill from the earliest file that holds
its session, and the costs from that file's `costs_used` (config/costs.yaml when it has none). A fill
that cannot be priced is listed with its reason and left out of the total, never counted as zero.
Each row also says what the ledger shows of a quantity difference: "notional" (a dollar order),
"partial" (two or more fill records, or a quantity order filled below its size), or "price only". A tag is
what the ledger reveals, not the whole cause.
This is paper against the simulator, not live costs: Alpaca paper fills leave out slippage and fees.

Exit 0 with a report (an empty ledger gives an empty report). Exit 2 on input it cannot read: a ledger
that is missing, is not JSON lines or fails its hash chain; a forward file that is missing, is not a
JSON object or has no usable `opens`; a costs file that does not load. On exit 2 nothing is written
and an older report at --out is left as it was.

Read only: no broker client, no network, no order. It writes --out and nothing else.
Contract: docs/specs/sim-gap.md.
"""
import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import sim_gap  # noqa: E402
from engine.broker import BrokerError, load_costs  # noqa: E402
from engine.ledger import Ledger  # noqa: E402


def read_ledger(path):
    """The ledger's records in file order. Raises ValueError for a file that is not there, cannot be
    read or fails verify() (the hash chain, and the head record when there is one). Writes nothing."""
    if not os.path.isfile(path):
        raise ValueError("ledger file: not found")
    try:
        led = Ledger(path)
        ok, bad = led.verify()
        if not ok:
            raise ValueError(f"ledger file: fails verification at record {bad}")
        return list(led)
    except (OSError, UnicodeDecodeError) as e:
        raise ValueError(f"ledger file: {type(e).__name__}") from None


def read_forward(path):
    """One forward file as a dict. Raises ValueError for a file that is not there, is not a JSON object
    or has no `opens` (written before forward_sim.py added it)."""
    try:
        with open(path, encoding="utf-8") as f:
            forward = json.load(f)
    except (OSError, ValueError) as e:
        raise ValueError(f"forward file: {e}") from None
    if not isinstance(forward, dict):
        raise ValueError(f"forward file {path}: not a JSON object")
    if "opens" not in forward:
        raise ValueError(f"forward file {path}: no `opens` (written before forward_sim.py added it)")
    return forward


def read_forwards(paths):
    """[(label, forward dict)] from files and folders. A folder gives its `*.json` files, not the
    `*.rerun-*.json` copies a same-day rerun leaves beside the day's file (D69); a file there that has no
    `opens` is skipped, as a file named on its own is refused. Raises ValueError when none is usable."""
    found = []
    for raw in paths:
        p = Path(raw)
        if p.is_dir():
            for f in sorted(p.glob("*.json")):
                if ".rerun-" in f.name:
                    continue
                try:
                    found.append((f.name, read_forward(f)))
                except ValueError as e:
                    if "no `opens`" not in str(e):
                        raise
        else:
            found.append((p.name, read_forward(p)))
    if not found:
        raise ValueError("forward file: none with `opens` found")
    labels = [x[0] for x in found]
    if len(set(labels)) != len(labels):
        raise ValueError("forward file: two files have the same name; give them distinct names")
    return found


def dumps(report):
    """The file's text: keys in the order gap() builds them, LF line ends, one final newline."""
    return json.dumps(report, indent=1, ensure_ascii=False, allow_nan=False) + "\n"


def write(path, text):
    """Write the whole file or nothing: a temporary file in the same folder, then a rename over `path`."""
    folder = os.path.dirname(os.path.abspath(path))
    os.makedirs(folder, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=folder, prefix=".sim-gap-", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(text.encode("utf-8"))
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ledger", required=True, help="the paper ledger (JSON lines), as fetched from paper-ledger")
    ap.add_argument("--forward", required=True, nargs="+",
                    help="forward JSON files from scripts/forward_sim.py, or folders of them (their `opens` and `costs_used`)")
    ap.add_argument("--costs", default=str(ROOT / "config" / "costs.yaml"), help="the simulator's costs file")
    ap.add_argument("--out", required=True, help="where to write the report JSON")
    a = ap.parse_args(argv)
    try:
        records = read_ledger(a.ledger)
        forwards = read_forwards(a.forward)
        try:
            costs = load_costs(a.costs)
        except BrokerError as e:
            raise ValueError(f"costs file: {e}") from None
        text = dumps(sim_gap.gap_forward(records, forwards, costs))
    except ValueError as e:
        print(f"sim_gap: bad input: {e}", file=sys.stderr)
        return 2
    write(a.out, text)
    r = json.loads(text)
    total = "no total" if r["total_gap_usd"] is None else f"total gap {r['total_gap_usd']:+.2f} USD"
    print(f"sim_gap: {r['fills_compared']} fills compared, {r['fills_left_out']} left out; {total} -> {a.out}")
    for x in r["rows"]:
        print(f"  {x['session_date']} {x['side']} {x['qty']:g} {x['symbol']}: simulator {x['sim_price']:.4f}, "
              f"paper {x['paper_price']:.4f}, gap {x['gap_bps']:+.2f} bps, {x['gap_usd']:+.2f} USD "
              f"(open and costs from {x['forward_file']}, costs: {x['costs_from']}; "
              f"causes: {', '.join(x['causes']) or 'price only'})")
    for x in r["left_out"]:
        print(f"  left out ({x['reason']}): {x['side']} {x['qty']} {x['symbol']} at {x['paper_price']}")
    c = r["cause_counts"]
    print("sim_gap: causes (rows with each tag; a row can have two): " + ", ".join(f"{k} {c[k]}" for k in c))
    print(f"sim_gap: {r['what']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

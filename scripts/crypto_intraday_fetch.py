"""Fetch 5-minute USD-coin bars into data/intraday/crypto/ after a probe (spec 36, chunk 36.2). Read-only, no orders.

  python3 scripts/crypto_intraday_fetch.py --symbols BTC/USD ETH/USD --start 2021-01-01 [--end 2024-12-02]

The first step is one small BTC/USD request for one UTC day dated before 2024-12-03; the second asks for its first
available bar. If the probe is refused or empty the command stops (exit 2), writes the answer to
data/intraday/crypto/manifest.json and fetches nothing else. --end after 2024-12-02, a symbol that is not <COIN>/USD
and an output folder outside data/intraday/crypto/ are refused before any client is built. Crypto history needs no
key; keys in the environment or <repo root>/.env are used if both are set, and never printed.

Requests go through the pacer and retry of scripts/intraday_run.py (plan 29), which forwards get_crypto_bars.
"""
import argparse
import os
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from engine import envkeys  # noqa: E402
from engine.intraday import crypto_intake as intake  # noqa: E402


def _paced(client):
    import intraday_run as run
    return run.PacedClient(client, run.Pacer())


def main(argv=None, client=None, request_builder=None, root=ROOT, env_file=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--symbols", nargs="+", required=True, metavar="COIN/USD")
    ap.add_argument("--start", type=date.fromisoformat, required=True)
    ap.add_argument("--end", type=date.fromisoformat, default=intake.CUTOFF)
    ap.add_argument("--out", default=None, help="default <repo>/data/intraday/crypto; must stay inside it")
    a = ap.parse_args(argv)
    env_file = Path(root) / ".env" if env_file is None else env_file
    try:
        for s in a.symbols:                                    # a refusal builds no client and reads no key
            intake.check_request(s, a.start, a.end, intake.folder_of(root) if a.out is None else a.out, root)
        if client is None:
            env = envkeys.with_env_file(os.environ, env_file)
            client = _paced(intake._alpaca_client(env))
        res = intake.run_intake(a.symbols, a.start, a.end, client=client, request_builder=request_builder,
                                root=root, out_dir=a.out)
    except intake.ProbeRefused as e:
        print(f"STOPPED: {e}", file=sys.stderr)
        return 2
    except intake.IntakeError as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    p = res["probe"]
    print(f"probe: {p['answer']} ({p['bars']} bars on {p['date']}); first BTC/USD 5-minute date: "
          f"{res['first_5min_date'].get(intake.PROBE_SYMBOL)}")
    for name, rec in sorted(res["files"].items()):
        print(f"stored {name}: {rec['rows']} rows {rec['first']}..{rec['last']}")
    for sym, why in sorted(res["no_bars"].items()):
        print(f"no bars {sym}: {why}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

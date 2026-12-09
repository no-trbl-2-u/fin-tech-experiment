"""Fetch 5-minute and daily SIP bars into data/intraday/ after a probe (spec 29, chunk 29.1). Read-only, no orders.

  python3 scripts/intraday_fetch.py --symbols SPY --start 2016-01-01 --end 2024-12-02 [--timeframes 5Min 1Day]

The first step is one small SPY request dated before 2024-12-03 on feed sip. If it is refused or empty the
command stops (exit 2), writes the answer to data/intraday/manifest.json and fetches nothing on any feed.
--end after 2024-12-02, a timeframe other than 5Min or 1Day, a feed other than sip (unless --allow-feed names
that same feed, the owner's flag) and an output folder outside data/intraday/ are refused before any request.

Keys (never printed) come from engine.envkeys: the environment first, else <repo root>/.env.
"""
import argparse
import os
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import envkeys  # noqa: E402
from engine.intraday import intake  # noqa: E402


def main(argv=None, client=None, request_builder=None, root=ROOT, env_file=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--symbols", nargs="+", default=["SPY"])
    ap.add_argument("--start", type=date.fromisoformat, required=True)
    ap.add_argument("--end", type=date.fromisoformat, required=True)
    ap.add_argument("--timeframes", nargs="+", default=list(intake.TIMEFRAMES))
    ap.add_argument("--feed", default=intake.DEFAULT_FEED)
    ap.add_argument("--allow-feed", default=None, metavar="FEED",
                    help="owner's flag: the one non-sip feed this run may use; it must equal --feed")
    ap.add_argument("--out", default=None, help="default <repo>/data/intraday; must stay inside it")
    a = ap.parse_args(argv)
    env_file = Path(root) / ".env" if env_file is None else env_file
    try:
        env = envkeys.with_env_file(os.environ, env_file) if client is None else None
        res = intake.run_intake(a.symbols, a.start, a.end, a.timeframes, a.feed, client=client,
                                request_builder=request_builder, root=root, out_dir=a.out,
                                allow_feed=a.allow_feed, env=env)
    except intake.ProbeRefused as e:
        print(f"STOPPED: {e}", file=sys.stderr)
        return 2
    except intake.IntakeError as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    print(f"probe: {res['probe']['answer']} ({res['probe']['bars']} bars on {res['probe']['date']}, "
          f"feed {res['probe']['feed']}); first SPY 5-minute date: {res['first_5min_date'].get('SPY')}")
    for name, rec in sorted(res["files"].items()):
        print(f"wrote {name}: {rec['rows']} rows {rec['first']}..{rec['last']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

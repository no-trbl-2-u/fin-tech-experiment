"""Fetch daily bars from Alpaca market data and write CSV + meta JSON. Read-only, no orders.

  python3 scripts/fetch_bars.py --symbol SPY --start 2016-01-01 --end 2026-12-02 \
      --out data/fetched/spy_iex.csv [--feed iex] [--adjustment all] [--compare data/raw/spy_daily.csv]

Keys (never printed) come from the environment: APCA_API_KEY_ID / APCA_API_SECRET_KEY first, else
ALPACA_API_KEY / ALPACA_API_SECRET. When the environment has neither pair, the same names are read
from <repo root>/.env (engine.envkeys reads those four names only and ignores the rest of the file,
ALPACA_API_BASE_URL included). The environment always wins. Refuses to overwrite.
--compare FILE diffs the fetched CSV against FILE and lists mismatched rows (exit 1 if any).
--compare-only A B diffs two existing CSVs with no network.
Note: the free plan is IEX only; data/raw/spy_daily.csv came from SIP, so volume (and a few
prices) will differ. Use --ignore-volume and read the price mismatches accordingly.
"""
import argparse
import os
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import envkeys  # noqa: E402
from engine.fetch import (ADJUSTMENTS, FEEDS, FetchError, compare_csv, meta_path,  # noqa: E402
                          fetch_daily_bars_report, write_bars)


def report(res, a_name, b_name, limit=50):
    print(f"compared {res['compared']} common dates ({a_name} vs {b_name})")
    print(f"only in {a_name}: {len(res['only_in_a'])}; only in {b_name}: {len(res['only_in_b'])}; "
          f"mismatched cells: {len(res['mismatches'])}")
    for d in res["only_in_a"][:limit]:
        print(f"  only in {a_name}: {d}")
    for d in res["only_in_b"][:limit]:
        print(f"  only in {b_name}: {d}")
    for d, f, x, y in res["mismatches"][:limit]:
        print(f"  {d} {f}: {x} vs {y}")
    print("MATCH" if res["ok"] else "DIFFERENCES FOUND")


def main(argv=None, client=None, request_builder=None, env_file=ROOT / ".env"):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--symbol", default=None, help="default SPY, or BTC/USD with --asset-class crypto")
    ap.add_argument("--asset-class", default="us_equity", choices=["us_equity", "crypto"])
    ap.add_argument("--start", type=date.fromisoformat)
    ap.add_argument("--end", type=date.fromisoformat)
    ap.add_argument("--out")
    ap.add_argument("--feed", default="iex", choices=FEEDS)
    ap.add_argument("--adjustment", default="all", choices=ADJUSTMENTS)
    ap.add_argument("--compare", metavar="FILE")
    ap.add_argument("--compare-only", nargs=2, metavar=("A", "B"))
    ap.add_argument("--ignore-volume", action="store_true")
    ap.add_argument("--price-tol", type=float, default=0.0051)
    a = ap.parse_args(argv)
    a.symbol = a.symbol or ("BTC/USD" if a.asset_class == "crypto" else "SPY")
    try:
        if a.compare_only:
            res = compare_csv(*a.compare_only, price_tol=a.price_tol, ignore_volume=a.ignore_volume)
            report(res, *a.compare_only)
            return 0 if res["ok"] else 1
        if not (a.start and a.end and a.out):
            ap.error("--start, --end and --out are required unless --compare-only")
        # The file is read only when a real client is about to be built and the environment has no keys.
        env = envkeys.with_env_file(os.environ, env_file) if client is None else None
        res = fetch_daily_bars_report(a.symbol, a.start, a.end, client=client, feed=a.feed,
                                adjustment=a.adjustment, request_builder=request_builder,
                                asset_class=a.asset_class, env=env)
        meta = write_bars(res.rows, a.out, a.symbol, a.feed, a.adjustment, asset_class=a.asset_class,
                          report=res)
        print(f"wrote {a.out}: {meta['row_count']} rows {meta['first_date']}..{meta['last_date']} "
              f"({a.feed}, {a.adjustment})")
        for note in res.notes:
            print(f"WARNING: {note}")
        if res.gaps:
            print(f"WARNING: gaps listed in {meta_path(a.out)}")
        if a.compare:
            res = compare_csv(a.out, a.compare, price_tol=a.price_tol, ignore_volume=a.ignore_volume)
            report(res, "fetched", a.compare)
            return 0 if res["ok"] else 1
        return 0
    except FetchError as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

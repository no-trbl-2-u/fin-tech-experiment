"""Draw the intraday universe once from Alpaca's asset list (spec 29, chunk 29.3; D117). Read-only, no orders.

  python3 scripts/intraday_universe.py [--check-delisted]

Writes results/intraday/universe-<date>.json: the rule, the counts dropped by each filter, the date drawn, the
symbols, the bias and a hash. A second draw, or an --out outside results/intraday/, is refused before any key is read or client built. --check-delisted also asks whether Alpaca lists five
names delisted between 2016 and 2024 and serves their bars (needs the owner's keys; run in chunk 29.10).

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
from engine.intraday import intake, universe  # noqa: E402


def main(argv=None, asset_client=None, bars_client=None, request_builder=None, root=ROOT, today=None,
         env_file=None, assets_request_builder=None, client_factory=None, bars_factory=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check-delisted", action="store_true")
    ap.add_argument("--out", default=None, help="default <repo>/results/intraday; must be that folder")
    a = ap.parse_args(argv)
    env_file = Path(root) / ".env" if env_file is None else env_file
    try:
        universe.check_draw(root, a.out)                  # first: a refusal reads no key and builds no client
        if asset_client is None or (a.check_delisted and bars_client is None):
            env = envkeys.with_env_file(os.environ, env_file)
            if envkeys.resolve(env) == (None, None):
                raise universe.UniverseError(envkeys.MISSING)
            if asset_client is None:
                asset_client = (client_factory or universe._alpaca_trading_client)(env)
            if a.check_delisted and bars_client is None:
                bars_client = (bars_factory or intake._alpaca_client)(env)
        assets = universe.fetch_assets(asset_client, assets_request_builder)
        delisted = universe.check_delisted(assets, bars_client, request_builder) if a.check_delisted else None
        u = universe.build_universe(assets, today or date.today(), delisted)
        path = universe.write_universe(u, root=root, out_dir=a.out)
    except universe.UniverseError as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    c = u["counts"]
    print(f"wrote {path}: listed {c['listed']}, dropped {c['dropped']}, kept {c['kept']} "
          f"({c['kept_active']} active, {c['kept_inactive']} inactive); sha256 {u['sha256']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

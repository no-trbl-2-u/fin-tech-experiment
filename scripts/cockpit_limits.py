#!/usr/bin/env python3
"""Write cockpit/public/limits.json from the config files (spec 41, chunk 41.1, A2).

    python3 scripts/cockpit_limits.py            write the file
    python3 scripts/cockpit_limits.py --check    exit 1 when the committed file differs from a fresh run

The cockpit page shows each limit beside its value now. No limit is typed here: every number comes through the
engine's own loaders, engine.governor.load_limits and governor.drawdown_limits (config/limits.yaml),
engine.slice (the daily ETF slice's start, VIRTUAL_USD), engine.daytrade.config.load (config/daytrade.yaml), engine.cryptotrade.config.load (config/crypto_daytrade.yaml and the
fees of config/costs.yaml) and engine.spreadtrade.config.load (config/options_spread.yaml, the options spread pot). A test (tests/test_cockpit_limits.py) fails when the committed file is not what a fresh run
writes, so a changed limit cannot reach the page unnoticed. Read only on the config: nothing here edits it.

The site deploys from main, so the limits shown are main's.
"""
import argparse
import dataclasses
import json
import sys
from datetime import time
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engine import governor  # noqa: E402
from engine import slice as eslice  # noqa: E402
from engine.cryptotrade import config as crypto_config  # noqa: E402
from engine.daytrade import config as daytrade_config  # noqa: E402
from engine.spreadtrade import config as spread_config  # noqa: E402

OUT = ROOT / "cockpit" / "public" / "limits.json"
SOURCES = {"account": "config/limits.yaml", "drawdown": "config/limits.yaml (ADR-0038)",
           "etf": "engine/slice.py (VIRTUAL_USD, BROKER)",
           "stock": "config/daytrade.yaml", "crypto": "config/crypto_daytrade.yaml and config/costs.yaml",
           "options": "config/options_spread.yaml"}


def _plain(v):
    """A loader value as plain JSON: a time of day is HH:MM text, a tuple is a list, a Decimal is a number."""
    if isinstance(v, time):
        return v.strftime("%H:%M")
    if isinstance(v, (tuple, list)):
        return [_plain(x) for x in v]
    if isinstance(v, Decimal):
        return float(v)
    return v


def _cfg(cfg):
    return {f.name: _plain(getattr(cfg, f.name)) for f in dataclasses.fields(cfg)}


def build(limits_path=None, daytrade_path=None, crypto_path=None, costs_path=None, options_path=None):
    """The limits as one dict. Each path defaults to the repo's config file; a test passes copies."""
    limits_path = Path(limits_path or governor_limits_path())
    account = governor.load_limits(limits_path)
    dt = daytrade_config.load(path=daytrade_path or daytrade_config.CONFIG_PATH, limits_path=limits_path)
    cdt = crypto_config.load(path=crypto_path or crypto_config.CONFIG_PATH, limits_path=limits_path,
                             costs_path=costs_path or crypto_config.COSTS_PATH)
    opt = spread_config.load(options_path or spread_config.CONFIG_PATH)
    return {"sources": dict(SOURCES), "account": _plain(account), "drawdown": governor.drawdown_limits(account),
            "etf": {"pot_usd": eslice.VIRTUAL_USD, "broker": eslice.BROKER},
            "stock": _cfg(dt), "crypto": _cfg(cdt), "options": _cfg(opt)}


def governor_limits_path():
    return daytrade_config.LIMITS_PATH


def render(data):
    """The file's exact text: indented JSON, a final line feed."""
    return json.dumps(data, indent=2, ensure_ascii=True) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true", help="exit 1 when the file differs from a fresh run")
    ap.add_argument("--out", default=str(OUT), help="the file to write or check")
    args = ap.parse_args(argv)
    text, out = render(build()), Path(args.out)
    if args.check:
        have = out.read_text(encoding="utf-8") if out.exists() else None
        if have != text:
            print(f"{out} differs from a fresh run: python3 scripts/cockpit_limits.py")
            return 1
        print(f"{out} matches the config files")
        return 0
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""The day-trading session's data commands (spec 35, chunk 35.6, A9). Read-only; no order of any kind.

  python3 scripts/daytrade_data.py clock
  python3 scripts/daytrade_data.py scan [--top N]
  python3 scripts/daytrade_data.py bars SYMBOL --timeframe 1Min|5Min [--limit N] [--days D]
  python3 scripts/daytrade_data.py quote SYMBOL
  python3 scripts/daytrade_data.py news SYMBOL [--hours N]
  python3 scripts/daytrade_data.py filings SYMBOL [--days N]

Each command prints one JSON object on stdout with `fetched_at` (UTC) and, for prices, `feed` ("iex": every price
request names it and there is no flag to change it). A refusal or failure prints {"error": ..., "fetched_at": ...} and
exits 1; a client exception is named by its type only. Alpaca keys come from the environment (engine.envkeys: the
environment first, else <repo root>/.env, the four key names only). `filings` needs SEC_USER_AGENT in the
environment (an app name and a contact, as SEC asks) and refuses without it; it is never read from a file.
See engine/daytrade/data.py for the sources and the rules.
"""
import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import envkeys  # noqa: E402
from engine.daytrade import data  # noqa: E402
from engine.daytrade.calllog import logged  # noqa: E402

ENV_FILE = ROOT / ".env"
SEC_UA_MISSING = ("SEC_USER_AGENT is not set: SEC requires a User-Agent that names who is asking (an app name and a "
                  "contact email). Set it in the environment; it is not stored in the repo.")


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise data.DataError(f"usage: {message}")


def _parser():
    ap = _Parser(prog="daytrade_data.py", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="command", required=True, parser_class=_Parser)
    sub.add_parser("clock")
    p = sub.add_parser("scan")
    p.add_argument("--top", type=int, default=10)
    p = sub.add_parser("bars")
    p.add_argument("symbol")
    p.add_argument("--timeframe", required=True, choices=sorted(data.TIMEFRAMES))
    p.add_argument("--limit", type=int, default=30)
    p.add_argument("--days", type=int, default=1)
    p = sub.add_parser("quote")
    p.add_argument("symbol")
    p = sub.add_parser("news")
    p.add_argument("symbol")
    p.add_argument("--hours", type=int, default=24)
    p = sub.add_parser("filings")
    p.add_argument("symbol")
    p.add_argument("--days", type=int, default=14)
    return ap


def _run(a, ctx):
    c = a.command
    if c == "clock":
        return data.clock(ctx)
    if c == "scan":
        return data.scan(ctx, a.top)
    if c == "bars":
        return data.bars(ctx, a.symbol, a.timeframe, a.limit, a.days)
    if c == "quote":
        return data.quote(ctx, a.symbol)
    if c == "news":
        return data.news(ctx, a.symbol, a.hours)
    return data.filings(ctx, a.symbol, a.days)


@logged("daytrade_data", subcommands=('clock', 'scan', 'bars', 'quote', 'news', 'filings'))
def main(argv=None, env=None, context_factory=None, out=None):
    out = sys.stdout if out is None else out
    try:
        a = _parser().parse_args(argv)
        injected = context_factory is not None
        env = os.environ if env is None else env
        ua = (env.get("SEC_USER_AGENT") or "").strip() or None
        if a.command == "filings" and ua is None:
            raise data.DataError(SEC_UA_MISSING)
        if not injected:
            env = envkeys.with_env_file(env, ENV_FILE)
        ctx = context_factory(env, ua) if injected else data.build_context(env, ua)
        result = _run(a, ctx)
        code = 0
    except data.DataError as e:
        result, code = {"error": str(e), "fetched_at": data.stamp(data._utcnow())}, 1
    except Exception as e:  # a client's message may echo request details: name the type only
        result = {"error": "the data source raised an error", "error_type": type(e).__name__,
                  "fetched_at": data.stamp(data._utcnow())}
        code = 1
    print(json.dumps(result, allow_nan=False), file=out)
    return code


if __name__ == "__main__":
    sys.exit(main())

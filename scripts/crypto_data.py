"""The crypto trader session's data commands (spec 37, chunk 37.8, A8). Read-only; no order of any kind.

  python3 scripts/crypto_data.py scan [--top N]
  python3 scripts/crypto_data.py bars SYMBOL [--minutes N]
  python3 scripts/crypto_data.py quote SYMBOL
  python3 scripts/crypto_data.py news SYMBOL [--hours N]

SYMBOL is a coin against dollars, like BTC/USD. Each command prints one JSON object on stdout with `fetched_at`
(UTC). Prices are strings (Decimal). A refusal or failure prints {"error": ..., "fetched_at": ...} and exits 1;
a usage error exits 2; a client exception is named by its type only. Exit 0 means the answer was read.

  scan   ranks the tradable USD coins (engine/cryptotrade/coins: stablecoins out) by the last 60 minutes' dollar
         volume (sum of close x volume of the 5-minute bars), with the % move over the same bars; top N (default: the pot config's `scan_top` key).
         The coin list is Alpaca's asset list, read-only on the paper endpoint (keys from the environment, only to
         read that list); each good read is saved to data/cryptotrade/scan_coins.json. If the read fails, the coin
         list comes from that cache and the answer says so (`coin_source: "cache"`, `coin_source_note`); with no
         cache the scan fails. A coin whose bars cannot be read is listed in `skipped`, never guessed.
  bars   5-minute bars of the last N minutes (default 120, at most 1440), oldest first.
  quote  the latest quote and the latest trade, each with its age in seconds.
  news   Alpaca news for the coin over the last N hours (default 24): headline, summary, source, time, id; no body.
         `news_available: false` with a reason when this alpaca-py has no news client or there is no key pair.

Crypto market data needs no key. No flag changes the feed, the account or the endpoint; nothing here can send an order.
"""
import argparse
import json
import os
import re
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import envkeys  # noqa: E402
from engine.cryptotrade import coins as coinlist  # noqa: E402
from engine.cryptotrade import config as cconfig  # noqa: E402
from engine.cryptotrade import data  # noqa: E402
from engine.cryptotrade.calllog import logged  # noqa: E402

UTC = timezone.utc
CACHE_PATH = ROOT / "data" / "cryptotrade" / "scan_coins.json"
ENV_FILE = ROOT / ".env"
SCAN_MINUTES = 60
BAR_FRAME = "5Min"
MAX_BARS_MINUTES = 1440
NEWS_LIMIT = 10
SUMMARY_CHARS = 300
_SYMBOL = re.compile(r"[A-Z0-9]{1,10}/USD")


class UsageError(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise UsageError(f"usage: {message}")


def _symbol(s):
    if not _SYMBOL.fullmatch(s):
        raise UsageError(f"usage: symbol must look like BTC/USD, got {s!r}")
    return s


def _parser():
    ap = _Parser(prog="crypto_data.py", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="command", required=True, parser_class=_Parser)
    p = sub.add_parser("scan")
    p.add_argument("--top", type=int, default=None)
    p = sub.add_parser("bars")
    p.add_argument("symbol", type=_symbol)
    p.add_argument("--minutes", type=int, default=120)
    p = sub.add_parser("quote")
    p.add_argument("symbol", type=_symbol)
    p = sub.add_parser("news")
    p.add_argument("symbol", type=_symbol)
    p.add_argument("--hours", type=int, default=24)
    return ap


@dataclass
class Deps:
    """What is injected in tests; None means the real thing."""
    now: object = None          # () -> aware datetime
    bars: object = None         # (symbol, start, end, timeframe) -> engine.cryptotrade.data.bars rows
    quote: object = None        # (symbol) -> data.latest_quote's dict
    trade: object = None        # (symbol) -> data.latest_trade's dict
    coins: object = None        # (cfg, env) -> {symbol: CoinSpec}; raises when the asset list cannot be read
    news_client: object = None  # (env) -> (client or None, why)
    news_request: object = None  # (**fields) -> the request object; None means alpaca-py's NewsRequest (imported lazily)
    cache_path: object = CACHE_PATH
    config_path: object = cconfig.CONFIG_PATH
    limits_path: object = cconfig.LIMITS_PATH
    costs_path: object = cconfig.COSTS_PATH


def _real_coins(cfg, env):  # pragma: no cover - needs alpaca-py and keys
    from alpaca.trading.client import TradingClient
    key, secret = envkeys.resolve(env)
    if not key or not secret:
        raise RuntimeError("no keys")
    return coinlist.fetch_coins(TradingClient(key, secret, paper=True), cfg)


def _stamp(t):
    return t.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _s(x):
    return format(x, "f") if isinstance(x, Decimal) else x


def _bar_json(b):
    return {"time": _stamp(b["time"]), **{k: _s(b[k]) for k in ("open", "high", "low", "close", "volume")}}


def _read_cache(path):
    try:
        d = json.loads(Path(path).read_text(encoding="utf-8"))
        syms = d["symbols"]
        if not isinstance(syms, list) or not syms or not all(isinstance(s, str) and _SYMBOL.fullmatch(s) for s in syms):
            return None
        return sorted(syms), d.get("saved_at")
    except Exception:
        return None


def _write_cache(path, symbols, now):
    try:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"saved_at": _stamp(now), "symbols": sorted(symbols)}), encoding="utf-8")
        return True
    except Exception:
        return False


def cmd_scan(a, d, env, now):
    cfg = cconfig.load(d.config_path, d.limits_path, d.costs_path)
    out = {"fetched_at": _stamp(now), "window_minutes": SCAN_MINUTES, "timeframe": BAR_FRAME}
    try:
        symbols = sorted((d.coins or _real_coins)(cfg, env))
        if not symbols:
            raise RuntimeError("empty asset list")
        out["coin_source"] = "assets"
        out["cache_written"] = _write_cache(d.cache_path, symbols, now)
    except Exception as e:
        cached = _read_cache(d.cache_path)
        if cached is None:
            raise data.DataError(f"the coin list could not be read ({type(e).__name__}) and there is no scan cache")
        symbols = [s for s in cached[0] if s.split("/")[0] not in cfg.stablecoins]
        out["coin_source"] = "cache"
        out["coin_source_note"] = (f"the asset list could not be read ({type(e).__name__}); the coin list is from the "
                                   f"last scan cache saved {cached[1]}, so a coin delisted since is not excluded")
    get_bars = d.bars or data.bars
    start = now - timedelta(minutes=SCAN_MINUTES)
    rows, skipped = [], []
    for sym in symbols:
        try:
            s = data.summarize_bars(get_bars(sym, start, now, BAR_FRAME))
        except Exception as e:
            skipped.append({"symbol": sym, "why": type(e).__name__})
            continue
        if s is None:
            skipped.append({"symbol": sym, "why": "no bars"})
        else:
            rows.append({"symbol": sym, **s})
    width = cfg.scan_top if a.top is None else a.top
    top = data.rank_coins(rows, width)
    out["scan_top"] = width
    out.update({"coins_considered": len(symbols), "coins_ranked": len(rows), "skipped": skipped,
                "top": [{"rank": i + 1, "symbol": r["symbol"], "dollar_volume_60m": _s(r["dollar_volume"].quantize(Decimal("0.01"))),
                         "pct_move_60m": _s(r["pct_move"].quantize(Decimal("0.01"))), "last_close": _s(r["last_close"]),
                         "bars": r["bars"], "last_bar_time": _stamp(r["last_bar_time"])} for i, r in enumerate(top)]})
    return out


def cmd_bars(a, d, env, now):
    if not 1 <= a.minutes <= MAX_BARS_MINUTES:
        raise UsageError(f"usage: --minutes must be 1 to {MAX_BARS_MINUTES}")
    rows = (d.bars or data.bars)(a.symbol, now - timedelta(minutes=a.minutes), now, BAR_FRAME)
    return {"fetched_at": _stamp(now), "symbol": a.symbol, "timeframe": BAR_FRAME, "minutes": a.minutes,
            "feed": data.FEED, "bars": [_bar_json(b) for b in rows]}


def cmd_quote(a, d, env, now):
    q = (d.quote or data.latest_quote)(a.symbol)
    t = (d.trade or data.latest_trade)(a.symbol)
    return {"fetched_at": _stamp(now), "symbol": a.symbol, "feed": data.FEED,
            "quote": {"bid": _s(q["bid"]), "ask": _s(q["ask"]), "bid_size": _s(q["bid_size"]), "ask_size": _s(q["ask_size"]),
                      "time": _stamp(q["time"]), "age_seconds": round((now - q["time"]).total_seconds(), 1)},
            "trade": {"price": _s(t["price"]), "size": _s(t["size"]), "time": _stamp(t["time"]),
                      "age_seconds": round((now - t["time"]).total_seconds(), 1)}}


def cmd_news(a, d, env, now):
    if not 1 <= a.hours <= 168:
        raise UsageError("usage: --hours must be 1 to 168")
    out = {"fetched_at": _stamp(now), "symbol": a.symbol, "hours": a.hours}
    client, why = (d.news_client or data.news_client)(env)
    if client is None:
        out.update({"news_available": False, "reason": why, "items": []})
        return out
    make = d.news_request
    if make is None:  # pragma: no cover - tests inject a builder so the real package is never imported in-process
        from alpaca.data.requests import NewsRequest as make
    res = client.get_news(make(symbols=a.symbol, start=now - timedelta(hours=a.hours), end=now,
                                      limit=NEWS_LIMIT, sort="desc"))
    raw = (res.data if hasattr(res, "data") else res).get("news", [])
    items = []
    for n in raw[:NEWS_LIMIT]:
        g = (lambda k: n.get(k)) if isinstance(n, dict) else (lambda k: getattr(n, k, None))
        t = g("created_at")
        items.append({"id": str(g("id")), "time": _stamp(t) if t else None, "source": g("source"),
                      "headline": g("headline"), "summary": (g("summary") or "")[:SUMMARY_CHARS], "url": g("url")})
    out.update({"news_available": True, "items": items})
    return out


COMMANDS = {"scan": cmd_scan, "bars": cmd_bars, "quote": cmd_quote, "news": cmd_news}


@logged("crypto_data", subcommands=("scan", "bars", "quote", "news"))
def main(argv=None, env=None, deps=None, out=None):
    out = sys.stdout if out is None else out
    d = deps or Deps()
    now = (d.now or (lambda: datetime.now(UTC)))()
    try:
        a = _parser().parse_args(argv)
        env = os.environ if env is None else env
        if deps is None:
            env = envkeys.with_env_file(env, ENV_FILE)
        result, code = COMMANDS[a.command](a, d, env, now), 0
    except UsageError as e:
        result, code = {"error": str(e), "fetched_at": _stamp(now)}, 2
    except (data.DataError, cconfig.CryptoTradeConfigError) as e:
        result, code = {"error": str(e), "fetched_at": _stamp(now)}, 1
    except Exception as e:  # a client's message may echo request details: name the type only
        result = {"error": "the data source raised an error", "error_type": type(e).__name__, "fetched_at": _stamp(now)}
        code = 1
    print(json.dumps(result, allow_nan=False), file=out)
    return code


if __name__ == "__main__":
    sys.exit(main())

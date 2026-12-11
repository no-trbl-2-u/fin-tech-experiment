"""The intraday universe: Alpaca's asset list, drawn once and frozen (spec 29, chunk 29.3, A4, A5; D117).

build_universe(assets, drawn, delisted=None) -> the universe record (rule, counts dropped by each filter,
date drawn, symbols, the bias, sha256). fetch_assets(client) is the one account-side call: a read-only asset
list through an injected client. check_delisted(assets, bars_client) asks, for five names delisted between
2016 and 2024, whether Alpaca lists them and serves their bars. write_universe / verify_file store and re-read
results/intraday/universe-<date>.json.

Rules:
- The only client method called is get_all_assets (and, for the delisted check, get_stock_bars on a separate
  data client). Nothing here imports or calls an order path.
- The rule (D117): asset class us_equity, exchange NYSE, NASDAQ or AMEX, plain tickers (1 to 5 capital
  letters), active and inactive, one line per symbol. Each asset is counted once, at the first filter that
  drops it, in the order asset_class, exchange, plain_ticker, duplicate.
- A reused ticker (two rows, one symbol) keeps the active row, else the inactive one; the rule text says so, so
  the file does not depend on the order of Alpaca's list.
- Drawn once: a second universe file, of any date, is refused. A file's sha256 covers every other field and
  is checked on load.
- The delisted check asks one daily and one 5-minute bar, SIP, split-adjusted, in the year before the name's
  delisting year (all before 2024-12-03). An error is recorded by type only.
- The output folder is results/intraday/ and nothing else.
"""
import hashlib
import json
import os
import re
from datetime import date
from pathlib import Path

from engine import holdout
from engine.intraday import intake

EXCHANGES = ("AMEX", "NASDAQ", "NYSE")
ASSET_CLASS = "us_equity"
FILTERS = ("asset_class", "exchange", "plain_ticker", "duplicate")
FOLDER = ("results", "intraday")
_PLAIN = re.compile(r"[A-Z]{1,5}")        # used with fullmatch: "AAPL\n" is not plain
REPO_ROOT = Path(__file__).resolve().parent.parent.parent

RULE = {"source": "Alpaca asset list, read-only", "asset_class": ASSET_CLASS, "exchanges": list(EXCHANGES),
        "status": "active and inactive", "tickers": "plain: 1 to 5 capital letters, no dot, dash or digit",
        "one_line_per_symbol": True,
        "duplicate_rule": "a ticker listed twice keeps one line: the active row when either is active, else "
                          "the inactive one; the other row is counted as a duplicate, whatever the order of the list",
        "filters_in_order": list(FILTERS), "drawn": "once, then frozen"}

# Same words as the experiment entry (docs/experiments/intraday-orb-test-2026-12-08.md); a test compares them.
BIAS_STATEMENT = (
    "Survivorship bias that remains: names Alpaca never recorded, or recorded with no bars, are missing from "
    "this list, and many such names fell hard before they left. A long-only rule never meets them, so its "
    "result is probably too high (direction: too high; size not known; confidence 55 on the direction). A "
    "reused or renamed ticker may join two histories (direction not known), and some ETFs remain (direction "
    "not known).")

# Five names delisted between 2016 and 2024. The year is when the listing ended, as far as known; the check
# asks for bars in the year before it. A reused ticker could make a name look listed: the record says what
# Alpaca answered, nothing more.
DELISTED = (
    {"symbol": "SHLD", "name": "Sears Holdings", "delisted_year": 2018},
    {"symbol": "JCP", "name": "J. C. Penney", "delisted_year": 2020},
    {"symbol": "TWTR", "name": "Twitter", "delisted_year": 2022},
    {"symbol": "SIVB", "name": "SVB Financial Group", "delisted_year": 2023},
    {"symbol": "BBBY", "name": "Bed Bath & Beyond", "delisted_year": 2023},
)


class UniverseError(ValueError):
    """A list that cannot be read, a second draw, a path outside the folder, or a file whose hash fails."""


def _alpaca_assets_request():  # pragma: no cover - needs alpaca-py
    from alpaca.trading.enums import AssetClass
    from alpaca.trading.requests import GetAssetsRequest
    return GetAssetsRequest(asset_class=AssetClass.US_EQUITY)      # no status given: active and inactive


def _alpaca_trading_client(env):  # pragma: no cover - needs alpaca-py
    from alpaca.trading.client import TradingClient
    from engine import envkeys
    key, secret = envkeys.resolve(env)
    return TradingClient(key, secret, paper=True)                  # read-only use: the asset list only


def fetch_assets(client, request_builder=None):
    """The one account-side call: the asset list, read-only. Any other client method is never touched."""
    build = request_builder or _alpaca_assets_request
    return list(client.get_all_assets(build()))


def _text(v):
    v = getattr(v, "value", v)
    return v if isinstance(v, str) else None


def _read(a):
    try:
        sym, exch, status, cls = _text(a.symbol), _text(a.exchange), _text(a.status), _text(a.asset_class)
    except AttributeError:
        raise UniverseError("an asset has no symbol, exchange, status or asset_class")
    if sym is None or status is None or cls is None or exch is None:
        raise UniverseError("an asset has an unreadable symbol, exchange, status or asset_class")
    return sym, exch.upper(), status.lower(), cls.lower()


def _hash(body):
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def _row_key(r):
    """The one order of rows for a ticker listed more than once: active first, then exchange, then class."""
    return (r[0], r[2] != "active", r[1], r[3])


def _in_rule(r):
    return r[3] == ASSET_CLASS and r[1] in EXCHANGES and bool(_PLAIN.fullmatch(r[0]))


def build_universe(assets, drawn, delisted=None):
    """Apply the rule to a list of assets. Order of the list does not matter; the record is deterministic.
    A ticker that passes the filters twice keeps the active row (else the inactive one): rows are sorted by
    symbol, then active first, so the first row of a symbol is the one kept."""
    rows = sorted((_read(a) for a in assets), key=_row_key)
    if not rows:
        raise UniverseError("the asset list is empty")
    dropped = {f: 0 for f in FILTERS}
    kept = {}
    for sym, exch, status, cls in rows:
        if cls != ASSET_CLASS:
            dropped["asset_class"] += 1
        elif exch not in EXCHANGES:
            dropped["exchange"] += 1
        elif not _PLAIN.fullmatch(sym):
            dropped["plain_ticker"] += 1
        elif sym in kept:
            dropped["duplicate"] += 1
        else:
            kept[sym] = status
    active = sum(1 for s in kept.values() if s == "active")
    body = {"decision": "D117", "rule": RULE, "date_drawn": drawn.isoformat(),
            "counts": {"listed": len(rows), "dropped": dropped, "kept": len(kept), "kept_active": active,
                       "kept_inactive": len(kept) - active},
            "symbols": sorted(kept), "bias": BIAS_STATEMENT,
            "delisted_check": delisted if delisted is not None else {"status": "not run"}}
    return {**body, "sha256": _hash(body)}


def _one_bar(bars_client, build, symbol, timeframe, year):
    start, end = date(year, 1, 1), date(year, 12, 31)
    assert end <= holdout.TUNING_END
    try:
        got = intake._bars_of(bars_client, build(symbol, start, end, timeframe, intake.DEFAULT_FEED,
                                                  intake.ADJUSTMENT, 1), symbol)
    except Exception as e:                 # the type only: a provider message may echo request details
        return False, type(e).__name__
    return bool(got), None


def check_delisted(assets, bars_client, request_builder=None):
    """For each name of DELISTED: is it in Alpaca's asset list (any class or exchange), and are bars served."""
    build = request_builder or intake._alpaca_request
    by_symbol = {}
    # the row build_universe keeps: a row inside the rule first, then _row_key; so list order never matters
    for r in sorted((_read(a) for a in assets), key=lambda r: (not _in_rule(r), _row_key(r))):
        by_symbol.setdefault(r[0], (r[1], r[2], r[3]))
    names = []
    for d in DELISTED:
        sym = d["symbol"]
        listed = sym in by_symbol
        exch, status, cls = by_symbol.get(sym, (None, None, None))
        in_rule = listed and cls == ASSET_CLASS and exch in EXCHANGES
        daily, err1 = _one_bar(bars_client, build, sym, "1Day", d["delisted_year"] - 1)
        five, err2 = _one_bar(bars_client, build, sym, "5Min", d["delisted_year"] - 1)
        rec = {**d, "bars_year": d["delisted_year"] - 1, "listed": listed, "status": status, "exchange": exch,
               "in_universe": bool(in_rule), "bars_1day": daily, "bars_5min": five}
        if err1 or err2:
            rec["error_type"] = err1 or err2
        names.append(rec)
    return {"status": "run", "feed": intake.DEFAULT_FEED, "adjustment": intake.ADJUSTMENT, "names": names,
            "listed_count": sum(n["listed"] for n in names),
            "bars_served_count": sum(n["bars_1day"] and n["bars_5min"] for n in names)}


def folder_of(root):
    return Path(root).joinpath(*FOLDER)


CRYPTO_PREFIX = "universe-crypto-"                # the crypto test's own file (spec 36, 36.3) shares this folder and glob


def stock_files(folder):
    """The stock universe files of `folder`: `universe-*.json`, not the crypto test's `universe-crypto-*.json`."""
    folder = Path(folder)
    return sorted(p for p in folder.glob("universe-*.json") if not p.name.startswith(CRYPTO_PREFIX)) if folder.exists() else []


def check_draw(root=None, out_dir=None):
    """Raise UniverseError for a folder outside results/intraday/ or a universe file already there. Pure: no
    key, no client. The command runs this first, so a refusal never reads a key or builds a client."""
    root = REPO_ROOT if root is None else root
    folder = folder_of(root)
    if out_dir is not None and Path(os.path.realpath(out_dir)) != Path(os.path.realpath(folder)):
        raise UniverseError(f"the output folder must be {folder} (results/intraday/)")
    existing = stock_files(folder)
    if existing:
        raise UniverseError(f"{existing[0]} already exists: the universe is drawn once and never redrawn")
    return folder


def write_universe(u, root=None, out_dir=None):
    """Write universe-<date>.json once. Refuses when any universe file is there and a folder outside results/intraday."""
    folder = check_draw(root, out_dir)
    path = folder / f"universe-{u['date_drawn']}.json"
    folder.mkdir(parents=True, exist_ok=True)
    tmp = folder / f".{path.name}.tmp{os.getpid()}"
    try:
        tmp.write_text(json.dumps(u, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()
    return path


def verify_file(path):
    """Read a universe file back; fail closed when its hash does not match its content."""
    try:
        u = json.loads(Path(path).read_text(encoding="utf-8"))
        body = {k: v for k, v in u.items() if k != "sha256"}
        ok = u.get("sha256") == _hash(body)
    except (OSError, ValueError, AttributeError):
        raise UniverseError(f"{path}: cannot be read as a universe file")
    if not ok:
        raise UniverseError(f"{path}: the hash does not match the content")
    return u

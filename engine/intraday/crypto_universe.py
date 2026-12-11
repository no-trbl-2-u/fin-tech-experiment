"""The crypto universe: Alpaca's asset list, drawn once and frozen (spec 36, chunk 36.3, A3; D?cdt-universe).

build_universe(assets, drawn, delisted=None) -> the universe record (rule, counts dropped by each filter, the
stablecoins dropped and counted, date drawn, symbols, inactive symbols, the bias, sha256). fetch_assets(client) is
the one account-side call: a read-only asset list through an injected client. check_delisted(assets, bars_client)
asks, for each inactive coin, whether Alpaca serves its bars. write_universe / verify_file store and re-read
results/intraday/universe-crypto-<date>.json. The pattern is engine/intraday/universe.py (the stock list).

Rules:
- The only client method called is get_all_assets (and, for the delisted check, get_crypto_bars on a separate
  data client). Nothing here imports or calls an order path.
- The rule: asset class crypto, symbol `<COIN>/USD`, active and inactive, one line per symbol. A pair quoted in
  another coin (BTC/USDT, ETH/BTC) is out: the owner asked for coins priced in US dollars. Stablecoins (USDT, USDC,
  DAI, TUSD, PYUSD, USDG) are dropped as untradable ranges, each counted by name. Each asset is counted once, at the
  first filter that drops it, in the order asset_class, not_coin_usd, stablecoin, duplicate.
- A symbol listed twice keeps the active row, else the inactive one, whatever the order of the list.
- Drawn once: a second universe-crypto file, of any date, is refused. A file's sha256 covers every other field and
  is checked on load.
- The delisted check asks one daily and one 5-minute request (limit 1, from 2020-01-01 to 2024-12-02) for each
  inactive coin of the list. An error is recorded by type only.
- The output folder is results/intraday/ and nothing else.
"""
import json
import os
import re
from datetime import date
from pathlib import Path

from engine import holdout
from engine.intraday import crypto_intake as intake
from engine.intraday import universe as stock_universe
from engine.intraday.universe import UniverseError

ASSET_CLASS = "crypto"
QUOTE = "USD"
STABLECOINS = ("DAI", "PYUSD", "TUSD", "USDC", "USDG", "USDT")
FILTERS = ("asset_class", "not_coin_usd", "stablecoin", "duplicate")
PREFIX = "universe-crypto-"
_PAIR = re.compile(r"([A-Z0-9]{1,10})/([A-Z0-9]{1,10})")      # used with fullmatch
REPO_ROOT = Path(__file__).resolve().parent.parent.parent

RULE = {"source": "Alpaca asset list, read-only", "asset_class": ASSET_CLASS, "pair": f"<COIN>/{QUOTE}",
        "status": "active and inactive", "stablecoins_dropped": list(STABLECOINS),
        "other_quote_dropped": "a pair quoted in another coin (BTC/USDT, ETH/BTC) is out",
        "one_line_per_symbol": True,
        "duplicate_rule": "a symbol listed twice keeps one line: the active row when either is active, else "
                          "the inactive one; the other row is counted as a duplicate, whatever the order of the list",
        "filters_in_order": list(FILTERS), "drawn": "once, then frozen"}

# Same words as the experiment entry I-0002 (docs/experiments/intraday-crypto-test-*.md); a test compares them.
BIAS_STATEMENT = (
    "Survivorship bias that remains: coins Alpaca never listed, or listed and delisted before it recorded them, "
    "are absent, and many small coins fell to near zero before they went. A long-only rule never meets them, so "
    "the result is probably too high (direction: too high; size unknown; confidence 60 on the direction). A coin "
    "Alpaca listed late joins the test only from its first bar, so the list is also tilted toward coins that "
    "survived to be listed (same direction). A reused or renamed symbol may join two histories (direction unknown).")


def _alpaca_assets_request():  # pragma: no cover - needs alpaca-py
    from alpaca.trading.enums import AssetClass
    from alpaca.trading.requests import GetAssetsRequest
    return GetAssetsRequest(asset_class=AssetClass.CRYPTO)         # no status given: active and inactive


def fetch_assets(client, request_builder=None):
    """The one account-side call: the asset list, read-only. Any other client method is never touched."""
    build = request_builder or _alpaca_assets_request
    return list(client.get_all_assets(build()))


def _classify(assets):
    """(rows kept as {symbol: status}, dropped counts, stablecoins dropped by name). Order of `assets` is irrelevant."""
    rows = sorted((stock_universe._read(a) for a in assets), key=stock_universe._row_key)
    if not rows:
        raise UniverseError("the asset list is empty")
    dropped = {f: 0 for f in FILTERS}
    stable = {}
    kept = {}
    for sym, _exch, status, cls in rows:
        m = _PAIR.fullmatch(sym)
        if cls != ASSET_CLASS:
            dropped["asset_class"] += 1
        elif not m or m.group(2) != QUOTE:
            dropped["not_coin_usd"] += 1
        elif m.group(1) in STABLECOINS:
            dropped["stablecoin"] += 1
            stable[m.group(1)] = stable.get(m.group(1), 0) + 1
        elif sym in kept:
            dropped["duplicate"] += 1
        else:
            kept[sym] = status
    return kept, dropped, dict(sorted(stable.items())), len(rows)


def build_universe(assets, drawn, delisted=None):
    """Apply the rule to a list of assets. The record is deterministic and carries its own sha256."""
    kept, dropped, stable, listed = _classify(assets)
    inactive = sorted(s for s, st in kept.items() if st != "active")
    body = {"decision": "D?cdt-universe", "rule": RULE, "date_drawn": drawn.isoformat(),
            "counts": {"listed": listed, "dropped": dropped, "stablecoins_dropped": stable, "kept": len(kept),
                       "kept_active": len(kept) - len(inactive), "kept_inactive": len(inactive)},
            "symbols": sorted(kept), "inactive_symbols": inactive, "bias": BIAS_STATEMENT,
            "delisted_check": delisted if delisted is not None else {"status": "not run"}}
    return {**body, "sha256": stock_universe._hash(body)}


def _one_bar(bars_client, build, symbol, timeframe):
    assert intake.CUTOFF <= holdout.TUNING_END
    try:
        got = intake._bars_of(bars_client, build(symbol, intake.HISTORY_START, intake.CUTOFF, timeframe, 1), symbol)
    except Exception as e:                 # the type only: a provider message may echo request details
        return False, type(e).__name__
    return bool(got), None


def check_delisted(assets, bars_client, request_builder=None):
    """For each inactive coin of the list: one daily and one 5-minute request; are bars served?"""
    build = request_builder or intake._alpaca_request
    kept, _dropped, _stable, _listed = _classify(assets)
    names = []
    for sym in sorted(s for s, st in kept.items() if st != "active"):
        daily, err1 = _one_bar(bars_client, build, sym, "1Day")
        five, err2 = _one_bar(bars_client, build, sym, "5Min")
        rec = {"symbol": sym, "bars_1day": daily, "bars_5min": five}
        if err1 or err2:
            rec["error_type"] = err1 or err2
        names.append(rec)
    return {"status": "run", "window": f"{intake.HISTORY_START}..{intake.CUTOFF}", "names": names,
            "inactive_count": len(names), "served_1day": sum(n["bars_1day"] for n in names),
            "served_5min": sum(n["bars_5min"] for n in names),
            "served_both": sum(n["bars_1day"] and n["bars_5min"] for n in names)}


def folder_of(root):
    return stock_universe.folder_of(root)


def check_draw(root=None, out_dir=None):
    """Raise UniverseError for a folder outside results/intraday/ or a crypto universe file already there. Pure:
    no key, no client."""
    root = REPO_ROOT if root is None else root
    folder = folder_of(root)
    if out_dir is not None and Path(os.path.realpath(out_dir)) != Path(os.path.realpath(folder)):
        raise UniverseError(f"the output folder must be {folder} (results/intraday/)")
    existing = sorted(folder.glob(f"{PREFIX}*.json")) if folder.exists() else []
    if existing:
        raise UniverseError(f"{existing[0]} already exists: the universe is drawn once and never redrawn")
    return folder


def write_universe(u, root=None, out_dir=None):
    """Write universe-crypto-<date>.json once. Refuses when any is there and a folder outside results/intraday."""
    folder = check_draw(root, out_dir)
    path = folder / f"{PREFIX}{u['date_drawn']}.json"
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
    return stock_universe.verify_file(path)

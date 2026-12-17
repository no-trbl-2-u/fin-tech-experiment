"""Fetch unadjusted (raw) daily bars of SPY, QQQ and IWM, 2016-01-04 to 2024-12-02 (plan 44.1).

  python scripts/fetch_raw_daily.py [--out data/options/raw]

Read-only market data; no orders. Keys come from the environment only (engine.envkeys), never printed or written.
Alpaca stock data, SIP feed (IEX starts too late for 2016), adjustment=raw: a strike is a real price, so the
underlying must be unadjusted (engine.options.require_unadjusted).

The holdout (ADR-0039): the end date is engine.holdout.TUNING_END. No request reaches past it, and a returned bar
dated after it stops the run (non-zero exit) before anything is written.

Splits: Alpaca's corporate actions for the three symbols over the window are read in the same run. A split in the
window stops the run and writes nothing (nothing is adjusted here). Otherwise the meta records that none was found,
with the source and the date it was read.

Writes into --out: spy_daily.csv, qqq_daily.csv, iwm_daily.csv (the engine.fetch shape), each with its sibling
<name>.meta.json (adjustment: raw, so engine.data.check_one_adjustment can tell them from adjusted files), and one
meta.json for the set.
"""
import argparse
import json
import os
import sys
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import envkeys  # noqa: E402
from engine.fetch import FetchError, fetch_daily_bars_report, write_bars  # noqa: E402
from engine.holdout import TUNING_END  # noqa: E402

SYMBOLS = ("SPY", "QQQ", "IWM")
START = date(2016, 1, 4)
FEED = "sip"
ADJUSTMENT = "raw"
DEFAULT_OUT = ROOT / "data" / "options" / "raw"
SPLIT_TYPES = ("forward_split", "reverse_split", "unit_split")
BARS_SOURCE = "alpaca-py StockHistoricalDataClient.get_stock_bars (SIP, adjustment=raw), 1Day"
SPLITS_SOURCE = "alpaca-py CorporateActionsClient.get_corporate_actions (forward_split, reverse_split, unit_split)"


def csv_name(symbol):
    return f"{symbol.lower()}_daily.csv"


def _clients(env):  # pragma: no cover - needs alpaca-py and keys
    key, secret = envkeys.resolve(env)
    if not key or not secret:
        raise FetchError(envkeys.MISSING)
    from alpaca.data.historical import StockHistoricalDataClient
    from alpaca.data.historical.corporate_actions import CorporateActionsClient
    return StockHistoricalDataClient(key, secret), CorporateActionsClient(key, secret)


def _split_request(symbols, start, end):  # pragma: no cover - needs alpaca-py
    from alpaca.data.requests import CorporateActionsRequest
    return CorporateActionsRequest(symbols=list(symbols), start=start, end=end, types=list(SPLIT_TYPES))


def find_splits(corp_client, symbols, start, end, request_builder=None):
    """Every split Alpaca lists for `symbols` in [start, end], as [(type, symbol, ex_date text)]. Never asks past
    TUNING_END. A failure names its type only."""
    if end > TUNING_END:
        raise FetchError(f"end {end} is after {TUNING_END} (the holdout)")
    build = request_builder or _split_request
    try:
        res = corp_client.get_corporate_actions(build(symbols, start, end))
        data = res.data if hasattr(res, "data") else res
        found = []
        for kind, items in dict(data).items():
            if "split" not in str(kind):
                continue
            for a in items:
                found.append((str(kind), str(a.symbol), str(getattr(a, "ex_date", None) or getattr(a, "process_date", ""))))
    except FetchError:
        raise
    except Exception as e:      # name the type only: messages may echo request details
        raise FetchError(f"corporate actions fetch failed: {type(e).__name__}")
    return sorted(found)


def run_fetch(out, stock_client, corp_client, stock_request=None, split_request=None, now=None):
    """Fetch the three symbols (raw, SIP), check the date rule and the splits, then write. Returns the meta."""
    out = Path(out)
    if (out / "meta.json").exists():
        raise FetchError(f"{out / 'meta.json'} already exists; refusing to overwrite")
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    got = {}
    for sym in SYMBOLS:
        res = fetch_daily_bars_report(sym, START, TUNING_END, client=stock_client, feed=FEED,
                                      adjustment=ADJUSTMENT, request_builder=stock_request, now=now)
        late = [d for d in res.outside if d > TUNING_END] + [r.date for r in res.rows if r.date > TUNING_END]
        if late:
            raise FetchError(f"{sym}: a bar dated {min(late)} is after {TUNING_END} (the holdout); nothing written")
        got[sym] = res
    splits = find_splits(corp_client, SYMBOLS, START, TUNING_END, split_request)
    if splits:
        raise FetchError("split(s) in the window, nothing written or adjusted: "
                         + "; ".join(f"{s} {k} {d}" for k, s, d in splits))
    out.mkdir(parents=True, exist_ok=True)       # write only after every check passed
    stamp = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    meta = {"source": BARS_SOURCE, "feed": FEED, "adjustment": ADJUSTMENT, "fetched_at_utc": stamp,
            "last_allowed_date": TUNING_END.isoformat(),
            "splits": {"in_window": False, "found": [], "window": [START.isoformat(), TUNING_END.isoformat()],
                       "source": SPLITS_SOURCE, "read_at_utc": stamp},
            "symbols": {}}
    for sym, res in got.items():
        write_bars(res.rows, out / csv_name(sym), sym, FEED, ADJUSTMENT, now=now, report=res)
        meta["symbols"][sym] = {"file": csv_name(sym), "rows": len(res.rows),
                                "first_date": res.rows[0].date.isoformat(), "last_date": res.rows[-1].date.isoformat(),
                                "feed": FEED, "adjustment": ADJUSTMENT, "source": BARS_SOURCE,
                                "fetched_at_utc": stamp, "last_allowed_date": TUNING_END.isoformat()}
    with open(out / "meta.json", "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)
        f.write("\n")
    return meta


def main(argv=None, stock_client=None, corp_client=None, stock_request=None, split_request=None, env=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    a = ap.parse_args(argv)
    try:
        if stock_client is None or corp_client is None:
            stock_client, corp_client = _clients(os.environ if env is None else env)
        meta = run_fetch(a.out, stock_client, corp_client, stock_request, split_request)
        print(f"wrote {', '.join(f'{s} {m['rows']} rows' for s, m in meta['symbols'].items())} to {a.out}")
        return 0
    except (FetchError, OSError, ValueError) as e:
        print(f"refused: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

"""Fetch daily bars of a fixed set of SPY option contracts and check the option model against them (plan 05.5).

  python scripts/fetch_option_bars.py --fetch [--out data/options]
  python scripts/fetch_option_bars.py --compare [--out data/options] [--rate data/long/rf_daily.csv] [--json FILE]

Read-only market data; no orders. Keys come from the environment only (engine.envkeys: APCA_API_KEY_ID /
APCA_API_SECRET_KEY, else ALPACA_API_KEY / ALPACA_API_SECRET). This script never reads .env. Keys are never
printed or written.

The fixed set (docs/specs/options-fill.md, "The quote check"): for each monthly expiry (third Friday) from
February to November 2024, the SPY call and put whose strike is the whole dollar nearest SPY's unadjusted close
45 days before expiry. Each contract's window is 60 to 30 days before its expiry: near the money, 30 to 60 days to
run. Alpaca's historical option data starts February 2024, from the free plan.

The holdout (ADR-0039): no request reaches past 2024-12-02, and a returned bar dated after it stops the run
before anything is written.

--fetch writes into --out: spy_raw_daily.csv (+ .meta.json, unadjusted, IEX), one <OCC symbol>.csv per contract
and meta.json (the contract list, windows, source, fetch time, row counts).
--compare reads them back, prices each contract on each day with engine.options at SPY's close that day
(volatility from the closes before it), and reports the gap (bar close - model) / model against the half spread.
The free plan has daily option bars; the check uses the bar close, not a quote.
"""
import argparse
import csv
import json
import os
import statistics
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import envkeys  # noqa: E402
from engine import options as opt  # noqa: E402
from engine.data import COLUMNS, DataError, load_rate_csv  # noqa: E402
from engine.fetch import FetchError, Row, _to_date, fetch_daily_bars, read_csv_rows, validate_rows, write_bars  # noqa: E402
from engine.holdout import TUNING_END  # noqa: E402

ROOT_SYMBOL = "SPY"
EXPIRY_MONTHS = tuple((2024, m) for m in range(2, 12))     # February to November 2024
PICK_DAYS = 45                    # the strike is set from SPY's close this many days before expiry
WINDOW = (60, 30)                 # days before expiry: first and last day of each contract's window
SPY_START = date(2023, 10, 2)     # 21+ sessions before the first window (2023-12-18): a 20-day volatility
DEFAULT_OUT = ROOT / "data" / "options"


def third_friday(year, month):
    d = date(year, month, 1)
    return d + timedelta(days=(4 - d.weekday()) % 7 + 14)


def occ_symbol(root, expiry, right, strike):
    return f"{root}{expiry:%y%m%d}{right}{round(strike * 1000):08d}"


def expiries():
    return [third_friday(y, m) for y, m in EXPIRY_MONTHS]


def window(expiry):
    return expiry - timedelta(days=WINDOW[0]), min(expiry - timedelta(days=WINDOW[1]), TUNING_END)


def pick_contracts(spy_closes, exps=None):
    """[(symbol, expiry, start, end)]: a call and a put per expiry, strike the whole dollar nearest SPY's
    unadjusted close on or before PICK_DAYS days before expiry."""
    out = []
    for e in exps or expiries():
        known = [d for d in spy_closes if d <= e - timedelta(days=PICK_DAYS)]
        if not known:
            raise FetchError(f"no SPY close on or before {e - timedelta(days=PICK_DAYS)}")
        k = float(round(spy_closes[max(known)]))
        s, t = window(e)
        for right in ("C", "P"):
            out.append((occ_symbol(ROOT_SYMBOL, e, right, k), e, s, t))
    return out


def refuse_after_cut(rows, what):
    late = [r.date for r in rows if r.date > TUNING_END]
    if late:
        raise FetchError(f"{what}: a bar dated {late[0]} is after {TUNING_END} (the holdout); nothing written")
    return rows


def _option_request(symbol, start, end):  # pragma: no cover - needs alpaca-py
    from alpaca.data.requests import OptionBarsRequest
    from alpaca.data.timeframe import TimeFrame
    return OptionBarsRequest(symbol_or_symbols=symbol, timeframe=TimeFrame.Day,
                             start=datetime.combine(start, datetime.min.time(), tzinfo=timezone.utc),
                             end=datetime.combine(end, datetime.max.time(), tzinfo=timezone.utc))


def _clients(env):  # pragma: no cover - needs alpaca-py and keys
    key, secret = envkeys.resolve(env)
    if not key or not secret:
        raise FetchError(envkeys.MISSING)
    from alpaca.data.historical import OptionHistoricalDataClient, StockHistoricalDataClient
    return StockHistoricalDataClient(key, secret), OptionHistoricalDataClient(key, secret)


def fetch_option_rows(client, symbol, start, end, request_builder=None):
    """Validated daily Rows of one contract in [start, end]. An empty answer is an empty list (a contract may
    not have traded); any failure names its type only."""
    if end > TUNING_END:
        raise FetchError(f"end {end} is after {TUNING_END} (the holdout)")
    build = request_builder or _option_request
    try:
        res = client.get_option_bars(build(symbol, start, end))
        series = res.data.get(symbol, []) if hasattr(res, "data") else res.get(symbol, [])
        rows = [Row(_to_date(b.timestamp), float(b.open), float(b.high), float(b.low), float(b.close),
                    float(b.volume)) for b in series]
    except FetchError:
        raise
    except Exception as e:      # name the type only: messages may echo request details
        raise FetchError(f"option fetch failed for {symbol}: {type(e).__name__}")
    rows.sort(key=lambda r: r.date)
    return refuse_after_cut(validate_rows(rows), symbol)


def _write_rows(rows, path):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(COLUMNS)
        for r in rows:
            w.writerow([r.date.isoformat(), f"{r.open:.10g}", f"{r.high:.10g}", f"{r.low:.10g}",
                        f"{r.close:.10g}", f"{r.volume:.10g}"])


def run_fetch(out, stock_client, option_client, stock_request=None, option_request=None, now=None):
    """Fetch SPY (unadjusted) and every contract, check all of it, then write. Returns the meta mapping."""
    out = Path(out)
    if (out / "meta.json").exists():
        raise FetchError(f"{out / 'meta.json'} already exists; refusing to overwrite")
    spy = refuse_after_cut(fetch_daily_bars(ROOT_SYMBOL, SPY_START, TUNING_END, client=stock_client, feed="iex",
                                            adjustment="raw", request_builder=stock_request), ROOT_SYMBOL)
    contracts = pick_contracts({r.date: r.close for r in spy})
    got = {sym: fetch_option_rows(option_client, sym, s, e, option_request) for sym, _, s, e in contracts}
    out.mkdir(parents=True, exist_ok=True)       # write only after every fetch passed
    write_bars(spy, out / "spy_raw_daily.csv", ROOT_SYMBOL, "iex", "raw", now=now)
    for sym, rows in got.items():
        _write_rows(rows, out / f"{sym}.csv")
    now = now or datetime.now(timezone.utc)
    meta = {"source": "alpaca-py OptionHistoricalDataClient.get_option_bars (free plan), 1Day",
            "underlying": "spy_raw_daily.csv (StockHistoricalDataClient, IEX, unadjusted)",
            "fetched_at_utc": now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "last_allowed_date": TUNING_END.isoformat(),
            "rule": f"strike = whole dollar nearest SPY's close {PICK_DAYS} days before expiry; window "
                    f"{WINDOW[0]} to {WINDOW[1]} days before expiry",
            "contracts": [{"symbol": sym, "expiry": e.isoformat(), "start": s.isoformat(), "end": t.isoformat(),
                           "rows": len(got[sym])} for sym, e, s, t in contracts]}
    with open(out / "meta.json", "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)
        f.write("\n")
    return meta


def _quantile(xs, q):
    xs = sorted(xs)
    i = (len(xs) - 1) * q
    lo, hi = int(i), min(int(i) + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (i - lo)


def compare(out, half_spread, window_days=20, rate=None):
    """Model against bar close for every contract day in the fetched set. `rate`: {date: simple daily rate}
    or None (0). Returns a summary mapping; gaps are (bar close - model) / model."""
    out = Path(out)
    meta = json.loads((out / "meta.json").read_text(encoding="utf-8"))
    spy = {d: v[3] for d, v in read_csv_rows(out / "spy_raw_daily.csv").items() if d <= TUNING_END}
    days = sorted(spy)
    per, gaps = [], []
    for c in meta["contracts"]:
        con = opt.parse_occ(c["symbol"])
        rows = read_csv_rows(out / f"{c['symbol']}.csv")
        cg = []
        for d, v in sorted(rows.items()):
            if d > TUNING_END or d not in spy:
                continue
            hist = [spy[x] for x in days if x < d]
            r = 0.0
            if rate:
                known = [x for x in rate if x <= d]
                r = opt.annual_rate(rate[max(known)]) if known else 0.0
            try:
                m = opt.model_price(con, spy[d], d, hist, r, window_days)
            except opt.OptionsError:
                continue
            if m > 0:
                cg.append((v[3] - m) / m)
        if cg:
            per.append({"symbol": c["symbol"], "days": len(cg), "median_gap": statistics.median(cg)})
            gaps += cg
    if not gaps:
        return {"days": 0, "contracts": per}
    return {"days": len(gaps), "contracts": per, "median_gap": statistics.median(gaps),
            "p25_gap": _quantile(gaps, 0.25), "p75_gap": _quantile(gaps, 0.75),
            "median_abs_gap": statistics.median(abs(g) for g in gaps),
            "share_within_half_spread": sum(abs(g) <= half_spread for g in gaps) / len(gaps),
            "half_spread": half_spread, "compared_with": "daily bar close (no historical quotes used)"}


def main(argv=None, stock_client=None, option_client=None, stock_request=None, option_request=None,
         env=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--fetch", action="store_true")
    g.add_argument("--compare", action="store_true")
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--rate", default=None, help="a date,rf file (data/long/rf_daily.csv); default rate 0")
    ap.add_argument("--options-config", default=str(ROOT / "config" / "options.yaml"))
    ap.add_argument("--json", default=None, help="also write the comparison summary here")
    a = ap.parse_args(argv)
    try:
        if a.fetch:
            if stock_client is None or option_client is None:
                stock_client, option_client = _clients(os.environ if env is None else env)
            meta = run_fetch(a.out, stock_client, option_client, stock_request, option_request)
            print(f"wrote {len(meta['contracts'])} contracts and SPY to {a.out}")
            return 0
        cfg = opt.load_options_config(a.options_config)
        rate = load_rate_csv(a.rate) if a.rate else None
        res = compare(a.out, cfg["half_spread"], cfg["vol_window_days"], rate)
        text = json.dumps(res, indent=2)
        print(text)
        if a.json:
            Path(a.json).write_text(text + "\n", encoding="utf-8")
        return 0
    except (FetchError, DataError, opt.OptionsError, OSError, ValueError, KeyError) as e:
        print(f"refused: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

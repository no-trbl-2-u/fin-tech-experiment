"""The cost sample from live two-leg quotes (plan 44.6, acceptance A6). Read-only: quotes only, no order call.

  python scripts/spread_cost_sample.py --read [--out results/spreadtest/cost-sample]
  python scripts/spread_cost_sample.py --summarise [--out results/spreadtest/cost-sample]

--read, in market hours only, reads both legs of a fixed set of spreads on SPY, QQQ and IWM in one option quote
request a symbol list (feed "indicative", engine.spreadtrade.quotes) and writes one reading file,
reading-<YYYYMMDD>-<HHMMSS>.json (New York date and time of the read), under --out. It refuses, and writes nothing,
when the market is closed (weekday and config/options_spread.yaml session window, New York time) or when any
quote read is older than that config's max_quote_age_s.

--summarise reads every reading file and prints the two numbers for config/options.yaml's `spread` block:
  leg_half_width_usd   the median, over every leg of every reading, of half the quoted width (ask - bid), dollars
  leg_half_width_frac  the median of that half-width over the leg's mid
It refuses unless the readings span at least 3 different New York market days. It does not write
config/options.yaml: the owner-reviewed entry fixes the numbers (plan 44.6, 44.8).

The fixed set (written here, so a later reading repeats it). For each ETF, with S the underlying's latest quote mid:
  expiry   the Friday whose distance from the reading date is nearest 30 calendar days, within 21 to 42 days
           (the rule's expiry, plan 44 item 7); the first such Friday if two tie
  atm      the $1 strike nearest S
  far      the $1 strike nearest S x (1 -/+ 0.025): about delta 0.30 for a 30 day option (a written constant,
           not a model output: one move of 0.52 x sigma x sqrt(30/365) at sigma 18%)
  widths   $1, $2 and $5
  debit call   long atm call, short atm + w call        debit put   long atm put, short atm - w put
  credit put   short far put, long far - w put          credit call short far call, long far + w call
That is 12 spreads an ETF, 48 legs at most a reading (fewer distinct symbols: the atm legs are shared).

Keys come from the environment only (engine.envkeys), never read from a file here, never printed or written.
The reading holds quotes and contract symbols only. No bars are fetched, no past date is loaded.
"""
import argparse
import json
import os
import statistics
import sys
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import envkeys  # noqa: E402
from engine.spreadtrade import config as sc  # noqa: E402
from engine.spreadtrade import quotes as qt  # noqa: E402

NY = ZoneInfo("America/New_York")
ETFS = ("SPY", "QQQ", "IWM")
WIDTHS = (1, 2, 5)
TARGET_DAYS, MIN_DAYS, MAX_DAYS = 30, 21, 42
FAR_FRAC = Decimal("0.025")
MIN_DAYS_OF_READINGS = 3
DEFAULT_OUT = ROOT / "results" / "spreadtest" / "cost-sample"
SCHEMA = 1


class SampleError(Exception):
    """The reading or the summary is refused."""


def market_open(now, cfg):
    """True on a weekday with New York time inside the config's session window. Holidays are caught by the
    quote age check (a closed market's quotes are old)."""
    t = now.astimezone(NY)
    return t.weekday() < 5 and cfg.in_session(t.time())


def pick_expiry(today):
    """The Friday nearest 30 days after `today`, 21 to 42 days out; None when no Friday lies in that range."""
    fridays = [today + timedelta(days=d) for d in range(MIN_DAYS, MAX_DAYS + 1)
               if (today + timedelta(days=d)).weekday() == 4]
    return min(fridays, key=lambda f: (abs((f - today).days - TARGET_DAYS), f)) if fridays else None


def occ(root, expiry, right, strike):
    return f"{root}{expiry:%y%m%d}{right}{int(strike) * 1000:08d}"


def _round_strike(x):
    return int(Decimal(x).quantize(Decimal(1), rounding="ROUND_HALF_UP"))


def spread_set(etf, price, expiry):
    """The fixed spreads of one ETF: a list of dicts {id, etf, kind, right, long, short, width, long_strike,
    short_strike}. `long` is the bought leg's symbol and `short` the sold leg's, as engine.spreadtrade.quotes
    wants them."""
    price = Decimal(str(price))
    atm = _round_strike(price)
    far_put, far_call = _round_strike(price * (1 - FAR_FRAC)), _round_strike(price * (1 + FAR_FRAC))
    out = []
    for w in WIDTHS:
        rows = (("debit", "C", atm, atm + w), ("debit", "P", atm, atm - w),
                ("credit", "P", far_put - w, far_put), ("credit", "C", far_call + w, far_call))
        for kind, right, ls, ss in rows:
            out.append({"id": f"{etf}-{kind}-{right}-{ls}-{ss}", "etf": etf, "kind": kind, "right": right,
                        "long": occ(etf, expiry, right, ls), "short": occ(etf, expiry, right, ss), "width": w,
                        "long_strike": ls, "short_strike": ss, "expiry": expiry.isoformat()})
    return out


def _clients(env):  # pragma: no cover - needs alpaca-py and keys
    key, secret = envkeys.resolve(env)
    if not key or not secret:
        raise SampleError(envkeys.MISSING)
    from alpaca.data.historical import StockHistoricalDataClient
    return StockHistoricalDataClient(key, secret), qt.default_data_client(key, secret)


def read_underlying_prices(stock_client, etfs):
    """{etf: Decimal mid} from one latest-quote request (IEX, the free feed). SampleError on a missing price."""
    from alpaca.data.enums import DataFeed
    from alpaca.data.requests import StockLatestQuoteRequest
    res = stock_client.get_stock_latest_quote(StockLatestQuoteRequest(symbol_or_symbols=list(etfs), feed=DataFeed.IEX))
    out = {}
    for e in etfs:
        try:
            r = res[e]
            bid, ask = qt._dec(qt._get(r, "bid_price")), qt._dec(qt._get(r, "ask_price"))
        except (KeyError, TypeError):
            bid = ask = None
        if bid is None or ask is None or bid <= 0 or ask < bid:
            raise SampleError(f"no usable underlying quote for {e}")
        out[e] = (bid + ask) / 2
    return out


def _leg_record(q):
    return {"symbol": q.symbol, "bid": str(q.bid), "ask": str(q.ask), "mid": str(q.mid),
            "width": str(q.ask - q.bid), "quote_time": q.at.isoformat(), "age_s": q.age_s}


def take_reading(stock_client, data_client, now, cfg):
    """One reading (a dict). Refuses, with SampleError and nothing read past the check, when the market is
    closed; refuses when any quote answered is older than cfg.max_quote_age_s. Spreads with a leg that did not
    answer, or whose quote is crossed, are listed under `skipped`; a reading with no usable spread is refused."""
    if not market_open(now, cfg):
        raise SampleError(f"market closed at {now.astimezone(NY):%Y-%m-%d %H:%M} New York; no reading taken")
    day = now.astimezone(NY).date()
    expiry = pick_expiry(day)
    if expiry is None:  # pragma: no cover - a 22 day range always holds a Friday
        raise SampleError("no Friday expiry in range")
    prices = read_underlying_prices(stock_client, [e for e in ETFS if e in cfg.etfs])
    spreads = [s for e in prices for s in spread_set(e, prices[e], expiry)]
    symbols = sorted({s[k] for s in spreads for k in ("long", "short")})
    quotes = qt.read_leg_quotes(data_client, symbols, now)
    stale = sorted(s for s, q in quotes.items() if q.age_s > cfg.max_quote_age_s)
    if stale:
        raise SampleError(f"{len(stale)} quotes older than {cfg.max_quote_age_s:g} s (oldest "
                          f"{max(quotes[s].age_s for s in stale):.0f} s); no reading written")
    rows, skipped = [], []
    for s in spreads:
        lq, sq = quotes.get(s["long"]), quotes.get(s["short"])
        if lq is None or sq is None:
            skipped.append({"id": s["id"], "reason": qt.QUOTE_MISSING})
            continue
        if any(q.bid > q.ask or q.bid < 0 or q.ask <= 0 for q in (lq, sq)):
            skipped.append({"id": s["id"], "reason": qt.QUOTE_CROSSED})
            continue
        nq = qt.net_quote(lq, sq, s["width"], s["kind"])
        rows.append({**s, "long_leg": _leg_record(lq), "short_leg": _leg_record(sq),
                     "net_mid": str(nq.net_mid), "net_width": str((lq.ask - lq.bid) + (sq.ask - sq.bid))})
    if not rows:
        raise SampleError("no spread had both legs quoted; no reading written")
    t = now.astimezone(NY)
    return {"schema": SCHEMA, "date": t.date().isoformat(), "time": t.strftime("%H:%M:%S"),
            "taken_at_utc": now.astimezone(timezone.utc).isoformat(), "feed": qt.FEED,
            "underlying_feed": "iex", "max_quote_age_s": cfg.max_quote_age_s, "expiry": expiry.isoformat(),
            "underlying": {e: str(p) for e, p in prices.items()}, "spreads": rows, "skipped": skipped}


def write_reading(reading, out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    name = f"reading-{reading['date'].replace('-', '')}-{reading['time'].replace(':', '')}.json"
    path = out / name
    if path.exists():
        raise SampleError(f"{name} already exists")
    path.write_text(json.dumps(reading, indent=2) + "\n", encoding="utf-8")
    return path


def summarise(out):
    """{days, readings, legs, leg_half_width_usd, leg_half_width_frac, ...} from every reading file under `out`.
    SampleError unless the readings come from at least 3 different market days. Each distinct leg of a reading
    counts once (the at-the-money legs are shared by spreads)."""
    files = sorted(Path(out).glob("reading-*.json")) if Path(out).is_dir() else []
    days, usd, frac = set(), [], []
    for f in files:
        try:
            r = json.loads(f.read_text(encoding="utf-8"))
            seen = {}
            for s in r["spreads"]:
                for k in ("long_leg", "short_leg"):
                    seen[s[k]["symbol"]] = s[k]
            d = r["date"]
            legs = [(Decimal(x["ask"]) - Decimal(x["bid"]), Decimal(x["mid"])) for x in seen.values()]
        except (OSError, ValueError, KeyError, TypeError, ArithmeticError) as e:
            raise SampleError(f"{f.name} is not a usable reading ({type(e).__name__})")
        days.add(d)
        for w, mid in legs:
            usd.append(float(w / 2))
            if mid > 0:
                frac.append(float(w / 2 / mid))
    if len(days) < MIN_DAYS_OF_READINGS:
        raise SampleError(f"readings from {len(days)} market day(s); need at least {MIN_DAYS_OF_READINGS}")
    return {"days": sorted(days), "readings": len(files), "legs": len(usd),
            "leg_half_width_usd": round(statistics.median(usd), 4),
            "leg_half_width_frac": round(statistics.median(frac), 4),
            "p75_half_width_usd": round(statistics.quantiles(usd, n=4)[2], 4) if len(usd) > 1 else None,
            "p75_half_width_frac": round(statistics.quantiles(frac, n=4)[2], 4) if len(frac) > 1 else None,
            "source": "indicative feed, quotes read in market hours"}


def main(argv=None, stock_client=None, data_client=None, now=None, env=None, cfg=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--read", action="store_true", help="take one reading (market hours only)")
    g.add_argument("--summarise", action="store_true", help="print the two numbers from all readings (3+ days)")
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    a = ap.parse_args(argv)
    try:
        if a.summarise:
            print(json.dumps(summarise(a.out), indent=2))
            return 0
        cfg = cfg or sc.load()
        now = now or datetime.now(timezone.utc)
        if not market_open(now, cfg):   # refuse before building a client
            raise SampleError(f"market closed at {now.astimezone(NY):%Y-%m-%d %H:%M} New York; no reading taken")
        if stock_client is None or data_client is None:
            stock_client, data_client = _clients(os.environ if env is None else env)
        reading = take_reading(stock_client, data_client, now, cfg)
        path = write_reading(reading, a.out)
        print(f"wrote {path} ({len(reading['spreads'])} spreads, {len(reading['skipped'])} skipped)")
        return 0
    except (SampleError, qt.QuoteError, OSError, ValueError) as e:
        print(f"refused: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

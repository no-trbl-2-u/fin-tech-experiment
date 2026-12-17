"""Fetch daily bars of a fixed set of SPY option contracts and check the option model against them (plan 05.5).

  python scripts/fetch_option_bars.py --fetch [--out data/options]
  python scripts/fetch_option_bars.py --compare [--out data/options] [--rate FILE|0] [--json FILE]
  python scripts/fetch_option_bars.py --fit [--out data/options] [--rate FILE|0] [--json FILE]
  python scripts/fetch_option_bars.py --pairs [--pairs-out data/options/pairs] [--raw-dir data/options/raw]

Read-only market data; no orders. Keys come from the environment only (engine.envkeys: APCA_API_KEY_ID /
APCA_API_SECRET_KEY, else ALPACA_API_KEY / ALPACA_API_SECRET). This script never reads .env. Keys are never
printed or written.

The fixed set (docs/specs/options-fill.md, "The quote check"): for each monthly expiry (third Friday) from
February to November 2024, the SPY call and put whose strike is the whole dollar nearest SPY's unadjusted close
45 days before expiry. Each contract's window is 60 to 30 days before its expiry: near the money, 30 to 60 days to
run. Alpaca's historical option data starts February 2024, from the free plan.

The holdout (ADR-0039): no request reaches past 2024-12-02, and a returned bar dated after it stops the run
before anything is written.

--pairs (plan 44.2) fetches, for SPY, QQQ and IWM and each of those expiries, calls and puts at the whole-dollar
strike nearest the unadjusted close on the first day of the window (data/options/raw) and at 1, 2 and 5 dollars
either side, over the same window, feed and date rules. One CSV per underlying and expiry goes to --pairs-out,
with a meta.json that counts, for each pair of strikes (same right), the days both legs traded.

--fetch writes into --out: spy_raw_daily.csv (+ .meta.json, unadjusted, IEX), one <OCC symbol>.csv per contract
and meta.json (the contract list, windows, source, fetch time, row counts).
--compare reads them back, prices each contract on each day with engine.options at SPY's close that day
(volatility from the closes before it), and reports the gap (bar close - model) / model against the half spread.
The free plan has daily option bars; the check uses the bar close, not a quote. It prices with the options
config's window and volatility premium, and splits the gaps by half (February-June expiries, July-November) and by
call and put.
--fit (plan 05.6) fits the volatility premium on the February-June expiries for each trailing window and kind
(times realised volatility, or plus points), picks one setting on those days only, and reports each on July-November.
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
from engine.fetch import FetchError, Row, _to_date, fetch_daily_bars_report, read_csv_rows, validate_rows, write_bars  # noqa: E402
from engine.holdout import TUNING_END  # noqa: E402

ROOT_SYMBOL = "SPY"
EXPIRY_MONTHS = tuple((2024, m) for m in range(2, 12))     # February to November 2024
PICK_DAYS = 45                    # the strike is set from SPY's close this many days before expiry
WINDOW = (60, 30)                 # days before expiry: first and last day of each contract's window
DEFAULT_OUT = ROOT / "data" / "options"
DEFAULT_RATE = ROOT / "data" / "long" / "rf_daily.csv"   # the model's rate (plan 05); 05.5's check ran at rate 0


def third_friday(year, month):
    d = date(year, month, 1)
    return d + timedelta(days=(4 - d.weekday()) % 7 + 14)


def occ_symbol(root, expiry, right, strike):
    return f"{root}{expiry:%y%m%d}{right}{round(strike * 1000):08d}"


def expiries():
    return [third_friday(y, m) for y, m in EXPIRY_MONTHS]


def window(expiry):
    return expiry - timedelta(days=WINDOW[0]), min(expiry - timedelta(days=WINDOW[1]), TUNING_END)


def history_start(first_day, closes):
    """The latest date from which `closes` XNYS sessions fall before `first_day` (the session that many
    sessions back). ValueError for fewer than one. Without exchange_calendars it counts weekdays and adds a
    margin of six, enough for the holidays of a quarter, so the start is never too late."""
    from engine.data import SessionClock
    if closes < 1:
        raise ValueError("closes must be at least 1")
    lo = first_day - timedelta(days=2 * closes + 30)
    clock = SessionClock(first=lo, last=first_day)
    need = closes if clock.uses_calendar else closes + 6
    days = [d for d in clock.sessions(lo, first_day - timedelta(days=1))]
    return days[-need]


# SPY's first day: worked out, not typed (plan 27.6, D102). The first contract's first window day needs a
# volatility window of up to max(FIT_WINDOWS) returns, which is that many plus one closes before it: 61 XNYS
# closes. A start typed as 2023-10-02 left 54, so the 60-day window priced 13 of the first contract's 20 days.
# FIT_WINDOWS is defined further down and asserted equal to this longest window there.
_LONGEST_FIT_WINDOW = 60
SPY_START = history_start(window(expiries()[0])[0], _LONGEST_FIT_WINDOW + 1)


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
    res = fetch_daily_bars_report(ROOT_SYMBOL, SPY_START, TUNING_END, client=stock_client, feed="iex",
                                  adjustment="raw", request_builder=stock_request)
    if any(d > TUNING_END for d in res.outside):      # the fetch trims them; this run refuses instead
        raise FetchError(f"{ROOT_SYMBOL}: a bar dated {min(d for d in res.outside if d > TUNING_END)} is after "
                         f"{TUNING_END} (the holdout); nothing written")
    spy = refuse_after_cut(res.rows, ROOT_SYMBOL)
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


# ---- strike pairs of the 2024 expiries (plan 44.2) -------------------------------------------------------------
PAIR_UNDERLYINGS = ("SPY", "QQQ", "IWM")
PAIR_OFFSETS = (-5, -2, -1, 0, 1, 2, 5)          # dollars from the at-the-money strike
PAIR_WIDTHS = (1, 2, 3, 4, 5, 7, 10)             # the widths the seven strikes can form (6 is not one)
DEFAULT_PAIRS_OUT = ROOT / "data" / "options" / "pairs"
DEFAULT_RAW = ROOT / "data" / "options" / "raw"
PAIR_COLUMNS = ["date", "symbol", "right", "strike", "open", "high", "low", "close", "volume"]
RETRIES = 4
PAUSE_SECONDS = 20.0


def atm_strike(raw_closes, first_day):
    """The whole dollar nearest the unadjusted close on or before `first_day`."""
    known = [d for d in raw_closes if d <= first_day]
    if not known:
        raise FetchError(f"no close on or before {first_day}")
    return float(round(raw_closes[max(known)]))


def pair_contracts(underlying, expiry, atm):
    """[(symbol, right, strike)]: 7 strikes x call and put."""
    return [(occ_symbol(underlying, expiry, r, atm + o), r, atm + o) for r in ("C", "P") for o in PAIR_OFFSETS]


def _rate_limited(e):
    return getattr(e, "status_code", None) == 429 or "ratelimit" in type(e).__name__.lower() \
        or "too many requests" in str(e).lower()


def fetch_batch_rows(client, symbols, start, end, request_builder=None, sleep=None, retries=RETRIES):
    """{symbol: validated Rows} for a batch of contracts in one request. Pauses and retries on a rate-limit
    answer; any other failure names its type only. A bar dated after TUNING_END stops the run."""
    import time
    sleep = sleep or time.sleep
    if end > TUNING_END:
        raise FetchError(f"end {end} is after {TUNING_END} (the holdout)")
    build = request_builder or _option_request
    for attempt in range(retries + 1):
        try:
            res = client.get_option_bars(build(list(symbols), start, end))
            data = res.data if hasattr(res, "data") else res
            break
        except Exception as e:      # name the type only: messages may echo request details
            if _rate_limited(e) and attempt < retries:
                sleep(PAUSE_SECONDS * (attempt + 1))
                continue
            raise FetchError(f"option fetch failed for a batch of {len(symbols)}: {type(e).__name__}")
    out = {}
    for sym in symbols:
        try:
            rows = [Row(_to_date(b.timestamp), float(b.open), float(b.high), float(b.low), float(b.close),
                        float(b.volume)) for b in data.get(sym, [])]
        except Exception as e:
            raise FetchError(f"option fetch failed for {sym}: {type(e).__name__}")
        rows.sort(key=lambda r: r.date)
        out[sym] = refuse_after_cut(validate_rows(rows), sym)
    return out


def pair_days(rows_by_symbol, contracts):
    """{(right, low_strike, high_strike): days both legs have a bar with volume above zero}, for every pair of
    the contracts' strikes (same right) whose width is in PAIR_WIDTHS."""
    traded = {sym: {r.date for r in rows_by_symbol.get(sym, []) if r.volume > 0} for sym, _, _ in contracts}
    res = {}
    for sa, ra, ka in contracts:
        for sb, rb, kb in contracts:
            if ra == rb and ka < kb and (kb - ka) in PAIR_WIDTHS:
                res[(ra, ka, kb)] = len(traded[sa] & traded[sb])
    return res


def _fmt(x):
    return f"{x:.10g}"


def run_pairs(out, raw_dir, option_client, option_request=None, now=None, sleep=None, pause=1.0):
    """Fetch the strike pairs, check all of it, then write one CSV per underlying and expiry plus meta.json.
    Returns the meta mapping. Groups that come back empty or fail are recorded; every group failing stops the run."""
    import time
    sleep = sleep or time.sleep
    out, raw_dir = Path(out), Path(raw_dir)
    if (out / "meta.json").exists():
        raise FetchError(f"{out / 'meta.json'} already exists; refusing to overwrite")
    groups, files = {}, {}
    asked = with_data = failed = 0
    for u in PAIR_UNDERLYINGS:
        closes = {d: v[3] for d, v in read_csv_rows(raw_dir / f"{u.lower()}_daily.csv").items() if d <= TUNING_END}
        for e in expiries():
            s, t = window(e)
            k = atm_strike(closes, s)
            cons = pair_contracts(u, e, k)
            asked += len(cons)
            rec = {"atm_strike": k, "start": s.isoformat(), "end": t.isoformat(), "contracts": {}, "pairs": {}}
            try:
                got = fetch_batch_rows(option_client, [c[0] for c in cons], s, t, option_request, sleep)
            except FetchError as err:
                if "after" in str(err) and "holdout" in str(err):
                    raise
                got = {}
                rec["error"] = str(err)
                failed += 1
            for sym, right, strike in cons:
                rec["contracts"][sym] = {"right": right, "strike": strike, "rows": len(got.get(sym, []))}
            with_data += sum(1 for c in rec["contracts"].values() if c["rows"] > 0)
            pd = pair_days(got, cons)
            rec["pairs"] = {f"{r}:{_fmt(a)}-{_fmt(b)}": {"width": b - a, "days": n} for (r, a, b), n in sorted(pd.items())}
            rec["pair_days"] = sum(pd.values())
            rec["empty"] = not any(c["rows"] for c in rec["contracts"].values())
            groups.setdefault(u, {})[e.isoformat()] = rec
            rows = [(sym, right, strike, r) for sym, right, strike in cons for r in got.get(sym, [])]
            if rows:
                files[f"{u.lower()}_{e.isoformat()}.csv"] = sorted(rows, key=lambda x: (x[3].date, x[0]))
            sleep(pause)
    if failed == len(PAIR_UNDERLYINGS) * len(expiries()):
        raise FetchError("every request failed; nothing written")
    by_width = {str(w): 0 for w in PAIR_WIDTHS}
    by_und = {}
    for u, g in groups.items():
        by_und[u] = {"contracts_asked": sum(len(r["contracts"]) for r in g.values()),
                     "contracts_with_data": sum(1 for r in g.values() for c in r["contracts"].values() if c["rows"]),
                     "pair_days": sum(r["pair_days"] for r in g.values())}
        for r in g.values():
            for p in r["pairs"].values():
                by_width[str(int(p["width"]))] += p["days"]
    now = now or datetime.now(timezone.utc)
    meta = {"source": "alpaca-py OptionHistoricalDataClient.get_option_bars (free plan), 1Day",
            "feed": "alpaca option bars, as the account's plan serves them (no feed argument is sent)",
            "fetched_at_utc": now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "last_allowed_date": TUNING_END.isoformat(),
            "rule": f"strike = whole dollar nearest the raw close on or before the first day of the window "
                    f"({WINDOW[0]} to {WINDOW[1]} days before expiry); calls and puts at it and at "
                    f"{', '.join(f'{o:+d}' for o in PAIR_OFFSETS if o)} dollars; a pair is two strikes of one right "
                    f"with width in {list(PAIR_WIDTHS)}; a pair-day is a day both legs have a bar with volume above zero",
            "totals": {"contracts_asked": asked, "contracts_with_data": with_data,
                       "pair_days": sum(v["pair_days"] for v in by_und.values()),
                       "by_underlying": by_und, "pair_days_by_width": by_width},
            "underlyings": groups}
    if any(d > TUNING_END.isoformat() for rows in files.values() for _, _, _, r in rows for d in [r.date.isoformat()]):
        raise FetchError("a bar is after the holdout; nothing written")
    out.mkdir(parents=True, exist_ok=True)       # write only after every fetch passed
    for name, rows in files.items():
        with open(out / name, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(PAIR_COLUMNS)
            for sym, right, strike, r in rows:
                w.writerow([r.date.isoformat(), sym, right, _fmt(strike), _fmt(r.open), _fmt(r.high), _fmt(r.low),
                            _fmt(r.close), _fmt(r.volume)])
    with open(out / "meta.json", "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=1)
        f.write("\n")
    return meta


def _quantile(xs, q):
    xs = sorted(xs)
    i = (len(xs) - 1) * q
    lo, hi = int(i), min(int(i) + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (i - lo)


FIT_LAST_MONTH = 6                # plan 05.6: fit on February-June 2024 expiries, report on July-November
FIT_WINDOWS = (10, 20, 30, 40, 60)                 # trailing windows tried; the longest needs 61 closes before a day
assert max(FIT_WINDOWS) == _LONGEST_FIT_WINDOW     # SPY_START (above) is worked out from it
FIT_RULE = ("per window and kind, the grid premium with the smallest fit-half worst median (max of |call median "
            "gap|, |put median gap|); across them, among those within the half spread on the fit half, the smallest "
            "fit-half median absolute gap, then the smaller worst median. The oos half never chooses.")
FIT_GRIDS = {"mult": [i * 0.0025 for i in range(0, 401)],      # 0 to +100% of realised volatility
             "add": [i * 0.00025 for i in range(0, 401)]}      # 0 to +10 volatility points


def half_of(expiry):
    """'fit' for a February-June expiry, 'oos' (out of sample) for July-November."""
    return "fit" if expiry.month <= FIT_LAST_MONTH else "oos"


def observations(out, rate=None, windows=(20,)):
    """Every contract day of the fetched set that every window in `windows` can price: dicts with the contract,
    day, spot, years, annual rate, bar close and {window: realised volatility}."""
    out = Path(out)
    meta = json.loads((out / "meta.json").read_text(encoding="utf-8"))
    spy = {d: v[3] for d, v in read_csv_rows(out / "spy_raw_daily.csv").items() if d <= TUNING_END}
    days = sorted(spy)
    obs = []
    for c in meta["contracts"]:
        con = opt.parse_occ(c["symbol"])
        rows = read_csv_rows(out / f"{c['symbol']}.csv")
        for d, v in sorted(rows.items()):
            if d > TUNING_END or d not in spy:
                continue
            hist = [spy[x] for x in days if x < d]
            r = 0.0
            if rate:
                known = [x for x in rate if x <= d]
                r = opt.annual_rate(rate[max(known)]) if known else 0.0
            try:
                vols = {w: opt.realised_vol(hist, w) for w in windows}
            except opt.OptionsError:
                continue
            obs.append({"symbol": c["symbol"], "contract": con, "day": d, "spot": spy[d],
                        "years": opt.years_to_expiry(d, con.expiry), "rate": r, "close": v[3], "vols": vols})
    return obs


def _gap(o, window, premium, kind):
    c = o["contract"]
    if o["years"] <= 0:
        m = opt.intrinsic(c.right, o["spot"], c.strike)
    else:
        m = opt.bs_price(c.right, o["spot"], c.strike, o["years"], o["rate"],
                         opt.premium_vol(o["vols"][window], premium, kind))
    return None if m <= 0 else (o["close"] - m) / m


def _stats(gaps, half_spread):
    return {"days": len(gaps), "median_gap": statistics.median(gaps), "p25_gap": _quantile(gaps, 0.25),
            "p75_gap": _quantile(gaps, 0.75), "median_abs_gap": statistics.median(abs(g) for g in gaps),
            "share_within_half_spread": sum(abs(g) <= half_spread for g in gaps) / len(gaps)}


def score(obs, half_spread, window, premium=0.0, kind="mult"):
    """Gaps of `obs` at one setting: overall, per contract, and per half ('fit', 'oos') and right ('C', 'P').
    `worst_median` of a half is the larger of its |call median| and |put median|; A6 wants it within the half
    spread."""
    per, allg, groups = {}, [], {}
    for o in obs:
        g = _gap(o, window, premium, kind)
        if g is None:
            continue
        per.setdefault(o["symbol"], []).append(g)
        allg.append(g)
        groups.setdefault(half_of(o["contract"].expiry), {}).setdefault(o["contract"].right, []).append(g)
    if not allg:
        return {"days": 0, "contracts": []}
    res = {"contracts": [{"symbol": s, "days": len(v), "median_gap": statistics.median(v)} for s, v in per.items()]}
    res.update(_stats(allg, half_spread))
    res["calls_median_gap"] = statistics.median(g for v in groups.values() for g in v.get("C", []))
    res["puts_median_gap"] = statistics.median(g for v in groups.values() for g in v.get("P", []))
    res["by_half"] = {}
    for h in sorted(groups):
        rec = {right: _stats(groups[h][right], half_spread) for right in sorted(groups[h])}
        rec["all"] = _stats([g for v in groups[h].values() for g in v], half_spread)
        rec["worst_median"] = max(abs(rec[r]["median_gap"]) for r in ("C", "P") if r in rec)
        rec["both_within_half_spread"] = rec["worst_median"] <= half_spread and "C" in rec and "P" in rec
        res["by_half"][h] = rec
    return res


def compare(out, half_spread, window_days=20, rate=None, premium=0.0, kind="mult"):
    """Model against bar close for every contract day in the fetched set. `rate`: {date: simple daily rate}
    or None (0). Returns a summary mapping; gaps are (bar close - model) / model."""
    res = score(observations(out, rate, (window_days,)), half_spread, window_days, premium, kind)
    res.update(half_spread=half_spread, vol_window_days=window_days, vol_premium=premium, vol_premium_kind=kind,
               rate="daily T-bill (--rate)" if rate else "0",
               halves=f"fit: February-{FIT_LAST_MONTH:02d} 2024 expiries; oos: the later ones",
               compared_with="daily bar close (no historical quotes used)")
    return res


def fit(out, half_spread, rate=None, windows=FIT_WINDOWS, grids=None):
    """Fit the volatility premium on the 'fit' half only (plan 05.6), for each window and kind, then pick one
    setting, also on the 'fit' half only; the 'oos' half is reported, never used to choose.

    Per window and kind: the premium on the grid with the smallest fit-half worst median (the larger of |call
    median gap| and |put median gap|). Across them: among settings whose fit-half worst median is within the
    half spread, the smallest fit-half median absolute gap (calls and puts pooled), then the smaller worst
    median. Each row carries the out-of-sample numbers at its fitted premium and at premium 0."""
    grids = grids or FIT_GRIDS
    obs = observations(out, rate, windows)
    fit_obs = [o for o in obs if half_of(o["contract"].expiry) == "fit"]
    rows = []
    for w in windows:
        for kind, grid in grids.items():
            best = min(grid, key=lambda p: (score(fit_obs, half_spread, w, p, kind)["by_half"]["fit"]["worst_median"], p))
            at = score(obs, half_spread, w, best, kind)
            zero = score(obs, half_spread, w, 0.0, kind)
            rows.append({"vol_window_days": w, "vol_premium_kind": kind, "vol_premium": best,
                         "fit": at["by_half"]["fit"], "oos": at["by_half"]["oos"],
                         "oos_at_premium_0": zero["by_half"]["oos"]})
    ok = [r for r in rows if r["fit"]["worst_median"] <= half_spread] or rows
    chosen = min(ok, key=lambda r: (r["fit"]["all"]["median_abs_gap"], r["fit"]["worst_median"]))
    return {"days": len(obs), "fit_days": len(fit_obs), "half_spread": half_spread,
            "rate": "daily T-bill (--rate)" if rate else "0", "windows": list(windows),
            "grids": {k: [v[0], v[-1], len(v)] for k, v in grids.items()},
            "rule": fit.__doc__.split("\n\n")[1].replace("\n    ", " ").strip(),
            "chosen": {k: chosen[k] for k in ("vol_window_days", "vol_premium_kind", "vol_premium")},
            "rows": rows, "compared_with": "daily bar close (no historical quotes used)"}


def main(argv=None, stock_client=None, option_client=None, stock_request=None, option_request=None,
         env=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--fetch", action="store_true")
    g.add_argument("--pairs", action="store_true", help="fetch the strike pairs of the 2024 expiries (plan 44.2)")
    g.add_argument("--compare", action="store_true")
    g.add_argument("--fit", action="store_true", help="fit the volatility premium on Feb-Jun, report Jul-Nov")
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--pairs-out", default=str(DEFAULT_PAIRS_OUT))
    ap.add_argument("--raw-dir", default=str(DEFAULT_RAW))
    ap.add_argument("--rate", default=str(DEFAULT_RATE),
                    help="a date,rf file (default data/long/rf_daily.csv, as the model uses it); 0 for rate 0")
    ap.add_argument("--options-config", default=str(ROOT / "config" / "options.yaml"))
    ap.add_argument("--json", default=None, help="also write the comparison summary here")
    a = ap.parse_args(argv)
    try:
        if a.pairs:
            if option_client is None:
                option_client = _clients(os.environ if env is None else env)[1]
            meta = run_pairs(a.pairs_out, a.raw_dir, option_client, option_request)
            t = meta["totals"]
            print(f"wrote pairs to {a.pairs_out}: {t['contracts_with_data']}/{t['contracts_asked']} contracts, "
                  f"{t['pair_days']} pair-days")
            return 0
        if a.fetch:
            if stock_client is None or option_client is None:
                stock_client, option_client = _clients(os.environ if env is None else env)
            meta = run_fetch(a.out, stock_client, option_client, stock_request, option_request)
            print(f"wrote {len(meta['contracts'])} contracts and SPY to {a.out}")
            return 0
        cfg = opt.load_options_config(a.options_config)
        rate = None if a.rate in ("0", "none") else load_rate_csv(a.rate)
        if a.fit:
            res = fit(a.out, cfg["half_spread"], rate)
        else:
            res = compare(a.out, cfg["half_spread"], cfg["vol_window_days"], rate, cfg["vol_premium"],
                          cfg["vol_premium_kind"])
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

"""Each trade's analytics after the close (plan spec 40, chunk 40.5, A8 and A10). Read only; no order of any kind.

  python3 scripts/daytrade_analytics.py [--date YYYY-MM-DD] [--ledger PATH] [--out-dir DIR]

After the close it reads the day-trading pot's ledger (read only; its hash chain is checked first) and the day's free
IEX one-minute bars, and writes ONE file, `<out-dir>/analytics/<DATE>.json` (default out-dir: results/daytrade, the
track's own results folder):

  trades   one record per round trip of the New York day (engine.analytics_shapes TRADE): symbol, client_order_id,
           seconds_in_trade, exit_kind (stop, target, flatten, other, or open), mfe_r and mae_r (the furthest the
           bars went for and against the entry fill, in R = entry fill less the bracket's stop), quote_age_seconds and
           spread_at_entry (from the quote the order script recorded at the decision), decision_to_order_seconds and
           order_to_fill_seconds.
  day      the day's record (DAY shape): the session window (the first entry time to the flat-by time), SPY's return
           over that window beside the pot's return the same day, and the number of trades. The pot's figure is
           engine.daytrade.report's own `realized_today_pct_of_pot`, not worked out a second way here.
  passed_over  one record for every candidate of the day's candidates file (results/daytrade/candidates/<DATE>.jsonl,
           read only) whose outcome was skipped or refused (PASSED_OVER shape, `hypothetical` always true): what the
           skill's opening-range exit rule (stop at the range midpoint, target at twice the risk, flat by the flat-by
           time) would have made on the day's 1-minute bars from the minute it was seen. A taken candidate is not in it.
           It is a prompt for a question, never a result: it is in no pot, profit, R average or trade count, and `day`,
           `trades` and the pot figure are the same bytes with or without the candidates file.
  departures  the lines of the day's departures file (results/daytrade/departures/<DATE>.jsonl, read only; ADR-0062
           item 6): each is {time, step, did, why}, copied as written, in file order. No file is an empty list and no
           missing row (a day with no departure is the usual day); a line that is not a record is left out and has a
           missing row. They feed no figure, rule or limit.
  sold_early  (ADR-0062 item 3) one record for every position the session sold itself (a ledger `decision` with action
           "sell", and its fill): the sale, its result in dollars and R, the position's stop and target from its buy,
           what holding it to the flat-by time would have given on the same bars (stop, target or flatten, with the
           passed-over rule's bar order; always `hypothetical: true`), and the trade the cash went to, paired by time
           (the first buy of the pot filled after the sell), or null with a why. Always present; a day with no sell is
           an empty list. It feeds no rule, limit, sizing or decision, and no other byte of the file depends on it; a
           record or bars that cannot be read give a null and a `missing` row, never an exception.
  missing  one line for every figure left null: where, which field, and why (a source that was not there). The shapes
           have no room for a reason, so it travels in the file beside them, not inside a record.

The file holds no run time: the same ledger and the same bars give the same bytes. It never touches the ledger, writes
nothing outside `<out-dir>/analytics/`, imports no order path and calls no broker. Bars come in through `deps.bars`
(the real one asks Alpaca's data API for IEX bars only, with the paper keys from the environment). A date inside the
sealed holdout (2024-12-03 to 2026-12-02) is refused.

A missing record never stops a session: an error prints one JSON line with an `error` key and exits non-zero, and the
ledger is untouched. Exit codes: 0 written; 1 the ledger is unverified or unreadable, or the config is unreadable;
2 a usage error or an unexpected error. Output is one JSON object on stdout.
"""
import argparse
import json
import math
import os
import sys
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import analytics_shapes as shapes  # noqa: E402
from engine import envkeys  # noqa: E402
from engine.daytrade import config as dtconfig  # noqa: E402
from engine.daytrade import departures as dtdepartures  # noqa: E402
from engine.daytrade import pot as potmod  # noqa: E402
from engine.daytrade import report  # noqa: E402
from engine.daytrade.calllog import logged  # noqa: E402
from engine.ledger import Ledger  # noqa: E402

UTC = timezone.utc
NY = ZoneInfo("America/New_York")
SCHEMA = 1
DEFAULT_OUT_DIR = ROOT / "results" / "daytrade"                   # the day-trading track's own results folder
DEFAULT_LEDGER = ROOT / "data" / "daytrade" / "ledger.jsonl"      # the file the order script writes (git-ignored)
ENV_FILE = ROOT / ".env"
SUBFOLDER = "analytics"
HOLDOUT = (date(2024, 12, 3), date(2026, 12, 2))                  # sealed: never read or scored
BENCHMARK = "SPY"
EPS = 1e-9


class UsageError(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise UsageError(f"usage: {message}")


def _parser():
    ap = _Parser(prog="daytrade_analytics.py", description=__doc__.split("\n")[0])
    ap.add_argument("--date", default=None, help="the New York date (default: today)")
    ap.add_argument("--ledger", default=str(DEFAULT_LEDGER), help="the pot's ledger file (read only)")
    ap.add_argument("--candidates-dir", default=None, help="the day's candidates files (read only; default: the "
                                                           "candidates/ folder beside analytics/)")
    ap.add_argument("--departures-dir", default=None, help="the day's departures files (read only; default: the "
                                                           "departures/ folder beside analytics/)")
    ap.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR), help="the track's results folder; the file goes in "
                                                                     "its analytics/ subfolder")
    return ap


# ---- the one market-data door ----------------------------------------------------------------------------------------

def _real_bars(env):   # pragma: no cover - needs alpaca-py and keys
    """(symbol, start_utc, end_utc) -> [{"time", "open", "high", "low", "close"}] of IEX one-minute bars."""
    def bars(symbol, start, end):
        key, secret = envkeys.resolve(envkeys.with_env_file(env, ENV_FILE))
        if not key or not secret:
            raise RuntimeError("no keys in the environment")
        from alpaca.data.enums import DataFeed
        from alpaca.data.historical import StockHistoricalDataClient
        from alpaca.data.requests import StockBarsRequest
        from alpaca.data.timeframe import TimeFrame
        req = StockBarsRequest(symbol_or_symbols=symbol, timeframe=TimeFrame.Minute, start=start, end=end,
                               feed=DataFeed.IEX)
        res = StockHistoricalDataClient(key, secret).get_stock_bars(req)
        return [{"time": b.timestamp.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), "open": b.open,
                 "high": b.high, "low": b.low, "close": b.close}
                for b in (res.data if hasattr(res, "data") else res).get(symbol, [])]
    return bars


@dataclass
class Deps:
    now: object = None              # () -> aware datetime
    bars: object = None             # (symbol, start_utc, end_utc) -> list of bar dicts (time, open, high, low, close)
    config_path: object = dtconfig.CONFIG_PATH
    limits_path: object = dtconfig.LIMITS_PATH


# ---- small helpers -----------------------------------------------------------------------------------------------------

def _iso(t):
    return t.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _shown(path):
    p = Path(path)
    try:
        return p.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return p.name


def _day(a, now):
    today = now.astimezone(NY).date()
    if a.date is None:
        return today
    try:
        d = date.fromisoformat(a.date)
    except ValueError:
        raise UsageError("usage: --date must be YYYY-MM-DD")
    if d > today:
        raise UsageError("usage: --date is in the future")
    if HOLDOUT[0] <= d <= HOLDOUT[1]:
        raise UsageError("usage: that date is inside the sealed 2024-12-03 to 2026-12-02 window and is never read")
    return d


def _clean_bars(rows):
    """Bars with a zone-aware time and finite positive prices, ascending by start; anything else is dropped."""
    out = []
    for b in rows or ():
        try:
            t = report.parse_ts(b["time"])
            o, h, l, c = (float(b[k]) for k in ("open", "high", "low", "close"))
        except (KeyError, TypeError, ValueError):
            continue
        if t is None or min(o, h, l, c) <= 0 or h < l or not all(math.isfinite(x) for x in (o, h, l, c)):
            continue
        out.append((t.astimezone(UTC), o, h, l, c))
    out.sort(key=lambda x: x[0])
    return out


class _Missing:
    """The figures left null, each with its why (kept in the order they were found)."""

    def __init__(self):
        self.rows = []

    def add(self, where, field, why):
        self.rows.append({"where": where, "field": field, "why": why})


# ---- the day's round trips from the ledger -------------------------------------------------------------------------------

def _trips(records, cfg, day, end):
    """One dict per entry order of the day, with its fills in order. Only the pot's own records, up to `end`."""
    refused, decisions, orders, fills = set(), {}, {}, []
    for r in records:
        p = r.get("payload")
        t = report.parse_ts(r.get("ts_utc"))
        if not isinstance(p, dict) or p.get("broker") != cfg.broker or t is None or t > end:
            continue
        kind, coid = r.get("kind"), p.get("client_order_id")
        if kind == "refusal" and coid:
            refused.add(coid)
        elif kind == "decision":
            decisions[coid] = (t, p)
        elif kind == "order":
            o = p.get("order") if isinstance(p.get("order"), dict) else {}
            orders[coid] = (t, p, o)
        elif kind == "fill":
            fills.append((t, p))
    trips = {}
    for coid, (t, p, o) in orders.items():
        if o.get("side") == "buy" and coid not in refused and report.ny_date(t) == day:
            trips[coid] = {"coid": coid, "symbol": o.get("symbol"), "order_t": t, "order": p,
                           "decision": decisions.get(coid), "buys": [], "sells": [], "qty_sold": 0.0}
    order_of = list(trips)
    for t, p in fills:                          # the pot's own rules for matching a sell (see engine.daytrade.pot)
        coid, sym, side = p.get("client_order_id"), p.get("symbol"), p.get("side")
        try:
            q = float(p.get("qty"))
        except (TypeError, ValueError):
            continue
        if side == "buy":
            if coid in trips:
                trips[coid]["buys"].append((t, q, float(p.get("price") or 0)))
        elif side == "sell":
            leg = p.get("leg")
            if leg in potmod.LEG_NAMES:
                tr = trips.get(coid)
                kind = potmod.LEG_NAMES[leg]
            elif leg is None and isinstance(coid, str) and coid.startswith(cfg.client_order_id_prefix):
                kind = potmod.FLATTEN        # a flatten carries its own order id: it closes the oldest open lot
                tr = next((trips[c] for c in order_of if trips[c]["symbol"] == sym and trips[c]["buys"]
                           and trips[c]["qty_sold"] < sum(b[1] for b in trips[c]["buys"]) - EPS), None)
            else:
                continue
            if tr is not None:
                tr["sells"].append((t, q, kind, float(p.get("price") or 0)))
                tr["qty_sold"] += q
    return [trips[c] for c in order_of]


def _excursions(bars, entry_px, stop, start, end):
    """(mfe_r, mae_r) over the bars that start in [start's minute, end], or None when there is no risk or no bar."""
    risk = None if entry_px is None or stop is None else entry_px - stop
    if risk is None or risk <= EPS:
        return None, "no_stop"
    lo_t = start.replace(second=0, microsecond=0)
    seen = [b for b in bars if lo_t <= b[0] <= end]
    if not seen:
        return None, "no_bars"
    hi, lo = max(b[2] for b in seen), min(b[3] for b in seen)
    return (round(max(0.0, hi - entry_px) / risk, 4), round(min(0.0, lo - entry_px) / risk, 4)), None


def _number(x):
    return x if isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) else None


def _trade(tr, bars_of, window_end, miss):
    """One validated TRADE record."""
    coid, sym = tr["coid"], tr["symbol"]
    where = f"trade {coid}"
    bought = sum(b[1] for b in tr["buys"])
    entry_px = (sum(b[1] * b[2] for b in tr["buys"]) / bought) if bought > EPS else None
    first_fill = min((b[0] for b in tr["buys"]), default=None)
    closed = bought > EPS and tr["qty_sold"] >= bought - 1e-6
    kinds = {s[2] for s in tr["sells"]}
    exit_kind = "open" if not closed else (next(iter(kinds)) if len(kinds) == 1 else "other")
    exit_t = max((s[0] for s in tr["sells"]), default=None) if closed else None
    if first_fill is None:
        miss.add(where, "seconds_in_trade", "the entry order has no fill record in the ledger")
    elif not closed:
        miss.add(where, "seconds_in_trade", "the position is not closed in the ledger")
    sec_in = None if first_fill is None or exit_t is None else round((exit_t - first_fill).total_seconds(), 3)
    # decision to order: the decision file's own written_at to the order record
    written = None
    if tr["decision"] is not None:
        d = tr["decision"][1].get("decision")
        written = report.parse_ts(d.get("written_at")) if isinstance(d, dict) else None
    d2o = None if written is None else round((tr["order_t"] - written).total_seconds(), 3)
    if d2o is None:
        miss.add(where, "decision_to_order_seconds", "the decision record has no written_at")
    o2f = None if first_fill is None else round((first_fill - tr["order_t"]).total_seconds(), 3)
    if o2f is None:
        miss.add(where, "order_to_fill_seconds", "the entry order has no fill record in the ledger")
    quote = tr["decision"][1].get("quote") if tr["decision"] is not None else None
    quote = quote if isinstance(quote, dict) else {}
    age = _number(quote.get("quote_age_seconds"))
    if age is None:
        miss.add(where, "quote_age_seconds", "the decision record holds no quote age")
    bid, ask = _number(quote.get("bid")), _number(quote.get("ask"))
    spread = round(ask - bid, 6) if bid is not None and ask is not None and ask >= bid else None
    if spread is None:
        miss.add(where, "spread_at_entry", "the decision record holds no usable bid and ask")
    stop = _number(tr["order"].get("stop_price"))
    if stop is None and tr["decision"] is not None:
        d = tr["decision"][1].get("decision")
        stop = _number(d.get("stop")) if isinstance(d, dict) else None
    mfe = mae = None
    if first_fill is not None:
        bars, why = bars_of(sym)
        if why is None:
            ex, why = _excursions(bars, entry_px, stop, first_fill, exit_t or window_end)
            if ex is not None:
                mfe, mae = ex
        if why is not None:
            why = {"no_stop": "no stop on record for the trade, so R is not defined",
                   "no_bars": "no bar of the symbol covers the time in the trade"}.get(why, why)
            miss.add(where, "mfe_r", why)
            miss.add(where, "mae_r", why)
    else:
        miss.add(where, "mfe_r", "the entry order has no fill record in the ledger")
        miss.add(where, "mae_r", "the entry order has no fill record in the ledger")
    return shapes.validate("trade", {
        "symbol": sym, "client_order_id": coid, "seconds_in_trade": sec_in, "exit_kind": exit_kind, "mfe_r": mfe,
        "mae_r": mae, "quote_age_seconds": age, "decision_to_order_seconds": d2o, "order_to_fill_seconds": o2f,
        "spread_at_entry": spread})


# ---- the passed-over candidates (A9) ---------------------------------------------------------------------------------------

RANGE_END = time(9, 45)            # the opening range is the first three 5-minute bars: 09:30 to 09:45 New York
REWARD_TO_RISK = 2.0               # the skill's target: the entry plus twice the risk
MIN_RISK_PCT = 0.05                # the skill skips a stop within about 0.05% of the entry


def _cent_down(x):
    return math.floor(x * 100 + 1e-9) / 100


def _cent(x):
    return round(x + 1e-12, 2)


def _read_candidates(path, miss):
    """The candidate records of the day's file, in file order; [] (with a why in `miss`) when the file is not there."""
    where = "passed_over"
    p = Path(path)
    if not p.is_file():
        miss.add(where, "passed_over", "no candidates file for the day")
        return []
    try:
        lines = p.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError) as e:
        miss.add(where, "passed_over", f"the candidates file could not be read ({type(e).__name__})")
        return []
    out = []
    for n, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
            if not isinstance(row, dict) or row.get("kind") != "candidate":
                continue                                  # a helper line is not a candidate
            out.append(shapes.validate("candidate", row.get("record")))
        except (ValueError, TypeError, shapes.ShapeError):
            miss.add(f"candidates line {n}", "passed_over", "the line is not a valid candidate record")
    return out


def _first_exit(after, stop, target):
    """(kind, price) of the first of stop, target or flatten over `after` (ascending bars): the stop wins when one bar
    touches both; no touch is a flatten at the last close. Shared by the passed-over and the sold-early records."""
    for b in after:
        if b[3] <= stop:
            return "stop", stop
        if b[2] >= target:
            return "target", target
    return "flatten", after[-1][4]


def _hypothetical(c, bars_of, day, w_start, w_end, miss):
    """One validated PASSED_OVER record for a skipped or refused candidate. Null with a why when it cannot be worked out."""
    sym = c["symbol"]
    where = f"passed_over {sym}"

    def null(why):
        miss.add(where, "result_r", why)
        miss.add(where, "result_pct", why)
        return shapes.validate("passed_over", {"symbol": sym, "hypothetical": True, "exit_kind": "other",
                                               "result_r": None, "result_pct": None, **shapes.candidate_said(c)})
    bars, why = bars_of(sym)
    if why is not None:
        return null(why)
    seen = report.parse_ts(c["seen_utc"])
    if seen is None:
        return null("the candidate's seen time is unreadable")
    o_start = datetime.combine(day, time(9, 30), tzinfo=NY).astimezone(UTC)
    o_end = datetime.combine(day, RANGE_END, tzinfo=NY).astimezone(UTC)
    rng = [b for b in bars if o_start <= b[0] < o_end]
    if not rng:
        return null("no bar of the symbol covers the opening range")
    at = max(seen.replace(second=0, microsecond=0), w_start)
    after = [b for b in bars if at <= b[0] < w_end]
    if not after:
        return null("no bar of the symbol after it was seen, inside the session window")
    entry = after[0][1]
    stop = _cent_down((max(b[2] for b in rng) + min(b[3] for b in rng)) / 2)
    risk = entry - stop
    if risk <= EPS or risk / entry * 100 < MIN_RISK_PCT:
        return null("the rule would not have entered: the stop is not below the entry by enough")
    target = _cent(entry + REWARD_TO_RISK * risk)
    kind, exit_px = _first_exit(after, stop, target)
    return shapes.validate("passed_over", {
        "symbol": sym, "hypothetical": True, "exit_kind": kind, "result_r": round((exit_px - entry) / risk, 4),
        "result_pct": round((exit_px / entry - 1) * 100, 4), **shapes.candidate_said(c)})


# ---- the positions the session sold (ADR-0062 item 3) ---------------------------------------------------------------------------

PAIRED = "by time: the first buy of the pot filled after the sell, not the session's stated intent"


def _trip_result(tr):
    """(usd, r, why) of a round trip of the day: its realized result in dollars and in R (entry fill less the stop)."""
    bought = sum(b[1] for b in tr["buys"])
    if bought <= EPS or tr["qty_sold"] < bought - 1e-6:
        return None, None, "the trade was still open at the day's end (or only partly sold), so it has no result yet"
    cost = sum(b[1] * b[2] for b in tr["buys"])
    usd = sum(s[1] * s[3] for s in tr["sells"]) - cost
    stop = _number(tr["order"].get("stop_price"))
    if stop is None and tr["decision"] is not None:
        d = tr["decision"][1].get("decision")
        stop = _number(d.get("stop")) if isinstance(d, dict) else None
    risk = None if stop is None else cost / bought - stop
    if risk is None or risk <= EPS:
        return round(usd, 2), None, "no stop on record for the trade, so its R is not defined"
    return round(usd, 2), round(usd / (risk * bought), 4), None


def _replacement(sell_t, cash_for, trips):
    """The trade the cash went to, paired by time only."""
    out = {"paired": PAIRED, "cash_for": cash_for if isinstance(cash_for, str) else None, "symbol": None,
           "client_order_id": None, "result_usd": None, "result_r": None, "why": None}
    if sell_t is None:
        out["why"] = "the sell has no fill record, so there is no time to pair a buy by"
        return out
    later = [tr for tr in trips if tr["buys"] and min(b[0] for b in tr["buys"]) > sell_t]
    if not later:
        out["why"] = "no buy of the pot was filled after the sell that day"
        return out
    tr = min(later, key=lambda x: min(b[0] for b in x["buys"]))
    out["symbol"], out["client_order_id"] = tr["symbol"], tr["coid"]
    out["result_usd"], out["result_r"], out["why"] = _trip_result(tr)
    return out


def _sold_row(rec, fills, trips, bars_of, w_end, miss):
    t, p = rec
    coid, sym = p.get("client_order_id"), p.get("symbol")
    if not (isinstance(coid, str) and coid and isinstance(sym, str) and sym):
        miss.add("sold_early", "row", "a sell decision has no readable order id or symbol")
        return None
    where = f"sold_early {coid}"
    mine = fills.get(coid, [])
    qty = sum(f[1] for f in mine)
    sell_t = max((f[0] for f in mine), default=None)
    sell_px = sum(f[1] * f[2] for f in mine) / qty if qty > EPS else None
    avg, stop, target = (_number(p.get(k)) for k in ("avg_entry", "stop", "target"))
    risk = None if avg is None or stop is None or avg - stop <= EPS else avg - stop
    row = {"symbol": sym, "client_order_id": coid, "quantity": qty if qty > EPS else None,
           "sell_time_utc": None if sell_t is None else _iso(sell_t),
           "sell_price": None if sell_px is None else round(sell_px, 4), "realized_usd": None, "realized_r": None,
           "stop": stop, "target": target, "avg_entry": avg, "hypothetical": True, "hypothetical_exit_kind": None,
           "hypothetical_exit_price": None, "hypothetical_usd": None, "hypothetical_r": None}

    def null(fields, why):
        for f in fields:
            miss.add(where, f, why)
    if sell_px is None:
        null(("realized_usd", "realized_r", "hypothetical_usd", "hypothetical_r"),
             "the sell has no fill record in the ledger")
    elif avg is None:
        null(("realized_usd", "realized_r", "hypothetical_usd", "hypothetical_r"),
             "the sell decision holds no readable average entry")
    else:
        row["realized_usd"] = round((sell_px - avg) * qty, 2)
        if risk is None:
            null(("realized_r", "hypothetical_r"), "the sell decision holds no stop below the entry, so R is not defined")
        else:
            row["realized_r"] = round((sell_px - avg) / risk, 4)
        if stop is None or target is None:
            null(("hypothetical_usd", "hypothetical_r"), "the sell decision holds no readable stop and target")
        else:
            bars, why = bars_of(sym)
            after = []
            if why is None:
                start = sell_t.replace(second=0, microsecond=0) + timedelta(minutes=1)   # the sell's own minute is not held
                after = [b for b in bars if start <= b[0] < w_end]
                why = None if after else "no bar of the symbol after the sell, up to the flat-by time"
            if why is not None:
                null(("hypothetical_usd", "hypothetical_r"), why)
            else:
                kind, px = _first_exit(after, stop, target)
                row.update({"hypothetical_exit_kind": kind, "hypothetical_exit_price": px,
                            "hypothetical_usd": round((px - avg) * qty, 2)})
                if risk is not None:
                    row["hypothetical_r"] = round((px - avg) / risk, 4)
    row["replacement"] = _replacement(sell_t, p.get("cash_for"), trips)
    if row["replacement"]["why"] is not None:
        miss.add(where, "replacement", row["replacement"]["why"])
    return row


def _sold_early(records, cfg, day, end, trips, bars_of, w_end, miss):
    """The day's sold-early records, in ledger order. Hypothetical, read only, never raises."""
    sells, fills = [], {}
    try:
        for r in records:
            p = r.get("payload")
            t = report.parse_ts(r.get("ts_utc"))
            if not isinstance(p, dict) or p.get("broker") != cfg.broker or t is None or t > end:
                continue
            if r.get("kind") == "decision" and p.get("action") == "sell" and report.ny_date(t) == day:
                sells.append((t.astimezone(UTC), p))
            elif r.get("kind") == "fill" and p.get("side") == "sell" and isinstance(p.get("client_order_id"), str):
                try:
                    fills.setdefault(p["client_order_id"], []).append(
                        (t.astimezone(UTC), float(p.get("qty")), float(p.get("price"))))
                except (TypeError, ValueError):
                    miss.add("sold_early", "row", "a sell fill record is unreadable")
    except Exception as e:
        miss.add("sold_early", "sold_early", f"the ledger's sells could not be read ({type(e).__name__})")
        return []
    out = []
    for rec in sells:
        try:
            row = _sold_row(rec, fills, trips, bars_of, w_end, miss)
        except Exception as e:
            miss.add("sold_early", "row", f"a sell could not be worked out ({type(e).__name__})")
            continue
        if row is not None:
            out.append(row)
    return out


# ---- the file ------------------------------------------------------------------------------------------------------------

def _close_from(spy_bars):
    """13:00 on an early-close day (SPY's last bar starts before 13:00), else 16:00; None with no bars."""
    if not spy_bars:
        return None
    return time(13, 0) if spy_bars[-1][0].astimezone(NY).time() < time(13, 0) else time(16, 0)


def _read_departures(path, miss):
    """The day's departure records, in file order. A missing file is no departure; a bad line is a `missing` row."""
    if not path.is_file():
        return []
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        miss.add("departures", "departures", f"the departures file could not be read ({type(e).__name__})")
        return []
    out = []
    for n, line in enumerate((x for x in text.splitlines() if x.strip()), 1):
        try:
            obj = json.loads(line)
        except ValueError:
            obj = None
        if dtdepartures.check_line(obj):
            out.append({k: obj[k] for k in dtdepartures.FIELDS})
        else:
            miss.add(f"departures line {n}", "departures", "the line is not a valid departure record")
    return out


def build(records, cfg, day, deps, candidates_path=None, departures_path=None):
    """The day's analytics file as a dict, and the list of figures left null."""
    miss = _Missing()
    end = report.day_end(day)
    session_open = datetime.combine(day, time(9, 30), tzinfo=NY).astimezone(UTC)
    session_end = datetime.combine(day, time(16, 0), tzinfo=NY).astimezone(UTC)
    cache = {}

    def bars_of(symbol):
        if symbol not in cache:
            try:
                cache[symbol] = (_clean_bars(deps.bars(symbol, session_open, session_end)), None)
            except Exception as e:     # a client's message may echo request details: the type only
                cache[symbol] = ([], f"the bars could not be read ({type(e).__name__})")
        return cache[symbol]

    spy, spy_why = bars_of(BENCHMARK)
    close = _close_from(spy) or time(16, 0)
    flat_by = cfg.flat_by_for(close)
    w_start = datetime.combine(day, cfg.entry_open, tzinfo=NY).astimezone(UTC)
    w_end = datetime.combine(day, flat_by, tzinfo=NY).astimezone(UTC)
    trips = _trips(records, cfg, day, end)
    trades = [_trade(tr, bars_of, w_end, miss) for tr in trips]

    inside = [b for b in spy if w_start <= b[0] < w_end]
    if inside and inside[0][1] > 0:
        bench = round((inside[-1][4] / inside[0][1] - 1) * 100, 4)
    else:
        bench = None
        miss.add("day", "benchmark_return_pct", spy_why or "no SPY bar inside the session window")
    ledger_info = {"verified": True, "records": len(records), "path": None}
    rec = report.build(records, cfg, day, now=end, ledger_info=ledger_info)    # the report's own money, one source
    pot_pct = rec["pnl"]["realized_today_pct_of_pot"]
    if pot_pct is None:
        miss.add("day", "pot_return_pct", "the pot could not be computed from the ledger")
    daymeta = shapes.validate("day", {
        "date": day.isoformat(), "window_start_utc": _iso(w_start), "window_end_utc": _iso(w_end),
        "benchmark_symbol": BENCHMARK, "benchmark_return_pct": bench, "pot_return_pct": pot_pct,
        "trades": len(trades)})
    # The passed-over block is worked out last and only appended: it reads no figure above and none above reads it.
    passed = []
    if candidates_path is not None:
        for c in _read_candidates(candidates_path, miss):
            if c["outcome"] in ("skipped", "refused"):
                passed.append(_hypothetical(c, bars_of, day, w_start, w_end, miss))
    departures = _read_departures(departures_path, miss) if departures_path is not None else []
    sold_early = _sold_early(records, cfg, day, end, trips, bars_of, w_end, miss)     # last: it only appends
    return {"schema": SCHEMA, "date": day.isoformat(), "paper_only": True, "trades": trades, "day": daymeta,
            "passed_over": passed, "departures": departures, "sold_early": sold_early,
            "missing": miss.rows}


def _write_atomic(path, text):
    tmp = Path(str(path) + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def run(a, d, env):
    now = d.now()
    day = _day(a, now)
    try:
        cfg = dtconfig.load(d.config_path, d.limits_path)
    except (dtconfig.DayTradeConfigError, OSError) as e:
        return {"ok": False, "error": "config_unreadable", "reason": f"{type(e).__name__}: {e}"[:300]}, 1
    try:
        led = Ledger(a.ledger)
        ok, _bad = led.verify()
        records = list(led) if ok else []
    except Exception as e:
        return {"ok": False, "error": "ledger_unreadable", "error_type": type(e).__name__}, 1
    if not ok:
        return {"ok": False, "error": "ledger_unverified", "ledger": _shown(a.ledger)}, 1
    deps = Deps(now=d.now, bars=d.bars if d.bars is not None else _real_bars(env), config_path=d.config_path,
                limits_path=d.limits_path)
    cdir = Path(a.candidates_dir) if a.candidates_dir else Path(a.out_dir) / "candidates"
    ddir = Path(a.departures_dir) if a.departures_dir else Path(a.out_dir) / "departures"
    rec = build(records, cfg, day, deps, candidates_path=cdir / f"{day.isoformat()}.jsonl",
                departures_path=ddir / f"{day.isoformat()}.jsonl")
    out_dir = Path(a.out_dir) / SUBFOLDER
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{day.isoformat()}.json"
    _write_atomic(path, json.dumps(rec, indent=2, sort_keys=True, allow_nan=False) + "\n")
    return {"ok": True, "outcome": "written", "date": day.isoformat(), "file": _shown(path),
            "trades": len(rec["trades"]), "passed_over": len(rec["passed_over"]), "departures": len(rec["departures"]), "missing": len(rec["missing"])}, 0


@logged("daytrade_analytics", subcommands=())
def main(argv=None, env=None, out=None, deps=None):
    out = sys.stdout if out is None else out
    try:
        a = _parser().parse_args(argv)
        env = os.environ if env is None else env
        d = deps or Deps()
        d = Deps(now=d.now or (lambda: datetime.now(UTC)), bars=d.bars, config_path=d.config_path,
                 limits_path=d.limits_path)
        result, code = run(a, d, env)
    except UsageError as e:
        result, code = {"error": str(e)}, 2
    except Exception as e:     # a client's message may echo request details: the type only
        result, code = {"error": "unexpected error", "error_type": type(e).__name__}, 2
    print(json.dumps(result, allow_nan=False, default=str), file=out)
    return code


if __name__ == "__main__":
    sys.exit(main())

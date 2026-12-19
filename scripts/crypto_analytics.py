"""Each crypto trade's analytics after the day (plan spec 40, chunk 40.7, A11). Read only; no order of any kind.

  python3 scripts/crypto_analytics.py [--date YYYY-MM-DD] [--ledger PATH] [--out-dir DIR]

It reads the crypto pot's ledger (read only; its hash chain is checked first) and the day's one-minute coin bars
(Alpaca's public crypto data, no key), and writes ONE file, `<out-dir>/analytics/<DATE>.json` (default out-dir:
results/cryptotrade, the track's own results folder). DATE is the UTC date, the crypto day. The file is the stock
track's, with the crypto track's own windows and baseline:

  trades   one record per round trip ENTERED on the UTC day (engine.analytics_shapes TRADE): symbol, client_order_id,
           seconds_in_trade, exit_kind (stop, target, flatten, other, or open), mfe_r and mae_r (the furthest the
           one-minute bars went for and against the entry fill, in R = entry fill less the resting stop, on bar prices,
           before fees), quote_age_seconds and spread_at_entry (from the quote the order script recorded with the
           decision), decision_to_order_seconds and order_to_fill_seconds. The round trips, their entry and exit times,
           exit kinds and stops are the day report's own (engine.cryptotrade.report); this script matches them to the
           decision and order records by client order id and works out nothing of its own about money.
  day      the day's record (DAY shape): the session window from the config (session_start to session_end, UTC),
           BTC/USD's return over that window beside the pot's return the same day, and the number of trades. The pot's
           figure is the report's own realized profit and loss of the day (after fees) over the config's pot, the same
           formula the stock track uses.
  passed_over  one record for every candidate of the day's candidates file (results/cryptotrade/candidates/<DATE>.jsonl,
           read only) whose outcome was skipped or refused (PASSED_OVER shape, `hypothetical` always true): what a fixed
           rule would have made on the day's one-minute bars. The rule: enter at the open of the first bar from the
           minute the coin was seen, inside the entry window; stop at the lowest low of the 60 minutes before it;
           target at the entry plus twice the risk; leave at the flat-from time (the config's) at the latest; the stop
           wins when one bar touches both. The figures are after the config's taker fee on both legs (the buy's fee is
           taken in the coin). It is a prompt for a question, never a result: it is in no pot, profit, R average or trade
           count, and `day`, `trades` and the pot figure are the same bytes with or without the candidates file.
  departures  the lines of the day's departures file (results/cryptotrade/departures/<DATE>.jsonl, read only): each is
           {time, step, did, why}, copied as written, in file order. No file is an empty list and no missing row (a day
           with no departure is the usual day); a line that is not a record is left out and has a missing row. They feed
           no figure, rule or limit.
  sold_early  one record for every coin the session sold early with `sell-target --now` on the UTC day (a ledger
           `target_sell` note with `early` true, its sell order and fills): the sale, its result in dollars and R, the
           position's stop and target from its own decision record, what holding it from the minute after the sale to the
           flat-from time would have given on the same bars (stop, target or flatten, the passed-over rule's bar order;
           always `hypothetical: true`), and the first buy the pot filled after the sale on the same UTC day, paired by
           time only (the sale does not say what the cash is for), or null with a why. Dollars and R are after the
           config's taker fee on both legs, one formula for the sale and the what-if. Always present; a day with no early
           sale is an empty list. It feeds no rule, limit, sizing or decision, and no other byte of the file depends on
           it; a record or bars that cannot be read give a null and a `missing` row, never an exception.
  estimates  the day's estimate log (results/cryptotrade/estimates/<DATE>.jsonl, read only; written by crypto_estimate.py,
           which is git-ignored, so this block is how the estimates reach the repo): `recorded` (false, with a why, when
           the day has no estimates file: "not recorded", never a zero a reader could take for a result), `checks` (the
           valid estimate lines), `coins` (the distinct coins estimated), `best_named` (the checks that named a best
           other candidate) and `held`, for each coin estimated its LAST logged line's result so far in dollars and in R
           (null with `unavailable` when that check could not read the price). The weekly review adds the day files up and
           never reads the raw lines. Always present; a line that is not a valid estimate is a `missing` row, never an
           exception. Record-only: it feeds no rule, limit, sizing or decision, and no other byte of the file depends on it.
  shadow  the day's shadow book (results/cryptotrade/shadow/<DATE>.jsonl, read only; written by crypto_shadow.py, git-ignored,
           so this block is how it reaches the repo): what the session would have made by its own judgment alone, free of
           every trading rule, beside what the pot made. Always `hypothetical: true`. `trades` (the shadow buys and sales in
           order), `holdings` (what is still open, each valued at the last one-minute bar close of the UTC day read by
           this script's own bars path, else at its last recorded price, `price_source` saying which), `start_equity_usd`
           (the real pot's equity when the day's book started), `end_equity_usd`, `shadow_result_usd` and
           `shadow_result_pct`, `actual_result_usd` and `actual_result_pct` (the pot's realized profit and loss of the day,
           the report's own figure, over the same starting equity), and `difference_usd` (shadow less actual). The block
           is null when the day has no shadow file, never an error. It feeds no rule, limit, sizing or decision, and no
           other byte of the file depends on it.
  missing  one line for every figure left null: where, which field, and why (a source that was not there).
  fees, notes  the day's fees in dollars (the report's), the taker fee rate used for the hypothetical figures, and the
           notes that say what the numbers are and are not: the shapes have no field for a fee, so it sits beside them.

The file holds no run time: the same ledger and the same bars give the same bytes. It never touches the ledger, writes
nothing outside `<out-dir>/analytics/`, imports no order path and calls no broker. Bars come in through `deps.bars`
(the real one asks Alpaca's public crypto data API, which needs no key). A date inside the sealed window of 2024-12-03
to 2026-12-02 is refused.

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
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import analytics_shapes as shapes  # noqa: E402
from engine.cryptotrade import config as cconfig  # noqa: E402
from engine.cryptotrade import data as cdata  # noqa: E402
from engine.cryptotrade import departures as cdepartures  # noqa: E402
from engine.cryptotrade import pot as potmod  # noqa: E402
from engine.cryptotrade import report  # noqa: E402
from engine.cryptotrade import shadow as shadowmod  # noqa: E402
from engine.cryptotrade.calllog import logged  # noqa: E402
from engine.ledger import Ledger  # noqa: E402

UTC = timezone.utc
SCHEMA = 1
DEFAULT_OUT_DIR = ROOT / "results" / "cryptotrade"                # the crypto track's own results folder
DEFAULT_LEDGER = ROOT / "data" / "cryptotrade" / "ledger.jsonl"   # the file the order script writes (git-ignored)
SUBFOLDER = "analytics"
SHADOW_SUB = "shadow"              # <out-dir>/shadow/<DATE>.jsonl: where crypto_shadow.py appends (git-ignored)
ESTIMATES_SUB = "estimates"        # <out-dir>/estimates/<DATE>.jsonl: where crypto_estimate.py appends (git-ignored)
HOLDOUT = (date(2024, 12, 3), date(2026, 12, 2))                  # sealed: never read or scored
BENCHMARK = "BTC/USD"
EPS = 1e-12
LOOKBACK_MINUTES = 60              # the hypothetical stop: the lowest low of the hour before the coin was seen
REWARD_TO_RISK = 2.0
MIN_RISK_PCT = 0.05                # a stop within about 0.05% of the entry is too tight to enter (as the stock rule)
OUTCOME_TO_EXIT = {"target": "target", "stop": "stop", "flatten": "flatten", "manual": "other", "open": "open"}


class UsageError(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise UsageError(f"usage: {message}")


def _parser():
    ap = _Parser(prog="crypto_analytics.py", description=__doc__.split("\n")[0])
    ap.add_argument("--date", default=None, help="the UTC date (default: today)")
    ap.add_argument("--ledger", default=str(DEFAULT_LEDGER), help="the pot's ledger file (read only)")
    ap.add_argument("--candidates-dir", default=None, help="the day's candidates files (read only; default: the "
                                                           "candidates/ folder beside analytics/)")
    ap.add_argument("--departures-dir", default=None, help="the day's departures files (read only; default: the "
                                                           "departures/ folder beside analytics/)")
    ap.add_argument("--estimates-dir", default=None, help="the day's estimates files (read only; default: the "
                                                          "estimates/ folder beside analytics/)")
    ap.add_argument("--shadow-dir", default=None, help="the day's shadow book files (read only; default: the "
                                                      "shadow/ folder beside analytics/)")
    ap.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR), help="the track's results folder; the file goes in "
                                                                     "its analytics/ subfolder")
    return ap


# ---- the one market-data door ----------------------------------------------------------------------------------------

def _real_bars():   # pragma: no cover - needs alpaca-py and the network (crypto data needs no key)
    """(symbol, start_utc, end_utc) -> [{"time", "open", "high", "low", "close"}] of one-minute coin bars."""
    def bars(symbol, start, end):
        return cdata.bars(symbol, start, end, "1Min")
    return bars


@dataclass
class Deps:
    now: object = None              # () -> aware datetime
    bars: object = None             # (symbol, start_utc, end_utc) -> list of bar dicts (time, open, high, low, close)
    config_path: object = cconfig.CONFIG_PATH
    limits_path: object = cconfig.LIMITS_PATH
    costs_path: object = cconfig.COSTS_PATH


# ---- small helpers -----------------------------------------------------------------------------------------------------

def _iso(t):
    return t.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _shown(path):
    p = Path(path)
    try:
        return p.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return p.name


def _ts(x):
    """An aware UTC datetime from a datetime or an ISO text; None when it has no zone or cannot be read."""
    try:
        t = x if isinstance(x, datetime) else datetime.fromisoformat(str(x).replace("Z", "+00:00"))
    except ValueError:
        return None
    return t.astimezone(UTC) if t.tzinfo else None


def _day(a, now):
    today = now.astimezone(UTC).date()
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
    """Bars (start, open, high, low, close) with a zone-aware time and finite positive prices, ascending."""
    out = []
    for b in rows or ():
        try:
            t = _ts(b["time"])
            o, h, l, c = (float(b[k]) for k in ("open", "high", "low", "close"))
        except (KeyError, TypeError, ValueError):
            continue
        if t is None or not all(math.isfinite(x) for x in (o, h, l, c)) or min(o, h, l, c) <= 0 or h < l:
            continue
        out.append((t, o, h, l, c))
    out.sort(key=lambda x: x[0])
    return out


def _number(x):
    return x if isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) else None


def _num_of(x):
    """A float from a decimal string or number; None when it is neither."""
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


class _Missing:
    """The figures left null, each with its why (kept in the order they were found)."""

    def __init__(self):
        self.rows = []

    def add(self, where, field, why):
        self.rows.append({"where": where, "field": field, "why": why})


# ---- the day's records, matched to the report's round trips --------------------------------------------------------------

def _by_order(records, cfg, end):
    """{client_order_id: (decision, order)}: the ledger's decision and order records of the pot, each as
    (written time, payload). Only the pot's own records, up to `end`."""
    decisions, orders = {}, {}
    for r in records:
        p = r.get("payload")
        t = _ts(r.get("ts_utc"))
        if not isinstance(p, dict) or p.get("broker") != cfg.broker or t is None or t > end:
            continue
        coid = p.get("client_order_id")
        if not coid:
            continue
        if r.get("kind") == "decision":
            decisions[coid] = (t, p)
        elif r.get("kind") == "order":
            orders[coid] = (t, p)
    return decisions, orders


def _first_buy_fill(records, cfg, end):
    """{client_order_id: time of its first buy fill}, from the fill's own filled_at when it has one."""
    out = {}
    for r in records:
        p = r.get("payload")
        if r.get("kind") != "fill" or not isinstance(p, dict) or p.get("broker") != cfg.broker or p.get("side") != "buy":
            continue
        t = _ts(p["filled_at"]) if p.get("filled_at") else _ts(r.get("ts_utc"))
        if t is None or t > end:
            continue
        coid = p.get("client_order_id")
        if coid and (coid not in out or t < out[coid]):
            out[coid] = t
    return out


def _excursions(bars, entry_px, stop, start, end):
    """((mfe_r, mae_r), None) over the bars that start in [start's minute, end], or (None, why)."""
    risk = None if entry_px is None or stop is None else entry_px - stop
    if risk is None or risk <= EPS:
        return None, "no_stop"
    lo_t = start.replace(second=0, microsecond=0)
    seen = [b for b in bars if lo_t <= b[0] <= end]
    if not seen:
        return None, "no_bars"
    hi, lo = max(b[2] for b in seen), min(b[3] for b in seen)
    return (round(max(0.0, hi - entry_px) / risk, 4), round(min(0.0, lo - entry_px) / risk, 4)), None


def _trade(row, decisions, orders, fills, bars_of, day_end, miss):
    """One validated TRADE record from one of the day report's trade rows."""
    coid, sym = row["client_order_id"], row["symbol"]
    where = f"trade {coid}"
    entry_t, exit_t = _ts(row["entry_time"]), _ts(row["exit_time"]) if row["exit_time"] else None
    exit_kind = OUTCOME_TO_EXIT.get(row["outcome"], "other")
    sec_in = None if exit_t is None else round((exit_t - entry_t).total_seconds(), 3)
    if sec_in is None:
        miss.add(where, "seconds_in_trade", "the position is not closed in the ledger")
    dec = decisions.get(coid)
    order = orders.get(coid)
    written = None
    if dec is not None:
        d = dec[1].get("decision")
        written = _ts(d.get("written_at")) if isinstance(d, dict) else None
    d2o = None if written is None or order is None else round((order[0] - written).total_seconds(), 3)
    if d2o is None:
        miss.add(where, "decision_to_order_seconds", "the decision or order record, or its written_at, is not there")
    first_fill = fills.get(coid)
    o2f = None if first_fill is None or order is None else round((first_fill - order[0]).total_seconds(), 3)
    if o2f is not None and o2f < 0:
        o2f = None
        miss.add(where, "order_to_fill_seconds", "the fill's own time is before the order record was written")
    elif o2f is None:
        miss.add(where, "order_to_fill_seconds", "the entry order or its fill is not in the ledger")
    quote = dec[1].get("quote") if dec is not None else None
    quote = quote if isinstance(quote, dict) else {}
    qt = _ts(quote.get("time")) if quote.get("time") else None
    age = None if dec is None or qt is None else round((dec[0] - qt).total_seconds(), 3)
    if age is None:
        miss.add(where, "quote_age_seconds", "the decision record holds no quote time")
    bid, ask = _num_of(quote.get("bid")), _num_of(quote.get("ask"))
    spread = round(ask - bid, 8) if bid is not None and ask is not None and ask >= bid else None
    if spread is None:
        miss.add(where, "spread_at_entry", "the decision record holds no usable bid and ask")
    mfe = mae = None
    bars, why = bars_of(sym)
    if why is None:
        ex, why = _excursions(bars, _number(row["entry_price"]), _number(row["stop"]), entry_t, exit_t or day_end)
        if ex is not None:
            mfe, mae = ex
    if why is not None:
        why = {"no_stop": "no stop on record for the trade, so R is not defined",
               "no_bars": "no bar of the coin covers the time in the trade"}.get(why, why)
        miss.add(where, "mfe_r", why)
        miss.add(where, "mae_r", why)
    return shapes.validate("trade", {
        "symbol": sym, "client_order_id": coid, "seconds_in_trade": sec_in, "exit_kind": exit_kind, "mfe_r": mfe,
        "mae_r": mae, "quote_age_seconds": age, "decision_to_order_seconds": d2o, "order_to_fill_seconds": o2f,
        "spread_at_entry": spread})


# ---- the passed-over candidates ------------------------------------------------------------------------------------------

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


def _hypothetical(c, cfg, bars_of, day, miss):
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
    seen = _ts(c["seen_utc"])
    if seen is None:
        return null("the candidate's seen time is unreadable")
    first = datetime.combine(day, cfg.session_start, tzinfo=UTC)
    last = datetime.combine(day, cfg.last_entry, tzinfo=UTC)
    flat = datetime.combine(day, cfg.flat_from, tzinfo=UTC)
    at = seen.replace(second=0, microsecond=0)
    if not first <= at < last:
        return null("the coin was seen outside the entry window, where the rule enters nothing")
    back = [b for b in bars if at - timedelta(minutes=LOOKBACK_MINUTES) <= b[0] < at]
    if not back:
        return null("no bar of the coin in the hour before it was seen")
    after = [b for b in bars if at <= b[0] < flat]
    if not after:
        return null("no bar of the coin after it was seen, before the flat-from time")
    entry = after[0][1]
    stop = min(b[3] for b in back)
    risk = entry - stop
    if risk <= EPS or risk / entry * 100 < MIN_RISK_PCT:
        return null("the rule would not have entered: the stop is not below the entry by enough")
    target = entry + REWARD_TO_RISK * risk
    kind, exit_px = _first_exit(after, stop, target)
    keep = (1 - cfg.fee_taker_bps / 10000) ** 2       # the buy's fee is taken in the coin, the sell's from the proceeds
    pnl = keep * exit_px - entry                      # per coin bought, after both fees
    return shapes.validate("passed_over", {
        "symbol": sym, "hypothetical": True, "exit_kind": kind, "result_r": round(pnl / risk, 4),
        "result_pct": round(pnl / entry * 100, 4), **shapes.candidate_said(c)})


# ---- the coins the session sold early (spec 37, A?cpt-sold-early) ------------------------------------------------------------

PAIRED = "by time: the first buy of the pot filled after the sale, not the session's stated intent"


def _replacement(sell_t, day, rows):
    """The first buy the pot filled after the sale on the same UTC day (a round trip's entry), paired by time only."""
    out = {"paired": PAIRED, "symbol": None, "client_order_id": None, "result_usd": None, "result_r": None, "why": None}
    if sell_t is None:
        out["why"] = "the sale has no time to pair a buy by"
        return out
    later = []
    for r in rows:
        t = _ts(r.get("entry_time"))
        if t is not None and t.date() == day and t > sell_t:
            later.append((t, r))
    if not later:
        out["why"] = "no buy of the pot was filled after the sale that day"
        return out
    r = min(later, key=lambda x: x[0])[1]
    out["symbol"], out["client_order_id"] = r.get("symbol"), r.get("client_order_id")
    if r.get("outcome") == "open":
        out["why"] = "the trade was still open at the day's end, so it has no result yet"
    else:
        out["result_usd"], out["result_r"] = _number(r.get("pnl_usd")), _number(r.get("r_multiple"))
        if out["result_usd"] is None:
            out["why"] = "the trade has no result in the day report"
        elif out["result_r"] is None:
            out["why"] = "no stop on record for the trade, so its R is not defined"
    return out


def _held_row(rows, sym, sell_t):
    """The day report's round trip of `sym` the sale was made from: the latest entered at or before the sale and not
    closed before it. None when there is none."""
    mine = []
    for r in rows:
        et, xt = _ts(r.get("entry_time")), _ts(r.get("exit_time")) if r.get("exit_time") else None
        if r.get("symbol") == sym and et is not None and et <= sell_t and (xt is None or xt >= sell_t):
            mine.append((et, r))
    return max(mine, key=lambda x: x[0])[1] if mine else None


def _sold_row(rec, fills, rows, decisions, cfg, day, bars_of, flat, miss):
    t, p = rec
    coid, sym = p.get("client_order_id"), p.get("symbol")
    if not (isinstance(coid, str) and coid and isinstance(sym, str) and sym):
        miss.add("sold_early", "row", "an early-sale record has no readable order id or symbol")
        return None
    where = f"sold_early {coid}"
    mine = fills.get(coid, [])
    qty = sum(f[1] for f in mine)
    sell_t = max((f[0] for f in mine), default=None)
    sell_px = sum(f[1] * f[2] for f in mine) / qty if qty > EPS else None
    row = {"symbol": sym, "client_order_id": coid, "quantity": round(qty, 12) if qty > EPS else None,
           "sell_time_utc": None if sell_t is None else _iso(sell_t),
           "sell_price": None if sell_px is None else round(sell_px, 8), "realized_usd": None, "realized_r": None,
           "stop": None, "target": None, "avg_entry": None, "hypothetical": True, "hypothetical_exit_kind": None,
           "hypothetical_exit_price": None, "hypothetical_usd": None, "hypothetical_r": None}

    def null(fields, why):
        for f in fields:
            miss.add(where, f, why)
    figs = ("realized_usd", "realized_r", "hypothetical_usd", "hypothetical_r")
    held = None if sell_t is None else _held_row(rows, sym, sell_t)
    if sell_px is None:
        null(figs, "the sale has no fill record in the ledger")
    elif held is None:
        null(figs, "no round trip of the coin in the day report was open at the sale")
    else:
        avg = _number(held.get("entry_price"))
        dec = decisions.get(held.get("client_order_id"))
        d = dec[1].get("decision") if dec is not None else None
        stop, target = (_num_of(d.get(k)) for k in ("stop", "target")) if isinstance(d, dict) else (None, None)
        row.update({"avg_entry": avg, "stop": stop, "target": target})
        keep = 1 - cfg.fee_taker_bps / 10000
        risk = None if avg is None or stop is None or avg - stop <= EPS else avg - stop

        def usd(px):
            return round(qty * (px * keep - avg / keep), 2)

        def r_of(px):
            return None if risk is None else round((px * keep * keep - avg) / risk, 4)
        if avg is None:
            null(figs, "the day report holds no entry price for the trade")
        else:
            row["realized_usd"], row["realized_r"] = usd(sell_px), r_of(sell_px)
            if risk is None:
                null(("realized_r", "hypothetical_r"), "no readable stop below the entry in the decision, so R is not defined")
            if stop is None or target is None:
                null(("hypothetical_usd", "hypothetical_r"), "the position's decision holds no readable stop and target")
            else:
                bars, why = bars_of(sym)
                after = []
                if why is None:
                    start = sell_t.replace(second=0, microsecond=0) + timedelta(minutes=1)   # the sale's own minute is not held
                    after = [b for b in bars if start <= b[0] < flat]
                    why = None if after else "no bar of the coin after the sale, up to the flat-from time"
                if why is not None:
                    null(("hypothetical_usd", "hypothetical_r"), why)
                else:
                    kind, px = _first_exit(after, stop, target)
                    row.update({"hypothetical_exit_kind": kind, "hypothetical_exit_price": px,
                                "hypothetical_usd": usd(px), "hypothetical_r": r_of(px)})
    row["replacement"] = _replacement(sell_t, day, rows)
    if row["replacement"]["why"] is not None:
        miss.add(where, "replacement", row["replacement"]["why"])
    return row


def _sold_early(records, cfg, day, end, trade_rows, decisions, bars_of, flat, miss):
    """The day's sold-early records, in ledger order. Hypothetical, read only, never raises."""
    sells, fills = [], {}
    try:
        for r in records:
            p = r.get("payload")
            t = _ts(r.get("ts_utc"))
            if not isinstance(p, dict) or p.get("broker") != cfg.broker or t is None or t > end:
                continue
            if potmod.record_kind(r) == "target_sell" and p.get("early") is True and t.date() == day:
                sells.append((t, p))
            elif r.get("kind") == "fill" and p.get("side") == "sell" and isinstance(p.get("client_order_id"), str):
                ft = _ts(p["filled_at"]) if p.get("filled_at") else t
                q, px = _num_of(p.get("qty")), _num_of(p.get("price"))
                if ft is None or q is None or px is None:
                    miss.add("sold_early", "row", "a sell fill record is unreadable")
                else:
                    fills.setdefault(p["client_order_id"], []).append((ft, q, px))
    except Exception as e:
        miss.add("sold_early", "sold_early", f"the ledger's sales could not be read ({type(e).__name__})")
        return []
    out = []
    for rec in sells:
        try:
            row = _sold_row(rec, fills, trade_rows, decisions, cfg, day, bars_of, flat, miss)
        except Exception as e:
            miss.add("sold_early", "row", f"a sale could not be worked out ({type(e).__name__})")
            continue
        if row is not None:
            out.append(row)
    return out


# ---- the estimates (37.15) -----------------------------------------------------------------------------------------------

def _plain_number(x):
    return x is None or (isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x))


def _estimate_ok(row):
    """True when a line of the estimates file is one the script wrote: kind estimate, held rows with a symbol and
    numbers or null for the two results, a best that is an object."""
    if not isinstance(row, dict) or row.get("kind") != "estimate" or row.get("estimate") is not True \
            or not isinstance(row.get("at_utc"), str) or not isinstance(row.get("best"), dict) \
            or not isinstance(row.get("held"), list):
        return False
    sym = row["best"].get("symbol")
    if sym is not None and not isinstance(sym, str):
        return False
    return all(isinstance(h, dict) and isinstance(h.get("symbol"), str) and _plain_number(h.get("result_usd"))
               and _plain_number(h.get("result_r")) and (h.get("unavailable") is None
                                                         or isinstance(h.get("unavailable"), str)) for h in row["held"])


def _estimates(path, miss):
    """The day's estimates block. Read only, never raises; a bad line is a missing row, and a file that is not there
    is `recorded` false (a reader shows it as not recorded, not as zero)."""
    out = {"recorded": False, "checks": 0, "coins": 0, "best_named": 0, "held": [], "why": None,
           "note": "A record only: the session's own estimate on the latest trade price, after the sell fee. It feeds "
                   "no rule and no limit, and the session acts on none of it."}
    if path is None or not Path(path).is_file():
        out["why"] = "no estimates file for the day"
        return out
    try:
        lines = Path(path).read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError) as e:
        miss.add("estimates", "estimates", f"the estimates file could not be read ({type(e).__name__})")
        out["why"] = "no estimates file for the day that could be read"
        return out
    out["recorded"] = True
    last = {}
    for n, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except ValueError:
            row = None
        if not _estimate_ok(row):
            miss.add(f"estimates line {n}", "estimates", "the line is not a valid estimate record")
            continue
        out["checks"] += 1
        if row["best"].get("symbol"):
            out["best_named"] += 1
        for h in row["held"]:
            last[h["symbol"]] = {"symbol": h["symbol"], "at_utc": row["at_utc"], "result_usd": h.get("result_usd"),
                                 "result_r": h.get("result_r"), "unavailable": h.get("unavailable")}
    out["held"] = [last[k] for k in sorted(last)]
    out["coins"] = len(out["held"])
    return out


# ---- the shadow book (37.17) ---------------------------------------------------------------------------------------------

SHADOW_NOTE = ("paper-on-paper: shadow fills at the last price with the taker fee, no spread or slippage; one day shows "
               "nothing about skill")


def _shadow(path, bars_of, actual_usd, miss):
    """The day's shadow block, or None when the day has no shadow file. Read only, never raises: a file that cannot be
    read is None with a `missing` row. Open holdings are valued at the last one-minute bar close of the day (this
    script's own bars path), else at the last price the book recorded."""
    if path is None or not Path(path).is_file():
        return None
    try:
        state = shadowmod.replay([json.loads(x) for x in Path(path).read_text(encoding="utf-8").splitlines() if x.strip()])
        if not state.started:
            raise shadowmod.ShadowError("no start line")
        prices = {}
        for sym in state.holdings:
            bars, _why = bars_of(sym)
            if bars:
                prices[sym] = Decimal(str(bars[-1][4]))
        eq, rows = shadowmod.equity(state, prices)
    except Exception as e:     # the type only
        miss.add("shadow", "shadow", f"the shadow file could not be read ({type(e).__name__})")
        return None
    start = state.start_cash
    res = eq - start
    act = None if actual_usd is None else Decimal(str(actual_usd))

    def f(x, nd):
        return None if x is None else round(float(x), nd)
    return {
        "recorded": True, "hypothetical": True, "start_equity_usd": f(start, 2), "start_at": state.start_at,
        "trades": [{"at_utc": t.get("at_utc"), "kind": t["kind"], "symbol": t["symbol"], "qty": f(t["qty"], 9),
                    "price": f(t["price"], 8), "fee_usd": f(t["fee_usd"], 4), "reason": t.get("reason")}
                   for t in state.trades],
        "holdings": [{"symbol": r["symbol"], "qty": f(r["qty"], 9), "avg_cost": f(r["avg_cost"], 8),
                      "price": f(r["price"], 8),
                      "price_source": "last_bar_close" if r["price_source"] == "latest" else "last_recorded",
                      "value_usd": f(r["value"], 2)} for r in rows],
        "end_equity_usd": f(eq, 2), "shadow_result_usd": f(res, 2), "shadow_result_pct": f(res / start * 100, 4),
        "actual_result_usd": f(act, 2), "actual_result_pct": f(None if act is None else act / start * 100, 4),
        "difference_usd": f(None if act is None else res - act, 2),
        "valuation": "open shadow holdings are valued at the last one-minute bar close of the UTC day this script reads "
                     "(price_source last_bar_close), else at the last price the book recorded (last_recorded)",
        "note": SHADOW_NOTE}


# ---- the departures ------------------------------------------------------------------------------------------------------

def _read_departures(path, miss):
    """The day's departure records, in file order. A missing file is no departure; a bad line is a `missing` row."""
    path = Path(path)
    if not path.is_file():
        return []
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        miss.add("departures", "departures", f"the departures file could not be read ({type(e).__name__})")
        return []
    out = []
    for n, raw in enumerate(text.splitlines(), 1):
        if not raw.strip():
            continue
        try:
            obj = json.loads(raw)
        except ValueError:
            obj = None
        if cdepartures.check_line(obj):
            out.append({k: obj[k] for k in cdepartures.FIELDS})
        else:
            miss.add(f"departures line {n}", "departures", "the line is not a valid departure record")
    return out


# ---- the file ------------------------------------------------------------------------------------------------------------

def build(records, cfg, day, deps, candidates_path=None, estimates_path=None, shadow_path=None,
          departures_path=None):
    """The day's analytics file as a dict, and the list of figures left null."""
    miss = _Missing()
    day_start = datetime.combine(day, time.min, tzinfo=UTC)
    day_end = day_start + timedelta(days=1) - timedelta(microseconds=1)
    w_start = datetime.combine(day, cfg.session_start, tzinfo=UTC)
    w_end = datetime.combine(day, cfg.session_end, tzinfo=UTC)
    cache = {}

    def bars_of(symbol):
        if symbol not in cache:
            try:
                cache[symbol] = (_clean_bars(deps.bars(symbol, day_start, day_start + timedelta(days=1))), None)
            except Exception as e:     # a client's message may echo request details: the type only
                cache[symbol] = ([], f"the bars could not be read ({type(e).__name__})")
        return cache[symbol]

    # the day report's own code works the round trips and the money; the account is never read (broker_orders=None)
    rep = report.build_report(records, cfg, day, {}, {}, {}, None)
    decisions, orders = _by_order(records, cfg, day_end)
    fills = _first_buy_fill(records, cfg, day_end)
    rows = [r for r in rep["trades"] if _ts(r["entry_time"]).date() == day]
    trades = [_trade(r, decisions, orders, fills, bars_of, day_end, miss) for r in rows]

    bars, why = bars_of(BENCHMARK)
    inside = [b for b in bars if w_start <= b[0] < w_end]
    if inside:
        bench = round((inside[-1][4] / inside[0][1] - 1) * 100, 4)
    else:
        bench = None
        miss.add("day", "benchmark_return_pct", why or "no BTC/USD bar inside the session window")
    realized = rep["pot"]["realized_today"]
    pot_pct = None if realized is None else round(realized / cfg.pot_usd * 100, 6)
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
                passed.append(_hypothetical(c, cfg, bars_of, day, miss))
    departures = _read_departures(departures_path, miss) if departures_path is not None else []
    flat = datetime.combine(day, cfg.flat_from, tzinfo=UTC)
    sold_early = _sold_early(records, cfg, day, day_end, rep["trades"], decisions, bars_of, flat, miss)   # last: it only appends
    estimates = _estimates(estimates_path, miss)       # after all: it reads the estimates file only and only appends
    shadow = _shadow(shadow_path, bars_of, realized, miss)       # last: it reads the shadow file only and only appends
    return {"schema": SCHEMA, "date": day.isoformat(), "paper_only": True, "trades": trades, "day": daymeta,
            "passed_over": passed, "departures": departures, "sold_early": sold_early, "estimates": estimates, "shadow": shadow, "missing": miss.rows,
            "fees": {"usd": rep["fees"]["usd"], "taker_bps": cfg.fee_taker_bps},
            "notes": ["pot_return_pct is the report's realized profit and loss of the UTC day, after fees, over the "
                      "config's pot; benchmark_return_pct is BTC/USD from the first one-minute open to the last close "
                      "inside the session window. They sit beside each other, not like for like.",
                      "mfe_r and mae_r are on bar prices, before fees. A passed_over figure is hypothetical, after the "
                      "config's taker fee on both legs, and is in no pot, profit, R average or trade count."]}


def _write_atomic(path, text):
    tmp = Path(str(path) + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def run(a, d):
    now = d.now()
    day = _day(a, now)
    try:
        cfg = cconfig.load(d.config_path, d.limits_path, d.costs_path)
    except (cconfig.CryptoTradeConfigError, OSError) as e:
        return {"ok": False, "error": "config_unreadable", "reason": f"{type(e).__name__}: {e}"[:300]}, 1
    try:
        led = Ledger(a.ledger)
        ok, _bad = led.verify()
        records = list(led) if ok else []
    except Exception as e:
        return {"ok": False, "error": "ledger_unreadable", "error_type": type(e).__name__}, 1
    if not ok:
        return {"ok": False, "error": "ledger_unverified", "ledger": _shown(a.ledger)}, 1
    deps = Deps(now=d.now, bars=d.bars if d.bars is not None else _real_bars(), config_path=d.config_path,
                limits_path=d.limits_path, costs_path=d.costs_path)
    cdir = Path(a.candidates_dir) if a.candidates_dir else Path(a.out_dir) / "candidates"
    ddir = Path(a.departures_dir) if a.departures_dir else Path(a.out_dir) / "departures"
    edir = Path(a.estimates_dir) if a.estimates_dir else Path(a.out_dir) / ESTIMATES_SUB
    sdir = Path(a.shadow_dir) if a.shadow_dir else Path(a.out_dir) / SHADOW_SUB
    try:
        rec = build(records, cfg, day, deps, candidates_path=cdir / f"{day.isoformat()}.jsonl",
                    estimates_path=edir / f"{day.isoformat()}.jsonl", shadow_path=sdir / f"{day.isoformat()}.jsonl",
                    departures_path=ddir / f"{day.isoformat()}.jsonl")
    except Exception as e:     # a record the pot cannot make sense of: named by its type only
        return {"ok": False, "error": "pot_unreadable", "error_type": type(e).__name__}, 1
    out_dir = Path(a.out_dir) / SUBFOLDER
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{day.isoformat()}.json"
    _write_atomic(path, json.dumps(rec, indent=2, sort_keys=True, allow_nan=False) + "\n")
    return {"ok": True, "outcome": "written", "date": day.isoformat(), "file": _shown(path),
            "trades": len(rec["trades"]), "passed_over": len(rec["passed_over"]), "departures": len(rec["departures"]), "estimates": rec["estimates"]["checks"], "shadow": rec["shadow"] is not None, "missing": len(rec["missing"])}, 0


@logged("crypto_analytics", subcommands=())
def main(argv=None, env=None, out=None, deps=None):
    out = sys.stdout if out is None else out
    try:
        a = _parser().parse_args(argv)
        d = deps or Deps()
        d = Deps(now=d.now or (lambda: datetime.now(UTC)), bars=d.bars, config_path=d.config_path,
                 limits_path=d.limits_path, costs_path=d.costs_path)
        result, code = run(a, d)
    except UsageError as e:
        result, code = {"error": str(e)}, 2
    except Exception as e:     # a client's message may echo request details: the type only
        result, code = {"error": "unexpected error", "error_type": type(e).__name__}, 2
    print(json.dumps(result, allow_nan=False, default=str), file=out)
    return code


if __name__ == "__main__":
    sys.exit(main())

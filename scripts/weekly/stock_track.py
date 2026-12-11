"""The stock day trader's week, worked from its own ledger records (plan 38, chunk 38.3, A3).

Read only. It is handed the pot's ledger records (already read and chain-checked by scripts/weekly_review.py) and
returns the week's figures. Every figure that is an amount of money comes from engine/daytrade/pot.py (the pot's
own state) or engine/daytrade/report.py (the same code that writes the day's record), so the week agrees with
the day report's records for the same days by construction; tests/test_weekly_review.py compares them.

This file is kept out of scripts/weekly_review.py on purpose: tests/test_daytrade_isolation.py keeps every file that
sits directly in scripts/ and engine/ from naming the day-trading track. The names live here, one folder down.

No write function of the ledger is imported. Nothing here sends, cancels or changes an order.
"""
import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from engine.daytrade import config as dtconfig
from engine.daytrade import pot as potmod
from engine.daytrade import report

UTC = timezone.utc
NY = ZoneInfo("America/New_York")
EPS = 1e-9
TAGS = ("earnings", "other", "none")
TAG_RE = re.compile(r"^\s*catalyst:\s*(earnings|other|none)\b", re.I)
SESSION_KINDS = ("decision", "order", "fill", "refusal")


def branch_and_path(cfg=None):
    """(branch, path in that branch) of the pot's ledger: the branch is the config's, never retyped."""
    cfg = cfg or dtconfig.load()
    return cfg.ledger_branch, "ledger.jsonl"


def load_config():
    return dtconfig.load()


def _ts(r):
    try:
        t = datetime.fromisoformat(str(r.get("ts_utc")).replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=UTC)


def _mine(r, cfg):
    p = r.get("payload")
    return isinstance(p, dict) and p.get("broker") == cfg.broker


def _codes(p):
    codes = p.get("codes")
    if isinstance(codes, list) and codes:
        return [str(c) for c in codes]
    return [f"adapter:{p.get('source') or 'unknown'}"]


def _entry_id(c, buys):
    """The client order id of the entry a closed trade belongs to. A bracket exit carries the entry's id; a flatten
    sell carries its own, so the entry is then the latest buy order of that symbol sent before the exit."""
    if c.get("client_order_id") in buys["by_id"]:
        return c["client_order_id"]
    before = [(t, i) for t, sym, i in buys["rows"] if sym == c["symbol"] and t <= c["ts_utc"]]
    return max(before)[1] if before else None


def _r_multiple(c, decisions, buys):
    """(exit - average entry) / (decision's entry - decision's stop) for one closed trade; None when the decision's
    entry and stop are not both on record or the risk is not above zero."""
    d = decisions.get(_entry_id(c, buys)) or {}
    entry, stop = d.get("entry"), d.get("stop")
    if isinstance(entry, bool) or isinstance(stop, bool) or not isinstance(entry, (int, float)) \
            or not isinstance(stop, (int, float)) or entry - stop <= EPS:
        return None
    return (c["exit"] - c["entry"]) / (entry - stop)


def figures(records, cfg, from_utc, to_utc, due_days):
    """The week [from_utc, to_utc) for the pot. `due_days` is the list of weekday dates (YYYY-MM-DD) a session was due.
    Raises potmod.PotError (or any error from the pot) when the records cannot be worked; the caller makes that a
    no_record."""
    s0 = potmod.compute(records, cfg, from_utc - timedelta(microseconds=1))
    s1 = potmod.compute(records, cfg, to_utc - timedelta(microseconds=1))
    in_week = [r for r in records if _mine(r, cfg) and (t := _ts(r)) is not None and from_utc <= t < to_utc]
    refused = {r["payload"].get("client_order_id") for r in records
               if _mine(r, cfg) and r.get("kind") == "refusal" and r["payload"].get("client_order_id")}
    decisions = {r["payload"].get("client_order_id"): r["payload"].get("decision") for r in records
                 if _mine(r, cfg) and r.get("kind") == "decision" and isinstance(r["payload"].get("decision"), dict)}

    # sessions run: New York dates with a decision, order, fill, refusal or dry run in the week
    run_days = set()
    for r in in_week:
        p = r["payload"]
        if r.get("kind") in SESSION_KINDS or (r.get("kind") == "note" and p.get("msg") == "dry_run"):
            run_days.add(_ts(r).astimezone(NY).date())
    day_recs = {}
    for day in sorted(run_days):
        day_recs[day.isoformat()] = report.build(
            records, cfg, day, now=report.day_end(day),
            ledger_info={"verified": True, "records": len(records), "path": None})

    realized = sum(d["pnl"]["realized_today"] or 0.0 for d in day_recs.values())
    entries = sum(d["trades"]["entries"] for d in day_recs.values())
    exits = sum(d["trades"]["exits"] for d in day_recs.values())
    wins = sum(d["trades"]["wins"] for d in day_recs.values())
    losses = sum(d["trades"]["losses"] for d in day_recs.values())
    by_code = {}
    for d in day_recs.values():
        for k, v in d["refusals_by_code"].items():
            by_code[k] = by_code.get(k, 0) + v
    closed = [c for d in day_recs.values() for c in d["trades"]["closed"]]

    buys = {"rows": [(r["ts_utc"], (r["payload"].get("order") or {}).get("symbol"), r["payload"].get("client_order_id"))
                     for r in records if _mine(r, cfg) and r.get("kind") == "order"
                     and (r["payload"].get("order") or {}).get("side") == "buy"]}
    buys["by_id"] = {i for _t, _s, i in buys["rows"]}

    # entries by catalyst tag (the decision's reason starts "catalyst: earnings|other|none")
    tags = {t: {"trades": 0, "realized_usd": 0.0} for t in (*TAGS, "untagged")}
    tag_of = {}
    for r in in_week:
        p = r["payload"]
        if r.get("kind") == "order" and (p.get("order") or {}).get("side") == "buy" \
                and p.get("client_order_id") not in refused:
            m = TAG_RE.match(str((decisions.get(p.get("client_order_id")) or {}).get("reason") or ""))
            tag = m.group(1).lower() if m else "untagged"
            tag_of[p.get("client_order_id")] = tag
            tags[tag]["trades"] += 1
    for c in closed:
        t = tags[tag_of.get(_entry_id(c, buys), "untagged")]
        t["realized_usd"] += c["pnl"]
    for t in tags.values():
        t["realized_usd"] = round(t["realized_usd"], 6)

    rs = [x for x in (_r_multiple(c, decisions, buys) for c in closed) if x is not None]
    if rs:
        avg_r = {"value": round(sum(rs) / len(rs), 6), "trades_counted": len(rs), "why": None}
    else:
        avg_r = {"value": None, "trades_counted": 0,
                 "why": "no closed trade with a decision that holds both an entry and a stop" if closed
                 else "no closed trade in the week"}

    flat = [d for d, rec in day_recs.items() if rec["pot"].get("ok") and not rec["pot"]["positions"]]
    start, end = s0.equity, s1.equity
    return {
        "pot": {"equity_start_usd": round(start, 6), "equity_end_usd": round(end, 6),
                "pnl_usd": round(end - start, 6),
                "pnl_pct": round((end - start) / start * 100, 6) if start > 0 else None,
                "realized_usd": round(realized, 6), "equity_basis_end": s1.equity_basis,
                "pot_usd": s1.pot_usd, "open_positions_end": [p.symbol for p in s1.positions],
                "note": "Equity values an open position at its stop when no mark is given (conservative)."},
        "trades": {"entries": entries, "round_trips": exits, "wins": wins, "losses": losses,
                   "flat": exits - wins - losses,
                   "note": "A round trip is one closing sell fill; a bracket that fills in parts counts each part."},
        "average_r": avg_r,
        "refusals_by_code": dict(sorted(by_code.items())),
        "trades_by_catalyst": tags,
        "days_flat_at_close": {"count": len(flat), "of_sessions_run": len(day_recs), "dates": flat},
        "sessions": {"run": len(day_recs), "due": len(due_days), "run_dates": sorted(day_recs),
                     "due_dates": list(due_days),
                     "missed_dates": [d for d in due_days if d not in day_recs],
                     "note": "Due = every Monday to Friday of the week; no exchange calendar is read, so a "
                             "market holiday shows as missed."},
    }

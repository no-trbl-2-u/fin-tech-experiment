"""The crypto trader's week, worked from its own ledger records (plan 38, chunk 38.4, A4).

Read only. It is handed the pot's ledger records (already read and chain-checked by scripts/weekly_review.py) and
returns the week's figures: the same ones as the stock day trader's (pot equity at the start and end of the week, profit
and loss, trades, wins, losses, average R, refusals by reason, days flat, sessions run) plus the fees paid. Every
amount of money comes from engine/cryptotrade/pot.py (the pot's own state) or engine/cryptotrade/report.py (the code
that writes the day's report), so the week agrees with the day reports for the same days by construction.

This is the only file outside the crypto track that names the crypto pot (a named exception in
tests/test_crypto_trade_isolation.py: owner, 2026-12-11, plan 38 chunk 38.4, ADR-0059). The names live here so that
scripts/weekly_review.py stays free of them.

No write function of the ledger is imported, no file is opened for writing, and no broker is called: the day report
is built with broker_orders=None, and no price series is fetched (marks, SPY and BTC closes are left empty, so an
open coin is valued at its resting stop, the conservative figure). Nothing here sends, cancels or changes an order.
"""
from datetime import datetime, time, timedelta, timezone

from engine.cryptotrade import config as cconfig
from engine.cryptotrade import pot as potmod
from engine.cryptotrade import report

UTC = timezone.utc
SESSION_KINDS = ("decision", "order", "fill", "refusal")   # a dry run is not a session: it is dated apart (CDT-0001)


def branch_and_path(cfg=None):
    """(branch, path in that branch) of the pot's ledger: the branch is the config's, never retyped. The file sits at
    the root of the branch (checked on origin/crypto-ledger, 2026-12-11)."""
    cfg = cfg or cconfig.load()
    return cfg.ledger_branch, "ledger.jsonl"


def load_config():
    return cconfig.load()


def _ts(r):
    try:
        t = datetime.fromisoformat(str(r.get("ts_utc")))
    except ValueError:
        return None
    return t if t.tzinfo else None     # the pot refuses a time with no zone, so there is no guess at one here


def _mine(r, cfg):
    p = r.get("payload")
    return isinstance(p, dict) and p.get("broker") == cfg.broker


def _num(x, n=6):
    return None if x is None else round(float(x), n)


def figures(records, cfg, from_utc, to_utc, due_days):
    """The week [from_utc, to_utc) for the pot. `due_days` is the list of UTC dates (YYYY-MM-DD) a session was due.
    Raises potmod.CryptoPotError (or any error from the pot) when the records cannot be worked; the caller makes that
    a no_record."""
    s0 = potmod.compute(records, cfg, from_utc - timedelta(microseconds=1))
    s1 = potmod.compute(records, cfg, to_utc - timedelta(microseconds=1))

    # one day report for each UTC day of the week (broker_orders=None: the account is never read)
    days = [from_utc.date() + timedelta(days=k) for k in range((to_utc.date() - from_utc.date()).days)]
    day_recs, entries = {}, 0
    for day in days:
        day_recs[day.isoformat()] = report.build_report(records, cfg, day, {}, {}, {}, None)
        entries += potmod.compute(records, cfg, datetime.combine(day, time.max, tzinfo=UTC)).trades_today

    # sessions run: UTC dates with a decision, order, fill or refusal in the week; a dry run alone is not one
    run_days = set()
    for r in records:
        t = _ts(r)
        if _mine(r, cfg) and t is not None and from_utc <= t < to_utc and potmod.record_kind(r) in SESSION_KINDS:
            run_days.add(t.astimezone(UTC).date().isoformat())

    # each round trip once: an open trade is on every later day's report, so the latest copy of a row is kept
    rows = {}
    for key in sorted(day_recs):
        for t in day_recs[key]["trades"]:
            rows[(t["client_order_id"], t["entry_time"])] = t
    closed = [t for t in rows.values() if t["outcome"] != "open" and t["exit_time"] is not None
              and from_utc <= datetime.fromisoformat(t["exit_time"]) < to_utc]
    wins = sum(1 for t in closed if t["pnl_usd"] is not None and t["pnl_usd"] > 0)
    losses = sum(1 for t in closed if t["pnl_usd"] is not None and t["pnl_usd"] < 0)

    by_reason = {}
    for rec in day_recs.values():
        for k, v in rec["refusals"].items():
            by_reason[k] = by_reason.get(k, 0) + v

    rs = [t["r_multiple"] for t in closed if t["r_multiple"] is not None]
    if rs:
        avg_r = {"value": round(sum(rs) / len(rs), 6), "trades_counted": len(rs), "why": None}
    else:
        avg_r = {"value": None, "trades_counted": 0,
                 "why": "no closed trade with a stop on record" if closed else "no closed trade in the week"}

    fees_usd = round(sum(rec["fees"]["usd"] or 0.0 for rec in day_recs.values()), 6)
    fees_coin = round(sum(rec["fees"]["coin_qty"] or 0.0 for rec in day_recs.values()), 12)
    fills = sum(rec["fills"] for rec in day_recs.values())
    flat = [k for k in sorted(run_days) if day_recs[k]["pot"]["ok"] and not day_recs[k]["pot"]["open_positions"]]
    start, end = s0.equity, s1.equity
    return {
        "pot": {"equity_start_usd": _num(start), "equity_end_usd": _num(end), "pnl_usd": _num(end - start),
                "pnl_pct": _num((end - start) / start * 100) if start > 0 else None,
                "realized_usd": _num(s1.realized_total - s0.realized_total), "equity_basis_end": s1.equity_basis,
                "pot_usd": _num(s1.pot_usd), "open_positions_end": [p.symbol for p in s1.positions],
                "note": "Equity values an open coin at its resting stop when no mark is given (conservative). "
                        "Profit and loss is after fees."},
        "fees_paid_usd": fees_usd,
        "fees": {"usd": fees_usd, "coin_qty": fees_coin, "fills": fills,
                 "note": "A buy's fee is taken in the coin and valued at the fill price; a record's own fee_usd is "
                         "used when it has one (engine/cryptotrade/report.py)."},
        "trades": {"entries": entries, "round_trips": len(closed), "wins": wins, "losses": losses,
                   "flat": len(closed) - wins - losses,
                   "note": "An entry is a buy order sent and not refused; a round trip is a position closed in the "
                           "week; wins and losses are after fees."},
        "average_r": avg_r,
        "refusals_by_code": dict(sorted(by_reason.items())),
        "days_flat_at_close": {"count": len(flat), "of_sessions_run": len(run_days), "dates": flat},
        "sessions": {"run": len(run_days), "due": len(due_days), "run_dates": sorted(run_days),
                     "due_dates": list(due_days),
                     "missed_dates": [x for x in due_days if x not in run_days],
                     "note": "Due = every day of the week (the session runs daily, UTC)."},
    }

"""The day's record of the day-trading paper pot, and its reconcile with the account (spec 35, chunk 35.8, A12).

Pure logic, read only. `build()` is handed the pot's ledger records, a read of the account's orders and the daily
ledger's order ids, and returns one JSON-able dict: every decision, order, fill and refusal of the New York day, the
pot's profit and loss, value and latches, SPY's return the same day, the running count of fills, the counts of
decisions, orders, trades, fills and refusals by half hour of the session, refusals by reason code, and the reconcile.
`render_markdown()` makes the short summary. Nothing here sends, cancels or changes an order or writes a ledger
record: the account is read through `read_account()` with one request, `get_orders`, and the module names no order
method (a test reads its source to prove it).

The reconcile names every mismatch (a dict with a stable `code`, the order id, the symbol, both sides' numbers and a
sentence); any one makes the record `ok: false` and the script exit non-zero:

  ledger_unverified           the pot's ledger fails its hash chain or head record (the record is still written)
  pot_unreadable              a record the pot cannot make sense of
  account_unreadable          the account's orders could not be read, or a full page came back (more may exist)
  ledger_order_not_in_account a sent order of the day the account has never heard of
  account_order_not_in_ledger a `dt-` order of the day the pot's ledger holds no order record for
  foreign_order               an order of the day held by neither track's ledger (not `dt-`, not in the daily ledger)
  daily_ledger_unreadable     there are orders to place in the daily ledger and it cannot be read or verified

An order of the crypto pot (spec 37, the client order id prefix dt_filter.CRYPTO_PREFIX) is the other day-trading track's, reconciled by its own
report: it is counted (checked.crypto_pot_orders) and never placed in the daily ledger or called foreign (the flatten
run of 2026-12-14 and 2026-12-15 exited 1 with daily_ledger_unreadable over cdt- orders alone).
  buy_qty_mismatch, sell_qty_mismatch      shares the ledger's fills and the account's fills disagree on, per order
  buy_value_mismatch, sell_value_mismatch  dollars (quantity x price) they disagree on by more than a cent, per order
  position_mismatch           the pot's open position in a symbol is not the account's `dt-` net position
  fill_without_order          a fill of the day for an order id the ledger holds no order record for
  order_without_decision      an entry order with no decision record before it (A8); a flatten sell needs none
  decision_without_order      a decision with neither an order record nor a refusal for its id

The account's net `dt-` position is worked from the filled quantities of the `dt-` orders and their legs inside the
read window (LOOKBACK_DAYS before the day), as the adapter does: a pot that holds a position older than the window would
show a mismatch, and the flatten job keeps the pot flat every day.
"""
import math
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from engine import alpaca_adapter as aa
from engine.dt_filter import CRYPTO_PREFIX     # spec 37: the crypto pot's orders, in the same paper account
from engine.daytrade import pot as potmod

NY = ZoneInfo("America/New_York")
UTC = timezone.utc
SCHEMA = 1
SESSION_OPEN, SESSION_CLOSE = time(9, 30), time(16, 0)
SLOTS = [f"{h:02d}:{m:02d}" for h in range(9, 16) for m in (0, 30) if (h, m) >= (9, 30)]
OUTSIDE = "outside_session"
COUNT_KEYS = ("decisions", "dry_runs", "orders", "trades", "fills", "refusals", "account_fills")
LOOKBACK_DAYS = aa.LOOKBACK_DAYS
VALUE_TOLERANCE = 0.01                 # dollars (quantity x price) the ledger and the account may differ by
QTY_TOLERANCE = 1e-6
EPS = 1e-9


class AccountReadError(Exception):
    """The account's orders could not be read in full. `error_type` names the cause by type only."""

    def __init__(self, message, error_type):
        super().__init__(message)
        self.error_type = error_type


# ---- time -------------------------------------------------------------------------------------------------------------

def parse_ts(ts):
    """An aware datetime from an ISO string or a datetime; naive is read as UTC; anything else is None."""
    if isinstance(ts, datetime):
        t = ts
    elif isinstance(ts, str):
        try:
            t = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        except ValueError:
            return None
    else:
        return None
    return t if t.tzinfo is not None else t.replace(tzinfo=UTC)


def ny_date(t):
    return t.astimezone(NY).date()


def slot_of(t):
    """The half hour of the New York session `t` falls in ("09:30" ... "15:30"), else "outside_session"."""
    n = parse_ts(t).astimezone(NY)
    if not SESSION_OPEN <= n.time() < SESSION_CLOSE:
        return OUTSIDE
    return f"{n.hour:02d}:{30 if n.minute >= 30 else 0:02d}"


def stamp(t):
    return t.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def day_end(day):
    """The last instant of the New York date `day`, as an aware datetime."""
    nxt = datetime.combine(day + timedelta(days=1), time(0, 0), tzinfo=NY)
    return nxt.astimezone(UTC) - timedelta(microseconds=1)


def window_start(day):
    """Where the account read begins: LOOKBACK_DAYS before the start of the New York `day`."""
    return datetime.combine(day - timedelta(days=LOOKBACK_DAYS), time(0, 0), tzinfo=NY).astimezone(UTC)


# ---- the account, read only ---------------------------------------------------------------------------------------------

def _f(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def _view(o, owner, is_leg):
    role = getattr(o, "group_role", None)
    return {"order_id": str(getattr(o, "id", "")), "client_order_id": str(getattr(o, "client_order_id", "") or ""),
            "owner": owner, "symbol": aa._norm_symbol(o), "side": aa._status(o.side),
            "qty": _f(getattr(o, "qty", None)), "filled_qty": _f(getattr(o, "filled_qty", None)) or 0.0,
            "avg_price": _f(getattr(o, "filled_avg_price", None)), "status": aa._status(o.status),
            "is_leg": is_leg, "role": None if not role else aa._status(role),
            "submitted_at": parse_ts(getattr(o, "submitted_at", None)),
            "filled_at": parse_ts(getattr(o, "filled_at", None))}


def read_account(client, after, filter_builder=None):
    """Every order of the account submitted after `after`, legs included (nested under their parent): a list of
    views. ONE request, `client.get_orders`; nothing else is called. A full page or any failure raises
    AccountReadError (a partial list is never returned)."""
    try:
        flt = (filter_builder or aa._orders_filter)(status="all", nested=True, limit=aa.ORDERS_PAGE_MAX, after=after)
        orders = list(client.get_orders(filter=flt))
    except Exception as e:     # a client's message may echo request details: the type only
        raise AccountReadError(f"orders could not be listed: {type(e).__name__}", type(e).__name__)
    if len(orders) >= aa.ORDERS_PAGE_MAX:
        raise AccountReadError(f"{len(orders)} orders: a full page, more may exist; not read", "FullPage")
    views, seen = [], set()
    for o in orders:
        coid = str(getattr(o, "client_order_id", "") or "")
        for obj, leg in [(o, False)] + [(x, True) for x in (getattr(o, "legs", None) or [])]:
            key = str(getattr(obj, "id", ""))
            if key in seen:
                continue
            seen.add(key)
            try:
                views.append(_view(obj, coid, leg))
            except Exception as e:
                raise AccountReadError(f"an order could not be read: {type(e).__name__}", type(e).__name__)
    return views


def _filled(v):
    return v["filled_qty"] > EPS


def _totals(views, side):
    q = sum(v["filled_qty"] for v in views if v["side"] == side and _filled(v))
    usd = sum(v["filled_qty"] * (v["avg_price"] or 0.0) for v in views if v["side"] == side and _filled(v))
    return q, usd


# ---- the ledger's day ---------------------------------------------------------------------------------------------------

def _mine(r, cfg):
    p = r.get("payload")
    return isinstance(p, dict) and p.get("broker") == cfg.broker


def _in_day(r, day):
    t = parse_ts(r.get("ts_utc"))
    return t is not None and ny_date(t) == day


def _codes(p):
    codes = p.get("codes")
    if isinstance(codes, list) and codes:
        return [str(c) for c in codes]
    return [f"adapter:{p.get('source') or 'unknown'}"]


def _day_tables(records, cfg, day):
    """The day's decisions, dry runs, orders, fills and refusals as plain rows, plus the id sets across all days."""
    t = {"decisions": [], "dry_runs": [], "orders": [], "fills": [], "refusals": []}
    ids = {"decision": set(), "order": set(), "refused": set(), "fills_by_coid": {}}
    for r in records:
        if not _mine(r, cfg):
            continue
        p, kind = r["payload"], r.get("kind")
        coid = p.get("client_order_id")
        base = {"seq": r.get("seq"), "ts_utc": r.get("ts_utc")}
        day_rec = _in_day(r, day)
        if kind == "decision":
            ids["decision"].add(coid)
            if day_rec:
                d = p.get("decision") if isinstance(p.get("decision"), dict) else {}
                t["decisions"].append({**base, "client_order_id": coid, "symbol": d.get("symbol"), "qty": p.get("qty"),
                                       "entry": d.get("entry"), "stop": d.get("stop"), "target": d.get("target"),
                                       "risk_usd": p.get("risk_usd"), "notional_usd": p.get("notional_usd"),
                                       "decision": d})
        elif kind == "note" and p.get("msg") == "dry_run":
            if day_rec:
                d = p.get("decision") if isinstance(p.get("decision"), dict) else {}
                t["dry_runs"].append({**base, "client_order_id": coid, "symbol": d.get("symbol"), "qty": p.get("qty")})
        elif kind == "order":
            ids["order"].add(coid)
            if day_rec:
                o = p.get("order") if isinstance(p.get("order"), dict) else {}
                t["orders"].append({**base, "client_order_id": coid, "symbol": o.get("symbol"), "side": o.get("side"),
                                    "qty": o.get("qty"), "est_price": o.get("est_price"), "sent_as": p.get("sent_as"),
                                    "stop_price": p.get("stop_price"), "target_price": p.get("target_price")})
        elif kind == "fill":
            q, px = _f(p.get("qty")) or 0.0, _f(p.get("price")) or 0.0
            ids["fills_by_coid"].setdefault(coid, []).append((p.get("side"), q, px))
            if day_rec:
                t["fills"].append({**base, "client_order_id": coid, "symbol": p.get("symbol"), "side": p.get("side"),
                                   "qty": p.get("qty"), "price": p.get("price"), "leg": p.get("leg")})
        elif kind == "refusal":
            if coid:
                ids["refused"].add(coid)
            if day_rec:
                t["refusals"].append({**base, "client_order_id": coid, "source": p.get("source"), "codes": _codes(p),
                                      "reasons": list(p.get("reasons") or []), "dry": bool(p.get("dry"))})
    for n, f in enumerate(t["fills"], 1):
        f["n"] = n
    return t, ids


def _by_half_hour(tables, refused, account_views, cfg, day):
    rows = {s: dict.fromkeys(COUNT_KEYS, 0) for s in SLOTS + [OUTSIDE]}

    def bump(ts, key):
        t = parse_ts(ts)
        if t is not None:
            rows[slot_of(t)][key] += 1
    for d in tables["decisions"]:
        bump(d["ts_utc"], "decisions")
    for d in tables["dry_runs"]:
        bump(d["ts_utc"], "dry_runs")
    for o in tables["orders"]:
        bump(o["ts_utc"], "orders")
        if o["side"] == "buy" and o["client_order_id"] not in refused:
            bump(o["ts_utc"], "trades")
    for f in tables["fills"]:
        bump(f["ts_utc"], "fills")
    for r in tables["refusals"]:
        bump(r["ts_utc"], "refusals")
    for v in account_views or []:
        if v["owner"].startswith(cfg.client_order_id_prefix) and _filled(v) and v["filled_at"] is not None \
                and ny_date(v["filled_at"]) == day:
            bump(v["filled_at"], "account_fills")
    totals = {k: sum(r[k] for r in rows.values()) for k in COUNT_KEYS}
    return {"slots": SLOTS, "rows": [{"slot": s, **rows[s]} for s in SLOTS + [OUTSIDE]], "totals": totals,
            "account_fills_available": account_views is not None,
            "note": "Times are New York wall clock. A ledger record is stamped when it was written, so a fill found "
                    "by a refresh counts when the refresh ran; account_fills uses the broker's own fill time."}


# ---- the reconcile --------------------------------------------------------------------------------------------------------

def _mm(code, coid, detail, symbol=None, ledger=None, account=None):
    return {"code": code, "client_order_id": coid, "symbol": symbol, "detail": detail, "ledger": ledger,
            "account": account}


def _reconcile(records, cfg, day, tables, ids, account_views, account_error, daily, state, ledger_ok):
    mm = []
    if not ledger_ok:
        mm.append(_mm("ledger_unverified", None, "the pot's ledger fails its hash chain or head record; its records "
                      "are shown as written but cannot be trusted"))
    if state is None:
        mm.append(_mm("pot_unreadable", None, "the pot's state could not be worked from the ledger"
                      if ledger_ok else "the pot was not computed from an unverified ledger"))
    prefix = cfg.client_order_id_prefix
    day_orders = {o["client_order_id"]: o for o in tables["orders"]}
    checked = {"orders_in_ledger": len(day_orders), "orders_in_account": None, "foreign_candidates": None,
               "crypto_pot_orders": None, "coids_compared": 0}
    out = {"account_read": account_views is not None, "error_type": None, "account_positions": None,
           "daily_ledger": daily, "checked": checked}
    if account_views is None:
        out["error_type"] = account_error.error_type if account_error else "unknown"
        mm.append(_mm("account_unreadable", None, str(account_error) if account_error else "the account was not read"))
    else:
        parents = [v for v in account_views if not v["is_leg"]]
        dt_parents = {v["client_order_id"]: v for v in parents if v["client_order_id"].startswith(prefix)
                      and v["submitted_at"] is not None and ny_date(v["submitted_at"]) == day}
        checked["orders_in_account"] = len(dt_parents)
        by_owner = {}
        for v in account_views:
            by_owner.setdefault(v["owner"], []).append(v)
        for coid in sorted(day_orders):
            o = day_orders[coid]
            if coid not in by_owner and coid not in ids["refused"]:
                mm.append(_mm("ledger_order_not_in_account", coid, "the ledger sent this order; the account has no such "
                              "order", o["symbol"]))
        for coid in sorted(dt_parents):
            if coid not in ids["order"]:
                v = dt_parents[coid]
                mm.append(_mm("account_order_not_in_ledger", coid, "the account has this dt- order; the pot's ledger "
                              "holds no order record for it", v["symbol"]))
        for coid in sorted(set(day_orders) | set(dt_parents)):
            if coid not in by_owner:
                continue
            if coid not in ids["order"]:
                continue                                  # already named above
            checked["coids_compared"] += 1
            fills = ids["fills_by_coid"].get(coid, [])
            sym = (day_orders.get(coid) or {}).get("symbol") or (dt_parents.get(coid) or {}).get("symbol")
            for side in ("buy", "sell"):
                lq = sum(q for s, q, _ in fills if s == side)
                lv = sum(q * px for s, q, px in fills if s == side)
                aq, av = _totals(by_owner[coid], side)
                if abs(lq - aq) > QTY_TOLERANCE:
                    mm.append(_mm(f"{side}_qty_mismatch", coid, f"the ledger's {side} fills total {lq:g} shares; the "
                                  f"account's total {aq:g}", sym, lq, aq))
                elif abs(lv - av) > VALUE_TOLERANCE:
                    mm.append(_mm(f"{side}_value_mismatch", coid, f"the ledger's {side} fills total ${lv:.2f}; the "
                                  f"account's total ${av:.2f}", sym, round(lv, 4), round(av, 4)))
        net = {}
        for v in account_views:
            if v["owner"].startswith(prefix) and _filled(v):
                net[v["symbol"]] = net.get(v["symbol"], 0.0) + (v["filled_qty"] if v["side"] == "buy"
                                                                else -v["filled_qty"])
        net = {s: round(q, 9) for s, q in net.items() if abs(q) > EPS}
        out["account_positions"] = dict(sorted(net.items()))
        if state is not None:
            held = {p.symbol: float(p.qty) for p in state.positions}
            for sym in sorted(set(held) | set(net)):
                if abs(held.get(sym, 0.0) - net.get(sym, 0.0)) > QTY_TOLERANCE:
                    mm.append(_mm("position_mismatch", None, f"the pot holds {held.get(sym, 0.0):g} {sym}; the "
                                  f"account's dt- orders net to {net.get(sym, 0.0):g}", sym, held.get(sym, 0.0),
                                  net.get(sym, 0.0)))
        others = [v for v in parents if not v["client_order_id"].startswith(prefix) and v["submitted_at"] is not None
                  and ny_date(v["submitted_at"]) == day]
        checked["crypto_pot_orders"] = sum(1 for v in others if v["client_order_id"].startswith(CRYPTO_PREFIX))
        cands = [v for v in others if not v["client_order_id"].startswith(CRYPTO_PREFIX)]
        checked["foreign_candidates"] = len(cands)
        if cands and not daily["read"]:
            mm.append(_mm("daily_ledger_unreadable", None, "the account holds orders that are not dt- orders and the "
                          "daily ledger cannot be read to say whose they are: " +
                          ", ".join(sorted(v["client_order_id"] for v in cands))))
        elif cands:
            for v in sorted(cands, key=lambda x: x["client_order_id"]):
                if v["client_order_id"] not in daily["order_ids"]:
                    mm.append(_mm("foreign_order", v["client_order_id"], "an order in the account that neither the "
                                  "day-trading ledger nor the daily ledger holds", v["symbol"]))
    seen = set()
    for f in tables["fills"]:
        c = f["client_order_id"]
        if c not in ids["order"] and c not in seen:
            seen.add(c)
            mm.append(_mm("fill_without_order", c, "a fill in the ledger for an order id with no order record",
                          f["symbol"]))
    for o in tables["orders"]:
        if o["side"] == "buy" and o["client_order_id"] not in ids["decision"]:
            mm.append(_mm("order_without_decision", o["client_order_id"], "an entry order with no decision record "
                          "(A8: the decision comes first)", o["symbol"]))
    for d in tables["decisions"]:
        if d["client_order_id"] not in ids["order"] and d["client_order_id"] not in ids["refused"]:
            mm.append(_mm("decision_without_order", d["client_order_id"], "a decision with no order record and no "
                          "refusal: the order may have been lost between the two", d["symbol"]))
    daily_out = {k: v for k, v in daily.items() if k != "order_ids"}
    out["daily_ledger"] = daily_out
    out.update(ok=not mm, mismatches=mm)
    return out


# ---- the record -----------------------------------------------------------------------------------------------------------

def _pot_section(s):
    if s is None:
        return {"ok": False, "reason": "not computed"}
    return {"ok": s.ok, "as_of": stamp(s.as_of), "pot_usd": s.pot_usd, "cash": s.cash, "equity": s.equity,
            "equity_basis": s.equity_basis, "peak_equity": s.peak_equity, "drawdown_pct": s.drawdown_pct,
            "positions": [{"symbol": p.symbol, "qty": p.qty, "avg_entry": p.avg_entry, "stop": p.stop,
                           "target": p.target} for p in s.positions],
            "trades_today": s.trades_today, "trades_remaining": s.trades_remaining, "orders_today": s.orders_today,
            "loss_today_usd": s.loss_today_usd, "daily_loss_limit_usd": s.daily_loss_limit_usd,
            "latches": {"halt": s.halt_latched, "daily_loss_stop": s.daily_loss_stop, "derisk": s.derisk},
            "entries_blocked": s.entries_blocked, "block_reasons": list(s.block_reasons)}


def build(records, cfg, day, *, now, ledger_info, account_views=None, account_error=None, daily=None, spy=None):
    """The day's record for the New York date `day` (a date).

    records      the pot's ledger records, verified or not (ledger_info["verified"] says which)
    ledger_info  {"verified": bool, "records": int, "path": str}
    account_views  read_account()'s list, or None with account_error set
    daily        {"read": bool, "path": str, "orders": int, "order_ids": set} from the daily ledger
    spy          {"available": True, ...} or {"available": False, ...}
    """
    daily = daily or {"read": False, "path": None, "orders": 0, "order_ids": set()}
    ledger_ok = bool(ledger_info.get("verified"))
    as_of = min(now, day_end(day))
    state, pot_error = None, None
    if ledger_ok:
        try:
            state = potmod.compute(records, cfg, as_of)
        except Exception as e:
            pot_error = type(e).__name__
    tables, ids = _day_tables(records, cfg, day)
    closed = [c for c in (state.closed_trades if state else []) if c["date"] == day.isoformat()]
    wins = sum(1 for c in closed if round(c["pnl"], 8) > 0)
    losses = sum(1 for c in closed if round(c["pnl"], 8) < 0)
    entries = state.trades_today if state else sum(
        1 for o in tables["orders"] if o["side"] == "buy" and o["client_order_id"] not in ids["refused"])
    realized_today = state.realized_today if state else None
    by_code = {}
    for r in tables["refusals"]:
        for c in dict.fromkeys(r["codes"]):
            by_code[c] = by_code.get(c, 0) + 1
    rec = {
        "schema": SCHEMA, "session_date": day.isoformat(), "generated_at": stamp(now), "paper_only": True,
        "broker": cfg.broker,
        "ledger": {"path": ledger_info.get("path"), "verified": ledger_ok, "records": ledger_info.get("records"),
                   "day_records": sum(len(tables[k]) for k in tables)},
        "pot": _pot_section(state),
        "pnl": {"realized_today": realized_today, "realized_total": state.realized_total if state else None,
                "unrealized": state.unrealized if state else None,
                "realized_today_pct_of_pot": None if state is None else round(realized_today / cfg.pot_usd * 100, 6)},
        "trades": {"entries": entries, "exits": len(closed), "wins": wins, "losses": losses,
                   "flat": len(closed) - wins - losses,
                   "win_rate": wins / (wins + losses) if wins + losses else None,
                   "note": "An exit is one closing sell fill; a bracket that fills in parts counts each part.",
                   "closed": [{k: c[k] for k in ("ts_utc", "symbol", "qty", "entry", "exit", "leg", "pnl",
                                                 "client_order_id")} for c in closed]},
        "spy": spy if spy is not None else {"available": False, "date": day.isoformat(), "error_type": None},
        "decisions": tables["decisions"], "dry_runs": tables["dry_runs"], "orders": tables["orders"],
        "fills": tables["fills"], "fill_count": len(tables["fills"]),
        "refusals": tables["refusals"], "refusals_by_code": by_code,
        "by_half_hour": _by_half_hour(tables, ids["refused"], account_views, cfg, day),
    }
    rec["reconcile"] = _reconcile(records, cfg, day, tables, ids, account_views, account_error, daily, state, ledger_ok)
    warnings = []
    if pot_error:
        warnings.append(f"the pot could not be computed ({pot_error})")
    if state is not None:
        warnings += list(state.warnings)
        if state.positions:
            warnings.append(f"the pot holds {len(state.positions)} open position(s) at the end of the record")
    if account_views:
        still = [v for v in account_views if v["owner"].startswith(cfg.client_order_id_prefix)
                 and v["status"] not in aa.FINAL_STATUSES]
        if still:
            warnings.append(f"{len(still)} dt- order(s) or leg(s) are still open in the account")
    if not rec["spy"].get("available"):
        warnings.append("SPY's return for the day is not available")
    rec["warnings"] = warnings
    rec["ok"] = rec["reconcile"]["ok"]
    return rec


# ---- the short summary ------------------------------------------------------------------------------------------------------

def _money(x):
    return "n/a" if x is None else f"{'-' if x < 0 else ''}${abs(x):,.2f}"


def render_markdown(rec):
    p, t, r = rec["pot"], rec["trades"], rec["reconcile"]
    lines = [f"# Day-trading record, {rec['session_date']}", "",
             f"Paper only. Pot `{rec['broker']}`. Made {rec['generated_at']}. Ledger "
             f"{'verified' if rec['ledger']['verified'] else 'NOT VERIFIED'} ({rec['ledger']['records']} records).", ""]
    if p.get("ok"):
        lines += [f"- Pot value {_money(p['equity'])} of {_money(p['pot_usd'])} (cash {_money(p['cash'])}, "
                  f"{len(p['positions'])} open position(s)); drawdown {p['drawdown_pct']:.2f}% from the peak.",
                  f"- Profit and loss today {_money(rec['pnl']['realized_today'])} "
                  f"({rec['pnl']['realized_today_pct_of_pot']:+.2f}% of the pot); total {_money(rec['pnl']['realized_total'])}.",
                  "- Latches: " + ", ".join(f"{k} {'ON' if v else 'off'}" for k, v in p["latches"].items()) + "."]
    else:
        lines.append("- The pot could not be computed.")
    spy = rec["spy"]
    lines.append(f"- SPY the same day: {spy['return_pct']:+.2f}% ({spy.get('source', 'bars')})." if spy.get("available")
                 else "- SPY the same day: not available.")
    wr = "n/a" if t["win_rate"] is None else f"{t['win_rate'] * 100:.0f}%"
    lines += [f"- Trades: {t['entries']} entries, {t['exits']} exits: {t['wins']} won, {t['losses']} lost, "
              f"{t['flat']} flat (win rate {wr}).",
              f"- Decisions {len(rec['decisions'])}, dry runs {len(rec['dry_runs'])}, orders {len(rec['orders'])}, "
              f"fills {rec['fill_count']}, refusals {len(rec['refusals'])}.", ""]
    if rec["refusals_by_code"]:
        lines += ["Refusals by reason: " + ", ".join(f"{k} {v}" for k, v in sorted(rec["refusals_by_code"].items())), ""]
    lines += ["| Half hour (NY) | Decisions | Orders | Trades | Fills | Refusals | Account fills |", "|---|---|---|---|---|---|---|"]
    for row in rec["by_half_hour"]["rows"]:
        if row["slot"] == OUTSIDE and not any(row[k] for k in COUNT_KEYS):
            continue
        lines.append(f"| {row['slot']} | {row['decisions']} | {row['orders']} | {row['trades']} | {row['fills']} | "
                     f"{row['refusals']} | {row['account_fills']} |")
    tot = rec["by_half_hour"]["totals"]
    lines += [f"| total | {tot['decisions']} | {tot['orders']} | {tot['trades']} | {tot['fills']} | {tot['refusals']} | "
              f"{tot['account_fills']} |", ""]
    if r["ok"]:
        lines.append("Reconcile: the pot's ledger and the account agree.")
    else:
        lines.append(f"Reconcile: NOT RECONCILED, {len(r['mismatches'])} mismatch(es).")
        for m in r["mismatches"]:
            who = " ".join(x for x in (m["client_order_id"], m["symbol"]) if x)
            lines.append(f"- `{m['code']}` {who}: {m['detail']}".replace("  ", " "))
    for w in rec["warnings"]:
        lines.append(f"- Note: {w}")
    return "\n".join(lines) + "\n"

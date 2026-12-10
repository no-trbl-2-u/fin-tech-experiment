"""The gap report: each paper fill priced as the simulator would have priced it (plan 14, chunk 14.1).

gap(ledger_records, opens, costs) -> the report, a dict. Contract: docs/specs/sim-gap.md.

- A paper fill is a ledger `fill` record whose payload `broker` is PAPER_BROKER, the name
  engine/alpaca_adapter.py writes. Every other record is ignored, a simulated fill (no `broker`)
  included.
- Its order is the `order` record with the same `client_order_id` and the same `broker`.
- The simulated price is the open of the first session after the order's `signal_date`, moved by
  the half spread and the slippage of the order's asset class exactly as SimBroker.submit moves it:
  open x (1 + bps / 10000) for a buy, open x (1 - bps / 10000) for a sell. Fees are not in a price
  and are not compared.
- With several forward files (gap_forward), the open and the costs come from the earliest file that
  holds the session: bars are fetched adjusted, so a later file has every earlier open scaled by a
  dividend that paper never saw. The costs are that file's `costs_used`; a file without one falls back
  to the costs file, and the row says which (`costs_from`).
- gap_usd is (paper price - simulated price) x qty for a buy and the opposite sign for a sell, so
  a positive gap means paper cost more than the simulator assumed. gap_bps has the same sign.
- Each row also says what the ledger shows of a quantity difference (plan 33, chunk 33.1, D158, D159): `order_qty`
  (the order's sized qty), `filled_qty_total` (every paper fill record of the order, summed), `qty_gap`
  (filled minus sized) and `causes`, a list from CAUSES: `notional` when the order record says `sent_as` is
  "notional" (a dollar order), `partial` when the order has two or more paper fill records or is a quantity order
  (`sent_as` "qty") filled below its sized qty by more than QTY_TOLERANCE. An empty list is "price only". A tag
  shows what the ledger reveals, not the whole cause, and is never guessed: an order record with no `sent_as`
  gets no `notional` tag and no below-sized test. The tags change no price, gap or total.
- A fill that cannot be priced is listed in `left_out` with its reason and is not in the total.
  It is never counted as zero.

Paper against the simulator, not live costs: Alpaca paper fills leave out slippage and fees.
Read only. Nothing here imports a broker client, sends anything or writes a file.
"""
import math
from datetime import date

from engine.broker import BrokerError, validate_costs

SCHEMA = 1
PAPER_BROKER = "alpaca_paper"            # engine.alpaca_adapter.BROKER; a test holds the two equal
FIRST_FORWARD_DAY = date(2026, 12, 3)    # the session after the sealed holdout (ADR-0019, ADR-0030)
WHAT = ("This is paper against the simulator, not live costs. For each paper fill it sets the price the "
        "simulator would have assumed (the session's open moved by the assumed half spread and slippage) "
        "against the price paper gave. A positive gap means paper cost more than the simulator assumed. "
        "Alpaca paper fills leave out slippage and fees, so the gap does not measure what live trading costs.")
CAUSES = ("notional", "partial")         # the fixed vocabulary of a row's `causes` (D159)
QTY_TOLERANCE = 1e-6                     # shares; engine.reconcile.reconcile's default qty_tolerance (a test holds the two equal)
REASONS = ("bad fill", "no order", "no signal_date", "no costs", "no open")


class GapError(ValueError):
    """Input gap() cannot use: opens, costs or ledger records of another shape."""


def _number(x):
    return not isinstance(x, bool) and isinstance(x, (int, float)) and math.isfinite(x)


def _day(x):
    """An ISO date string (YYYY-MM-DD) as a date, or None."""
    if not isinstance(x, str) or len(x) != 10:
        return None
    try:
        d = date.fromisoformat(x)
    except ValueError:
        return None
    return d if d.isoformat() == x else None      # 2026-W49-5 parses too; only YYYY-MM-DD is taken


def check_opens(opens):
    """`opens` as the forward file holds it: {symbol: [[date, open], ...]}. Returns {symbol: [(date, open)]}.

    Dates are ISO strings, strictly rising, none before FIRST_FORWARD_DAY (so none inside the holdout);
    an open is a positive finite number. Anything else raises GapError naming `opens`.
    """
    if not isinstance(opens, dict):
        raise GapError("opens must be an object of symbol to [[date, open], ...]")
    out = {}
    for sym, rows in opens.items():
        if not isinstance(sym, str) or not sym:
            raise GapError("opens: a symbol must be a non-empty string")
        if not isinstance(rows, list):
            raise GapError(f"opens.{sym} must be a list of [date, open]")
        days = []
        for row in rows:
            if not isinstance(row, (list, tuple)) or len(row) != 2:
                raise GapError(f"opens.{sym}: each entry must be [date, open]")
            d = _day(row[0])
            if d is None:
                raise GapError(f"opens.{sym}: a date must be YYYY-MM-DD")
            if d < FIRST_FORWARD_DAY:
                raise GapError(f"opens.{sym}: {row[0]} is before the first forward day "
                               f"{FIRST_FORWARD_DAY.isoformat()}")
            if not _number(row[1]) or row[1] <= 0:
                raise GapError(f"opens.{sym}: the open on {row[0]} must be a positive number")
            if days and d <= days[-1][0]:
                raise GapError(f"opens.{sym}: dates must rise, one entry a day")
            days.append((d, float(row[1])))
        out[sym] = days
    return out


def _session(days, signal):
    """(date, open) of the first session after `signal`, or None.

    None too when the list has no entry on or before `signal`: without one the list cannot show that
    its first later date is the session right after the signal, and a guess is not a price.
    """
    seen = False
    for d, o in days:
        if d <= signal:
            seen = True
        else:
            return (d, o) if seen else None
    return None


def _paper(record, kind):
    p = record["payload"]
    return record["kind"] == kind and p.get("broker") == PAPER_BROKER


def paper_fills_by_order(ledger_records):
    """The paper fill records of each order: {client_order_id: {"records": n, "qty": total}}. Pure.

    A paper fill is as for gap(). A record with no string `client_order_id` is not in any group. `records`
    counts every such fill record (an order filled in two steps has two); `qty` sums the ones whose `qty` is a
    positive finite number. The ledger's order of first appearance is kept.
    """
    groups = {}
    for r in ledger_records:
        if not _paper(r, "fill"):
            continue
        coid = r["payload"].get("client_order_id")
        if not isinstance(coid, str) or not coid:
            continue
        g = groups.setdefault(coid, {"records": 0, "qty": 0.0})
        g["records"] += 1
        q = r["payload"].get("qty")
        if _number(q) and q > 0:
            g["qty"] += q
    return groups


def _causes(sent, order_qty, group):
    """The tags of one order from what its records show (see the module text)."""
    out = []
    if sent == "notional":
        out.append("notional")
    short = sent == "qty" and order_qty is not None and order_qty - group["qty"] > QTY_TOLERANCE
    if group["records"] >= 2 or short:
        out.append("partial")
    return out


def gap(ledger_records, opens, costs):
    """The gap report for the paper fills in `ledger_records`, priced from one `opens`. See the module text
    and docs/specs/sim-gap.md.

    ledger_records: ledger records in file order (dicts with `kind` and `payload`; `seq` when there).
    opens: the forward file's `opens`. costs: config/costs.yaml as engine.broker.load_costs gives it.
    Returns a dict with, in order: schema, what, broker, rows, left_out, total_gap_usd, fills_compared,
    fills_left_out, cause_counts. total_gap_usd is None when no fill was compared. The inputs are not changed.
    """
    return _report(ledger_records, [{"label": None, "last": "", "days": check_opens(opens), "costs": None}], costs)


def _last(forward, days):
    last = forward.get("last_date")
    if _day(last) is not None:
        return last
    seen = [rows[-1][0].isoformat() for rows in days.values() if rows]
    return max(seen) if seen else ""


def gap_forward(ledger_records, forwards, costs):
    """The gap report, each fill priced from the earliest forward file that holds its session (D71).

    forwards: [(label, forward file as a dict)], any order. Each file's `opens` is checked as for gap(); its
    `costs_used`, when it has one, is validated and is what that file's rows are priced with. Files are taken
    by `last_date` (the newest session they reach), then label. `costs` is the fallback for a file without
    `costs_used`; a row says which it used in `costs_from` ("costs_used" or "costs file") and which file in
    `forward_file`.
    """
    if not isinstance(forwards, (list, tuple)):
        raise GapError("forwards must be a list of (label, forward file)")
    sources = []
    for label, f in forwards:
        if not isinstance(f, dict):
            raise GapError(f"{label}: not a JSON object")
        try:
            days = check_opens(f.get("opens"))
        except GapError as e:
            raise GapError(f"{label}: {e}") from None
        used = f.get("costs_used")
        if used is not None:
            try:
                validate_costs(used)
            except BrokerError as e:
                raise GapError(f"{label}: costs_used: {e}") from None
        sources.append({"label": label, "last": _last(f, days), "days": days, "costs": used})
    sources.sort(key=lambda x: (x["last"], str(x["label"])))
    return _report(ledger_records, sources, costs)


def _report(ledger_records, sources, costs):
    try:
        validate_costs(costs)
    except BrokerError as e:
        raise GapError(f"costs: {e}") from None
    if not isinstance(ledger_records, (list, tuple)):
        raise GapError("ledger records must be a list")
    for r in ledger_records:
        if not isinstance(r, dict) or not isinstance(r.get("kind"), str) or not isinstance(r.get("payload"), dict):
            raise GapError("ledger records must each hold a kind and a payload object")

    orders, sent_as = {}, {}
    for r in ledger_records:
        coid = r["payload"].get("client_order_id")
        if _paper(r, "order") and isinstance(coid, str) and coid and isinstance(r["payload"].get("order"), dict):
            if coid not in orders:
                sent_as[coid] = r["payload"].get("sent_as")
            orders.setdefault(coid, r["payload"]["order"])
    groups = paper_fills_by_order(ledger_records)
    counts = dict.fromkeys(CAUSES, 0)

    rows, left = [], []
    for r in ledger_records:
        if not _paper(r, "fill"):
            continue
        p = r["payload"]
        coid = p.get("client_order_id") if isinstance(p.get("client_order_id"), str) else None
        symbol = p.get("symbol") if isinstance(p.get("symbol"), str) and p.get("symbol") else None
        side = p.get("side") if p.get("side") in ("buy", "sell") else None
        qty = p["qty"] if _number(p.get("qty")) and p["qty"] > 0 else None
        price = p["price"] if _number(p.get("price")) and p["price"] > 0 else None
        base = {"seq": r.get("seq"), "client_order_id": coid, "symbol": symbol, "side": side, "qty": qty}

        def out(reason):
            left.append({**base, "paper_price": price, "reason": reason})

        if None in (symbol, side, qty, price):
            out("bad fill")
            continue
        order = orders.get(coid)
        if order is None or order.get("symbol") != symbol or order.get("side") != side:
            out("no order")
            continue
        signal = _day(order.get("signal_date"))
        if signal is None:
            out("no signal_date")
            continue
        crypto = order.get("asset_class") == "crypto"
        src, session = None, None
        for cand in sources:                                   # the earliest file that holds the session
            session = _session(cand["days"].get(symbol, ()), signal)
            if session is not None:
                src = cand
                break
        used = src is not None and src["costs"] is not None
        book = src["costs"] if used else costs
        c = book.get("crypto") if crypto else book            # as SimBroker.submit picks them
        if c is None:
            out("no costs")
            continue
        if session is None:
            out("no open")
            continue
        day, open_ = session
        adj = (c["half_spread_bps"] + c["slippage_bps"]) / 10_000.0
        sim = open_ * (1 + adj if side == "buy" else 1 - adj)
        sign = 1.0 if side == "buy" else -1.0
        oq = order.get("qty") if _number(order.get("qty")) and order["qty"] > 0 else None
        group = groups[coid]
        causes = _causes(sent_as.get(coid), oq, group)
        for tag in causes:
            counts[tag] += 1
        rows.append({**base, "asset_class": "crypto" if crypto else "us_equity", "session_date": day.isoformat(),
                     "open": open_, "sim_price": round(sim, 6), "paper_price": price,
                     "gap_bps": round(sign * (price - sim) / sim * 10_000.0, 4),
                     "gap_usd": round(sign * (price - sim) * qty, 6),
                     "order_qty": oq, "filled_qty_total": round(group["qty"], 9),
                     "qty_gap": None if oq is None else round(group["qty"] - oq, 9), "causes": causes,
                     "forward_file": src["label"], "costs_from": "costs_used" if used else "costs file"})
    return {"schema": SCHEMA, "what": WHAT, "broker": PAPER_BROKER, "rows": rows, "left_out": left,
            "total_gap_usd": round(sum(x["gap_usd"] for x in rows), 6) if rows else None,
            "fills_compared": len(rows), "fills_left_out": len(left), "cause_counts": counts}


# ---- the paper watch (plan/26, chunk 26.13, finding TW-2, D90, D91) -------------------------------------------------

SLICE_USD = 2000.0                       # the paper run's sizing equity (ADR-0024; daily_paper_run.VIRTUAL_EQUITY_USD)
WATCH_LIMIT_USD = 40.0                   # D90: 2% of the slice
WATCH_WHAT = ("This compares what the paper run aimed to hold with what the simulator held for the same rule on "
              "the same signal date, in dollars of the $2,000 slice. A flag is not evidence and stops nothing.")


def _weights(x):
    return {k: float(v) for k, v in x.items()} if isinstance(x, dict) else None


def paper_watch(ledger_records, forward, slice_usd=SLICE_USD, limit_usd=WATCH_LIMIT_USD):
    """One row per paper `decision` of the ledger: its targets times the slice against the forward file's `weights`
    of the same rule (matched by label) on the same signal date. Returns the report, a dict. Pure: reads no file.

    A row is flagged `gap_over_limit` when the dollars between the two weight sets (the sum over symbols) exceed
    `limit_usd`, and `ordered_without_change` when the decision sent orders (not a dry run, intended orders) on a
    date the rule's weights did not change from the session before. A decision that cannot be compared is in
    `left_out` with its reason (`no rule`, `no weights`, `no session`), never counted as zero."""
    rules = {}
    for r in (forward.get("results") if isinstance(forward, dict) else None) or []:
        if isinstance(r, dict) and r.get("kind") != "ai_trader" and isinstance(r.get("label"), str):
            rules.setdefault(r["label"], r)
    rows, left = [], []
    for rec in ledger_records:
        p = rec.get("payload")
        if rec.get("kind") != "decision" or not isinstance(p, dict) or p.get("source") != "daily_paper_run":
            continue
        day, label, targets = p.get("signal_date"), p.get("rules"), _weights(p.get("targets"))
        base = {"seq": rec.get("seq"), "signal_date": day, "rule": label}
        rule = rules.get(label) if isinstance(label, str) else None
        if rule is None or targets is None:
            left.append({**base, "reason": "no rule"})
            continue
        series = rule.get("weights")
        if not isinstance(series, list):
            left.append({**base, "reason": "no weights"})
            continue
        at = next((i for i, x in enumerate(series) if x[0] == day), None)
        if at is None:
            left.append({**base, "reason": "no session"})
            continue
        sim = _weights(series[at][1]) or {}
        before = (_weights(series[at - 1][1]) or {}) if at else {}
        gap = round(sum(abs(targets.get(k, 0.0) - sim.get(k, 0.0)) for k in set(targets) | set(sim)) * slice_usd, 6)
        ordered = p.get("dry_run") is False and bool(p.get("intended_orders"))
        changed = {k: v for k, v in sim.items() if v} != {k: v for k, v in before.items() if v}
        flags = (["gap_over_limit"] if gap > limit_usd else []) + \
                (["ordered_without_change"] if ordered and not changed else [])
        rows.append({**base, "paper_targets": targets, "sim_weights": sim, "gap_usd": gap, "ordered": ordered,
                     "weights_changed": changed, "flags": flags})
    return {"schema": SCHEMA, "what": WATCH_WHAT, "slice_usd": slice_usd, "limit_usd": limit_usd, "rows": rows,
            "left_out": left, "flagged": sum(1 for r in rows if r["flags"])}

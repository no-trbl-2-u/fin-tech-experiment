"""Reconcile the ledger against a broker (ADR-0013: statement must reconcile with the log).

reconcile(ledger, broker_positions, broker_cash, tolerance) rebuilds positions and cash
from the ledger: starting cash (note with msg "starting_cash", or the starting_cash
argument) plus every "fill" record (buys cost qty*price + fee, sells return qty*price - fee; an option fill
carries multiplier 100 and counts qty*multiplier*price). The sold leg of a spread is a sell fill with no earlier
buy, so its position is rebuilt NEGATIVE and a position is compared whatever its sign (plan 44.5).
It compares them with the broker's and returns a Report. The report is appended to the
ledger as kind "reconcile" unless record=False. Read-only against the broker. The record carries
"fills", the number of fill records it was rebuilt from (31.2); a record written before that has none.

A repair (31.9, D?start-cash-repair): repair_starting_cash writes the starting-cash note on a ledger that has
fills and no note, once, only when every fill is matched by the broker's own fill list (see its docstring).
A repair's own note can be wrong (2026-12-16: it was worked back before the crypto pot's sale fees were taken out of
the account's cash, 19.37 low). Run again, the repair may correct a note that is itself a repair, never a normal one:
it appends a second note naming the first by its sequence number (`corrects`), and reconcile then uses the second.

A slice (24.21, S5-E): the ledger holds the fills of a small slice (say $2,000) of a bigger account (say
$100,000), so the broker's cash is the account's. With the account's cash at the start (the argument
account_starting_cash, or "account_usd" on the starting_cash note) the broker's cash is read as the slice's:
broker cash less account_starting_cash plus the slice's starting cash. Without it, cash is compared as it is.
"""
import math
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation


@dataclass
class Report:
    ok: bool
    differences: list = field(default_factory=list)   # dicts: item, ledger, broker, diff
    ledger_cash: float = None
    ledger_positions: dict = field(default_factory=dict)
    fills: int = 0          # the `fill` records the report was rebuilt from, after the broker filter (31.2, A4)

    def to_payload(self):
        return {"ok": self.ok, "differences": self.differences, "ledger_cash": self.ledger_cash,
                "ledger_positions": self.ledger_positions, "fills": self.fills}


def record_starting_cash(ledger, usd, broker=None, account_usd=None):
    """account_usd: the whole account's cash when a slice (usd) of it starts, so reconcile can compare the slice."""
    p = {"msg": "starting_cash", "usd": float(usd)}
    if broker:
        p["broker"] = broker
    if account_usd is not None:
        p["account_usd"] = float(account_usd)
    return ledger.append("note", p)


def _good_usd(v):
    return type(v) in (int, float) and math.isfinite(v) and v > 0


def _finite(v):
    """float(v) when it is a finite number, else None (NaN, infinity, None and text are not numbers)."""
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def _check_tolerance(name, v):
    x = _finite(v)
    if x is None or x < 0 or type(v) is bool:
        raise ValueError(f"{name} must be a finite number at or above 0, not {v!r}")


def _note_applies(p, broker, current_seq):
    """Whether a starting_cash note's payload is the one to use: the first of this broker (or of none), then only a
    repair's correction that names the note in use by its sequence number."""
    if p.get("broker") not in (None, broker):
        return False
    return current_seq is None or (p.get("repair") is True and p.get("corrects") == current_seq)


def reconcile(ledger, broker_positions, broker_cash, tolerance, starting_cash=None,
              qty_tolerance=1e-6, broker=None, record=True, account_starting_cash=None):
    """tolerance is in USD (cash); qty_tolerance in shares. broker filters fills by their
    "broker" field (SimBroker fills have none, so leave None for it). A starting_cash note counts when it
    names no broker or the same one. account_starting_cash: see the module note (a slice of an account).
    A broker cash or quantity that is not a finite number (27.10, D107) is a difference, never a match; a
    tolerance that is not a finite number at or above 0 raises ValueError before anything is read or written."""
    _check_tolerance("tolerance", tolerance)
    _check_tolerance("qty_tolerance", qty_tolerance)
    diffs, pos, start = [], {}, starting_cash
    acct, acct_set = account_starting_cash, account_starting_cash is not None
    cash, note_seq, given, n_fills = None, None, start is not None, 0
    for r in ledger:
        p = r["payload"]
        if r["kind"] == "note" and p.get("msg") == "starting_cash":
            if _note_applies(p, broker, note_seq):
                note_seq = r["seq"]
                if not given:
                    start = float(p["usd"])
                if account_starting_cash is None and "account_usd" in p:
                    acct, acct_set = p["account_usd"], True
            continue
        if broker is not None and p.get("broker") != broker:
            continue
        if r["kind"] == "fill":
            n_fills += 1
            q, px, fee = float(p["qty"]), float(p["price"]), float(p.get("fee", 0.0) or 0.0)
            mult = float(p.get("multiplier", 1) or 1)       # an option fill: 100 shares a contract
            sign = 1 if p["side"] == "buy" else -1
            pos[p["symbol"]] = pos.get(p["symbol"], 0.0) + sign * q
            cash = (cash or 0.0) - sign * q * mult * px - fee
    broker_cash_n = _finite(broker_cash)
    cash_bad = broker_cash_n is None
    if cash_bad:
        diffs.append({"item": "cash: the broker's cash is not a finite number", "ledger": None, "broker": None,
                      "diff": None})
    if start is None:
        diffs.append({"item": "starting_cash", "ledger": None, "broker": None,
                      "diff": "no starting-cash record: cannot reconcile"})
        led_cash = None
    else:
        led_cash = start + (cash or 0.0)
        if cash_bad:
            pass                                        # reported above, with or without a starting cash
        elif acct_set and not _good_usd(acct):
            diffs.append({"item": "account_starting_cash", "ledger": None, "broker": None,
                          "diff": "account starting cash is not a positive number: cannot compare the slice"})
        else:
            broker_cash = broker_cash_n
            if acct_set:
                broker_cash = broker_cash - float(acct) + start       # the account's cash read as the slice's
            d = broker_cash - led_cash
            if abs(d) > tolerance:
                diffs.append({"item": "cash", "ledger": led_cash, "broker": broker_cash, "diff": d})
    pos = {s: q for s, q in pos.items() if abs(q) > qty_tolerance}
    bp, bad_qty = {}, []
    for s, q in dict(broker_positions).items():
        n = _finite(q)
        if n is None:
            bad_qty.append(s)
        elif abs(n) > qty_tolerance:
            bp[s] = n
    for s in sorted(bad_qty):
        diffs.append({"item": f"position:{s}: the broker's quantity is not a finite number",
                      "ledger": pos.get(s, 0.0), "broker": None, "diff": None})
    for s in sorted((set(pos) | set(bp)) - set(bad_qty)):
        d = bp.get(s, 0.0) - pos.get(s, 0.0)
        if abs(d) > qty_tolerance:
            diffs.append({"item": f"position:{s}", "ledger": pos.get(s, 0.0),
                          "broker": bp.get(s, 0.0), "diff": d})
    rep = Report(not diffs, diffs, led_cash, pos, n_fills)
    if record:
        ledger.append("reconcile", rep.to_payload())
    return rep


def reconcile_broker(ledger, broker, tolerance, starting_cash=None, **kw):
    """Convenience: read positions()/cash() from a Broker (e.g. SimBroker, whose
    starting_cash property is used when none is given)."""
    if starting_cash is None:
        starting_cash = getattr(broker, "starting_cash", None)
    return reconcile(ledger, broker.positions(), broker.cash(), tolerance,
                     starting_cash=starting_cash, **kw)


# --- 31.9 (A?start-cash-repair): a one-time repair of a ledger with fills and no starting-cash note ---------------
REPAIR_QTY_TOLERANCE = Decimal("0.000001")     # shares: the same default as reconcile's qty_tolerance
REPAIR_PRICE_TOLERANCE = Decimal("0.0001")     # USD a share: a hundredth of a cent, for the average of partial fills
REPAIR_CASH_TOLERANCE = Decimal("1")           # USD: a repair note this close to the new figure stands (D143's tolerance)


@dataclass
class RepairResult:
    ok: bool
    reasons: list = field(default_factory=list)    # why it refused; empty when ok
    fills_checked: int = 0
    account_usd: Decimal = None                    # the account's cash worked back to before the first fill


def _dec(v):
    """Decimal of a finite number (never of a bool), else None."""
    if type(v) is bool or v is None:
        return None
    try:
        d = Decimal(str(v))
    except (InvalidOperation, ValueError):
        return None
    return d if d.is_finite() else None


def _plain_symbol(s):
    return str(s).replace("/", "")


def slice_order_ids(ledger, broker):
    """The client order ids the broker is asked about for a repair: every fill's, and every `order` record's of
    this broker that has not ended without reaching it (a `refusal`, or an `order_final` of status not_received).
    The caller reads each from the broker and passes them to repair_starting_cash."""
    ids, ended, filled = [], set(), set()
    for r in ledger:
        p = r["payload"]
        coid = p.get("client_order_id")
        if p.get("broker") != broker or not coid:
            continue
        if r["kind"] == "refusal" or (r["kind"] == "note" and p.get("msg") == "order_final"
                                      and p.get("status") == "not_received"):
            ended.add(coid)
        elif r["kind"] in ("order", "fill"):
            if coid not in ids:
                ids.append(coid)
            if r["kind"] == "fill":
                filled.add(coid)
    return [c for c in ids if c not in ended or c in filled]


def repair_starting_cash(ledger, broker_orders, broker_cash, usd, broker=None, record=True):
    """Write the starting-cash note on a ledger that has fills and no note (D142 keeps a note from being guessed;
    this is its one exception, D?start-cash-repair). It writes only when every fill of `broker` in the ledger is
    matched by the broker's own list: broker_orders maps each client order id to {"symbol", "side", "qty",
    "price"}, the order's cumulative fill at the broker (qty 0 and price None when nothing filled). The ledger's
    fills of one order add up to that order's fill (quantity within 1e-6 share, price within 0.0001 USD). Any
    ledger fill with no client order id or no broker order, any broker fill the ledger lacks (an order of the slice
    that filled more or other than its fills say), any slice order the broker gave no answer for, a note already
    there (for this broker or none), no fill at all, or a broker cash that is not a finite number, refuses and
    writes nothing. One note may be there: a repair's own, which is corrected when the cash worked back now is more
    than REPAIR_CASH_TOLERANCE from its account_usd (the new note carries `corrects`, its sequence number, and
    `was_account_usd`). A correction takes the account's cash as right, so it also takes in any real cash gap there
    is: it is run by hand, once the cause of the gap is known. The note is `starting_cash` with usd (the slice's), the broker tag, account_usd (the broker's
    cash worked back to before the first fill: cash now, plus what the fills spent, less what they returned, plus
    fees), `repair: true` and `fills_checked`. Money is Decimal. Sends nothing to the broker; the caller reads it."""
    why, old = [], None
    for r in ledger:
        p = r["payload"]
        if r["kind"] == "note" and p.get("msg") == "starting_cash" \
                and _note_applies(p, broker, None if old is None else old["seq"]):
            old = r
    was = _dec(old["payload"].get("account_usd")) if old is not None else None
    if old is not None and (old["payload"].get("repair") is not True or was is None):
        why.append("a starting-cash note already exists: nothing to repair")
    cash = _dec(broker_cash)
    if cash is None:
        why.append("the broker's cash is not a finite number")
    usd_d = _dec(usd)
    if usd_d is None or usd_d <= 0:
        why.append("the slice's starting cash is not a positive number")
    fills = [r["payload"] for r in ledger if r["kind"] == "fill" and (broker is None or r["payload"].get("broker") == broker)]
    if not fills:
        why.append("the ledger has no fill: D142's normal path writes the note")
    if why:
        return RepairResult(False, why)
    by_order, spent = {}, Decimal(0)
    for p in fills:
        coid = p.get("client_order_id")
        q, px = _dec(p.get("qty")), _dec(p.get("price"))
        fee = _dec(p.get("fee", 0) or 0)
        mult = _dec(p.get("multiplier", 1) or 1)
        if not coid or q is None or px is None or fee is None or mult is None or p.get("side") not in ("buy", "sell"):
            why.append(f"a ledger fill is unreadable or has no client order id ({p.get('symbol')} {p.get('side')})")
            continue
        e = by_order.setdefault(coid, {"symbol": _plain_symbol(p.get("symbol")), "side": p["side"], "qty": Decimal(0),
                                       "notional": Decimal(0), "n": 0, "mixed": False})
        if (e["symbol"], e["side"]) != (_plain_symbol(p.get("symbol")), p["side"]):
            e["mixed"] = True
        e["qty"] += q
        e["notional"] += q * px
        e["n"] += 1
        sign = 1 if p["side"] == "buy" else -1
        spent += sign * q * mult * px + fee
    ids = set(slice_order_ids(ledger, broker)) | set(by_order)
    for coid in sorted(ids):
        b = broker_orders.get(coid) if isinstance(broker_orders, dict) else None
        e = by_order.get(coid)
        if b is None:
            why.append(f"the broker gave no answer for order {coid}")
            continue
        bq = _dec(b.get("qty"))
        bp = _dec(b.get("price")) if b.get("price") is not None else None
        if bq is None or bq < 0 or (bq > 0 and (bp is None or bp <= 0)):
            why.append(f"order {coid}: the broker's fill is not readable")
            continue
        if e is None:
            if bq > 0:
                why.append(f"order {coid}: the broker filled {bq} and the ledger has no fill for it")
            continue
        if e["mixed"] or (e["symbol"], e["side"]) != (_plain_symbol(b.get("symbol")), str(b.get("side")).lower()):
            why.append(f"order {coid}: symbol or side differs from the broker's")
        elif abs(e["qty"] - bq) > REPAIR_QTY_TOLERANCE:
            why.append(f"order {coid}: the ledger's fills add up to {e['qty']}, the broker's to {bq}")
        elif e["qty"] > 0 and abs(e["notional"] / e["qty"] - bp) > REPAIR_PRICE_TOLERANCE:
            why.append(f"order {coid}: the ledger's average price is {e['notional'] / e['qty']:.6f}, the broker's {bp}")
    if why:
        return RepairResult(False, why)
    acct = cash + spent
    if acct <= 0:
        return RepairResult(False, [f"the account's cash worked back is {acct}, not a positive number"])
    if old is not None and abs(acct - was) <= REPAIR_CASH_TOLERANCE:
        return RepairResult(False, ["a starting-cash note already exists and agrees with the broker: nothing to repair"])
    if record:
        note = {"msg": "starting_cash", "usd": float(usd_d), "account_usd": float(acct), "repair": True,
                "fills_checked": len(fills)}
        if broker:
            note["broker"] = broker
        if old is not None:
            note.update(corrects=old["seq"], was_account_usd=float(was))
        ledger.append("note", note)
    return RepairResult(True, [], len(fills), acct)

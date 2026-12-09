"""Reconcile the ledger against a broker (ADR-0013: statement must reconcile with the log).

reconcile(ledger, broker_positions, broker_cash, tolerance) rebuilds positions and cash
from the ledger: starting cash (note with msg "starting_cash", or the starting_cash
argument) plus every "fill" record (buys cost qty*price + fee, sells return qty*price - fee; an option fill
carries multiplier 100 and counts qty*multiplier*price).
It compares them with the broker's and returns a Report. The report is appended to the
ledger as kind "reconcile" unless record=False. Read-only against the broker. The record carries
"fills", the number of fill records it was rebuilt from (31.2); a record written before that has none.

A slice (24.21, S5-E): the ledger holds the fills of a small slice (say $2,000) of a bigger account (say
$100,000), so the broker's cash is the account's. With the account's cash at the start (the argument
account_starting_cash, or "account_usd" on the starting_cash note) the broker's cash is read as the slice's:
broker cash less account_starting_cash plus the slice's starting cash. Without it, cash is compared as it is.
"""
import math
from dataclasses import dataclass, field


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
    cash, note_seen, n_fills = None, False, 0
    for r in ledger:
        p = r["payload"]
        if r["kind"] == "note" and p.get("msg") == "starting_cash":
            if note_seen is False and p.get("broker") in (None, broker):      # the first note that applies
                note_seen = True
                if start is None:
                    start = float(p["usd"])
                if not acct_set and "account_usd" in p:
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

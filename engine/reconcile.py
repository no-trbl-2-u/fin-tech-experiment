"""Reconcile the ledger against a broker (ADR-0013: statement must reconcile with the log).

reconcile(ledger, broker_positions, broker_cash, tolerance) rebuilds positions and cash
from the ledger: starting cash (note with msg "starting_cash", or the starting_cash
argument) plus every "fill" record (buys cost qty*price + fee, sells return qty*price - fee; an option fill
carries multiplier 100 and counts qty*multiplier*price).
It compares them with the broker's and returns a Report. The report is appended to the
ledger as kind "reconcile" unless record=False. Read-only against the broker.
"""
from dataclasses import dataclass, field


@dataclass
class Report:
    ok: bool
    differences: list = field(default_factory=list)   # dicts: item, ledger, broker, diff
    ledger_cash: float = None
    ledger_positions: dict = field(default_factory=dict)

    def to_payload(self):
        return {"ok": self.ok, "differences": self.differences, "ledger_cash": self.ledger_cash,
                "ledger_positions": self.ledger_positions}


def record_starting_cash(ledger, usd, broker=None):
    p = {"msg": "starting_cash", "usd": float(usd)}
    if broker:
        p["broker"] = broker
    return ledger.append("note", p)


def reconcile(ledger, broker_positions, broker_cash, tolerance, starting_cash=None,
              qty_tolerance=1e-6, broker=None, record=True):
    """tolerance is in USD (cash); qty_tolerance in shares. broker filters fills by their
    "broker" field (SimBroker fills have none, so leave None for it)."""
    diffs, pos, start = [], {}, starting_cash
    cash = None
    for r in ledger:
        p = r["payload"]
        if broker is not None and p.get("broker") != broker:
            continue
        if r["kind"] == "note" and p.get("msg") == "starting_cash" and start is None:
            start = float(p["usd"])
        elif r["kind"] == "fill":
            q, px, fee = float(p["qty"]), float(p["price"]), float(p.get("fee", 0.0) or 0.0)
            mult = float(p.get("multiplier", 1) or 1)       # an option fill: 100 shares a contract
            sign = 1 if p["side"] == "buy" else -1
            pos[p["symbol"]] = pos.get(p["symbol"], 0.0) + sign * q
            cash = (cash or 0.0) - sign * q * mult * px - fee
    if start is None:
        diffs.append({"item": "starting_cash", "ledger": None, "broker": None,
                      "diff": "no starting-cash record: cannot reconcile"})
        led_cash = None
    else:
        led_cash = start + (cash or 0.0)
        d = float(broker_cash) - led_cash
        if abs(d) > tolerance:
            diffs.append({"item": "cash", "ledger": led_cash, "broker": float(broker_cash), "diff": d})
    pos = {s: q for s, q in pos.items() if abs(q) > qty_tolerance}
    bp = {s: float(q) for s, q in dict(broker_positions).items() if abs(float(q)) > qty_tolerance}
    for s in sorted(set(pos) | set(bp)):
        d = bp.get(s, 0.0) - pos.get(s, 0.0)
        if abs(d) > qty_tolerance:
            diffs.append({"item": f"position:{s}", "ledger": pos.get(s, 0.0),
                          "broker": bp.get(s, 0.0), "diff": d})
    rep = Report(not diffs, diffs, led_cash, pos)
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

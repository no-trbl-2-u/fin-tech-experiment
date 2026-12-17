"""Writes the cockpit's options-pot fixtures (spec 41, options chunks): one small made-up history of the options spread
pot in the shapes the broker and the pot's ledger really have. Run: python3 cockpit/test/fixtures/make_options_fixtures.py
It writes next to itself: orders-options.json (the broker's order list, two-leg parents with nested legs),
positions-options.json (the account's option positions, with a current price) and ledger-options.jsonl (the pot's
hash-chained ledger of the same history). Every id and amount is made up; no key, secret or account number is in here.

The history ("now" is 2026-12-12 23:30 UTC, the same moment as the other fixtures):
  O1  12-10 open  debit  SPY call 717/722, 3 contracts, net 2.10; 12-11 one contract closed at net 2.45
  O2  12-10 open  credit QQQ put  595/600, 2 contracts, net 1.45 (held back: width 5 x 100 x 2)
  O3  12-11 open  debit  IWM call 240/245, 4 contracts ordered, 1 filled at net 1.95, the order still open
  O4  12-11 an unfilled order, cancelled (no money)
and one `marks` note on 12-11 (SPY 2.60, QQQ 1.20, IWM 2.10 a share).
"""
import json
import sys
from decimal import Decimal as D
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from engine import ledger as L  # noqa: E402

OUT = ROOT / "cockpit" / "test" / "fixtures"
BROKER = "alpaca_paper_osp"
EXP = "2027-01-15"


def js(o):
    return json.dumps(o, indent=2) + "\n"


def s(x):
    return format(D(str(x)).normalize(), "f")


def occ(root, expiry, right, strike):
    y, m, d = expiry[2:4], expiry[5:7], expiry[8:10]
    return f"{root}{y}{m}{d}{right}{int(round(strike * 1000)):08d}"


def uid(prefix, n):
    return f"{prefix}-0000-4000-8000-{n:012d}"


# one spec for each order: everything the broker and the ledger say about it comes from here
SPECS = [
    dict(n=1, root="SPY", right="C", kind="debit", intent="open", long=717.0, short=722.0, qty=3, filled=3, lpx="8.40", spx="6.30",
         limit="2.10", at="2026-12-10T15:20:11Z", status="filled", target="3.20", stop="1.40", exit_by="2027-01-08"),
    dict(n=2, root="QQQ", right="P", kind="credit", intent="open", long=595.0, short=600.0, qty=2, filled=2, lpx="3.10", spx="4.55",
         limit="1.40", at="2026-12-10T16:02:40Z", status="filled", target="0.70", stop="2.60", exit_by="2027-01-08"),
    dict(n=3, root="IWM", right="C", kind="debit", intent="open", long=240.0, short=245.0, qty=4, filled=1, lpx="5.50", spx="3.55",
         limit="2.00", at="2026-12-11T15:41:05Z", status="partially_filled", target="3.10", stop="1.20", exit_by="2027-01-08"),
    dict(n=4, root="SPY", right="C", kind="debit", intent="close", long=717.0, short=722.0, qty=1, filled=1, lpx="9.10", spx="6.65",
         limit="2.40", at="2026-12-11T19:03:22Z", status="filled"),
    dict(n=5, root="SPY", right="C", kind="debit", intent="open", long=722.0, short=727.0, qty=2, filled=0, lpx=None, spx=None,
         limit="1.90", at="2026-12-11T16:10:00Z", status="canceled", target="3.00", stop="1.20", exit_by="2027-01-08"),
]
MARKS = {"SPY|2027-01-15|call|717|722": "2.60", "QQQ|2027-01-15|put|595|600": "1.20", "IWM|2027-01-15|call|240|245": "2.10"}
MARK_AT = "2026-12-11T20:00:00Z"
PRICES = {  # the account's option prices a share, as the positions' current_price (the marks above are these differences)
    occ("SPY", EXP, "C", 717.0): "10.30", occ("SPY", EXP, "C", 722.0): "7.70",
    occ("QQQ", EXP, "P", 595.0): "2.40", occ("QQQ", EXP, "P", 600.0): "3.60",
    occ("IWM", EXP, "C", 240.0): "6.15", occ("IWM", EXP, "C", 245.0): "4.05",
}


def coid(sp):
    return f"osp-2026-12-{sp['at'][8:10]}-{sp['n']}-{sp['n']:08x}"


def key(sp):
    return f"{sp['root']}|{EXP}|{'call' if sp['right'] == 'C' else 'put'}|{s(sp['long'])}|{s(sp['short'])}"


def orders():
    out = []
    for sp in SPECS:
        o_id = uid("f1000000", sp["n"])
        opens = sp["intent"] == "open"
        lsym, ssym = occ(sp["root"], EXP, sp["right"], sp["long"]), occ(sp["root"], EXP, sp["right"], sp["short"])
        # an open buys the long leg and sells the short; a close reverses both
        legs_spec = [(lsym, "buy" if opens else "sell", "buy_to_open" if opens else "sell_to_close", sp["lpx"]),
                     (ssym, "sell" if opens else "buy", "sell_to_open" if opens else "buy_to_close", sp["spx"])]
        pays = opens == (sp["kind"] == "debit")            # the limit price is positive when the order pays
        limit = sp["limit"] if pays else "-" + sp["limit"]
        legs = []
        for i, (sym, side, intent, px) in enumerate(legs_spec):
            filled = sp["filled"] > 0
            legs.append({
                "id": uid("f2000000", sp["n"] * 10 + i), "client_order_id": uid("f3000000", sp["n"] * 10 + i), "created_at": sp["at"].replace(":11Z", ":00Z"),
                "updated_at": sp["at"], "submitted_at": sp["at"], "filled_at": sp["at"] if filled else None, "expired_at": None,
                "canceled_at": sp["at"] if sp["status"] == "canceled" else None, "failed_at": None, "replaced_at": None, "replaced_by": None, "replaces": None,
                "asset_id": uid("5b000000", sp["n"] * 10 + i), "symbol": sym, "asset_class": "us_option", "notional": None, "qty": str(sp["qty"]),
                "filled_qty": str(sp["filled"]), "filled_avg_price": px, "order_class": "mleg", "order_type": "limit", "type": "limit", "side": side,
                "position_intent": intent, "time_in_force": "day", "limit_price": None, "stop_price": None, "status": sp["status"],
                "extended_hours": False, "legs": None, "ratio_qty": "1", "trail_percent": None, "trail_price": None, "hwm": None})
        net = None
        if sp["filled"] > 0:      # the parent's own figure: a net price, signed. The page never reads it (only the legs are priced).
            d = abs(D(sp["lpx"]) - D(sp["spx"]))
            net = s(d if pays else -d)
        out.append({
            "id": o_id, "client_order_id": coid(sp), "created_at": legs[0]["created_at"], "updated_at": sp["at"], "submitted_at": sp["at"],
            "filled_at": sp["at"] if sp["filled"] == sp["qty"] else None, "expired_at": None, "canceled_at": sp["at"] if sp["status"] == "canceled" else None,
            "failed_at": None, "replaced_at": None, "replaced_by": None, "replaces": None, "asset_id": "", "symbol": "", "asset_class": "",
            "notional": None, "qty": str(sp["qty"]), "filled_qty": str(sp["filled"]), "filled_avg_price": net, "order_class": "mleg", "order_type": "limit",
            "type": "limit", "side": "", "position_intent": "", "time_in_force": "day", "limit_price": limit, "stop_price": None, "status": sp["status"],
            "extended_hours": False, "legs": legs, "trail_percent": None, "trail_price": None, "hwm": None})
    out.sort(key=lambda o: o["created_at"])
    return out


def positions():
    """The account's option positions after the history: each leg of each held unit, quantity in contracts, signed by side."""
    held = {}
    for sp in SPECS:
        if sp["filled"] == 0:
            continue
        sign = 1 if sp["intent"] == "open" else -1
        for sym, side in ((occ(sp["root"], EXP, sp["right"], sp["long"]), 1), (occ(sp["root"], EXP, sp["right"], sp["short"]), -1)):
            held[sym] = held.get(sym, 0) + sign * side * sp["filled"]
    out = []
    for i, (sym, q) in enumerate(sorted(held.items())):
        if q == 0:
            continue
        px = D(PRICES[sym])
        out.append({"asset_id": uid("5b000000", 900 + i), "symbol": sym, "exchange": "", "asset_class": "us_option", "asset_marginable": True,
                    "qty": str(abs(q)), "avg_entry_price": "0", "side": "long" if q > 0 else "short", "market_value": s(px * 100 * q),
                    "cost_basis": "0", "unrealized_pl": "0", "unrealized_plpc": "0", "unrealized_intraday_pl": "0", "unrealized_intraday_plpc": "0",
                    "current_price": s(px), "lastday_price": s(px), "change_today": "0", "qty_available": str(abs(q))})
    return out


def ts(t, us="000000"):
    return t.replace("Z", f".{us}+00:00")


def chain(rows):
    prev, out = "0" * 64, []
    for i, (t, kind, payload) in enumerate(rows, 1):
        rec = {"seq": i, "ts_utc": t, "kind": kind, "payload": payload, "prev_hash": prev}
        rec["hash"] = L._hash(rec)
        prev = rec["hash"]
        out.append(rec)
    return "".join(L._canonical(r) + "\n" for r in out)


def ledger():
    rows = []
    for sp in SPECS:
        width = abs(sp["long"] - sp["short"])
        limit = float(sp["limit"])
        max_loss = round(sp["qty"] * 100 * (limit if sp["kind"] == "debit" else width - limit), 2)
        order = {"broker": BROKER, "client_order_id": coid(sp), "intent": sp["intent"], "unit": key(sp), "underlying": sp["root"], "expiry": EXP,
                 "right": "call" if sp["right"] == "C" else "put", "long_symbol": occ(sp["root"], EXP, sp["right"], sp["long"]),
                 "short_symbol": occ(sp["root"], EXP, sp["right"], sp["short"]), "long_strike": sp["long"], "short_strike": sp["short"],
                 "qty": sp["qty"], "net_side": sp["kind"], "limit_net": limit, "max_loss_usd": max_loss, "order_class": "mleg"}
        if sp["intent"] == "open":
            order.update(target_net=float(sp["target"]), stop_net=float(sp["stop"]), exit_by=sp["exit_by"])
        sent = sp["at"].replace(":11Z", ":00Z")
        rows.append((ts(sent, "100000"), "order", order))
        if sp["filled"] > 0:
            lpx, spx = D(sp["lpx"]), D(sp["spx"])
            net = lpx - spx if sp["kind"] == "debit" else spx - lpx
            rows.append((ts(sp["at"], "500000"), "fill", {
                "broker": BROKER, "client_order_id": coid(sp), "intent": sp["intent"], "unit": key(sp), "qty": sp["filled"], "net_side": sp["kind"],
                "net_price": float(net), "long_price": float(lpx), "short_price": float(spx), "fees_usd": 0.0, "filled_at": sp["at"].replace("Z", "+00:00")}))
        if sp["status"] in ("filled", "canceled"):
            rows.append((ts(sp["at"], "900000"), "note", {"broker": BROKER, "msg": "order_final", "client_order_id": coid(sp), "status": sp["status"]}))
    rows.append((ts(MARK_AT, "200000"), "note", {"broker": BROKER, "msg": "marks", "at": MARK_AT, "units": {
        k: {"value": float(v), "basis": "quote"} for k, v in MARKS.items()}, "shadow": {}}))
    rows.sort(key=lambda r: r[0])
    return chain(rows)


def main():
    (OUT / "orders-options.json").write_text(js(orders()), encoding="utf-8")
    (OUT / "positions-options.json").write_text(js(positions()), encoding="utf-8")
    (OUT / "ledger-options.jsonl").write_text(ledger(), encoding="utf-8")
    print("wrote orders-options.json, positions-options.json, ledger-options.jsonl")


if __name__ == "__main__":
    main()

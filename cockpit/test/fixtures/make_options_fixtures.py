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
and `marks` notes on 12-10 (SPY 2.35, QQQ 1.30) and 12-11 (SPY 2.60, QQQ 1.20, IWM 2.10 a share).

The ledger also holds one line of each kind the options scripts write beside the orders (plan 41, options view): a `decision`
before each open (the agent's reason and the inputs it read), a `close_request` with its `why` (the session's close and a guard's),
a `refusal` carrying `facts` and `order_size` and one in the old shape (no facts), a `shadow_open` with its marks, an `agent_hold`
and two `guard_run` notes. `ledger-options-halt.jsonl` is the same ledger with an `assignment_seen` note and the halt latch it sets.
The story's guard due date (2026-12-11) is made up: the fixture world is not a day the guard would have closed anything.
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


SHADOW_KEY = "SPY|2027-01-15|call|727|732"
SPY_KEY, QQQ_KEY = "SPY|2027-01-15|call|717|722", "QQQ|2027-01-15|put|595|600"


def decision(sp):
    """The agent's decision file as the ledger holds it (engine/spreadtrade/decision.py: thirteen keys)."""
    words = {1: "SPY has held above 717 on rising volume for three sessions; a call debit spread risks the net paid and the target sits under the next shelf at 722.",
             2: "QQQ rejected 600 twice on falling volume; a put credit spread sold at 600 keeps the max loss at the width less the credit.",
             3: "IWM broke out of a two-week range on the largest volume of the month; the 240/245 call debit spread is cheap against the move.",
             5: "SPY 722/727 is the roll of the first spread one shelf higher if the move holds past 722."}[sp["n"]]
    return {"underlying": sp["root"], "kind": sp["kind"], "right": "call" if sp["right"] == "C" else "put", "expiry": EXP,
            "long_strike": sp["long"], "short_strike": sp["short"], "limit_net": float(sp["limit"]), "target_net": float(sp["target"]),
            "stop_net": float(sp["stop"]), "exit_by": sp["exit_by"], "reason": words,
            "inputs": [{"kind": "bars", "ref": sp["root"] + " daily bars, 20 sessions", "time": sp["at"][:10] + "T14:30:00Z"},
                       {"kind": "chain", "ref": sp["root"] + " chain " + EXP, "time": sp["at"][:10] + "T15:15:00Z"}],
            "written_at": sp["at"].replace(":11Z", ":00Z")}


def extras(halt):
    """The notes, refusals and guard runs of the story, as (ts, kind, payload) rows."""
    r = []
    note = lambda t, us, msg, body: r.append((ts(t, us), "note", {"broker": BROKER, "msg": msg, **body}))
    note("2026-12-10T20:00:00Z", "100000", "marks", {"at": "2026-12-10T20:00:00Z", "units": {
        SPY_KEY: {"value": 2.35, "basis": "quote"}, QQQ_KEY: {"value": 1.3, "basis": "quote"}}, "shadow": {}})
    guard = {"source": "spread_guard", "activities_read": True, "assignments": [], "cancels": [], "closed": [], "pending": [], "refresh": [],
             "warnings": [], "would_close": []}
    note("2026-12-10T20:46:00Z", "000000", "guard_run", {**guard, "date": "2026-12-10", "at": "2026-12-10T20:46:00Z", "due": [], "skipped": [],
                                                           "codes": [], "outcome": "ok"})
    # a refusal over a number: the governor's facts and the order's size, then the shadow unit kept for it
    dd = {"underlying": "SPY", "kind": "debit", "right": "call", "expiry": EXP, "long_strike": 727.0, "short_strike": 732.0, "limit_net": 2.2,
          "target_net": 3.4, "stop_net": 1.5, "exit_by": "2027-01-08", "written_at": "2026-12-11T17:29:50Z",
          "reason": "SPY is pushing 727 on the day's heaviest volume; one shelf above the open spread is the next target.",
          "inputs": [{"kind": "quote", "ref": "SPY 727/732 call net quote", "time": "2026-12-11T17:29:00Z"}]}
    r.append((ts("2026-12-11T17:30:00Z", "000000"), "refusal", {
        "source": "spread_order", "broker": BROKER, "command": "open", "dry": False, "decision": dd, "unit": SHADOW_KEY, "qty": 4,
        "codes": ["governor"], "reasons": ["governor: spread: most possible loss exceeds spread_max_loss_pct of equity"],
        "facts": [{"code": "spread_max_loss", "rule": "most possible loss within spread_max_loss_pct of equity", "limit_key": "spread_max_loss_pct",
                   "limit": 10.0, "cap": 200.0, "measured": 880.0, "unit": "usd"}],
        "order_size": {"symbol": SHADOW_KEY, "side": "open", "qty": 4, "est_price": 2.2, "notional_usd": 880.0}}))
    note("2026-12-11T17:30:00Z", "500000", "shadow_open", {
        "shadow_id": "shadow-2026-12-11-00ab12cd", "unit": SHADOW_KEY, "underlying": "SPY", "expiry": EXP, "right": "call",
        "long_symbol": occ("SPY", EXP, "C", 727.0), "short_symbol": occ("SPY", EXP, "C", 732.0), "long_strike": 727.0, "short_strike": 732.0,
        "width": 5.0, "net_side": "debit", "qty": 4, "limit_net": 2.2, "entry_net": 2.2, "price_basis": "limit", "max_loss_per_contract": 220.0,
        "target_net": 3.4, "stop_net": 1.5, "exit_by": "2027-01-08", "refused_for": ["governor"],
        "reasons": ["governor: spread: most possible loss exceeds spread_max_loss_pct of equity"], "decision": dd, "quotes": {},
        "at": "2026-12-11T17:30:00Z", "pot": {"session_date": "2026-12-11", "cash": 1900.0, "equity": 2000.0}})
    # a refusal in the old shape: sentences and codes, no facts
    r.append((ts("2026-12-11T14:50:00Z", "000000"), "refusal", {
        "source": "spread_order", "broker": BROKER, "command": "close", "dry": False, "unit": QQQ_KEY, "qty": 1, "limit_net": 0.55,
        "codes": ["limit_invalid"], "reasons": ["limit_invalid: --limit-net 0.55 must be above 0 and below the width 5, in whole cents"],
        "decision": None}))
    note("2026-12-11T18:15:00Z", "000000", "agent_hold", {
        "source": "spread_order", "unit": SPY_KEY, "qty_held": 2, "at": "2026-12-11T18:15:00Z",
        "reason": "Mark 2.55 is under the 3.2 target and over the 1.4 stop; volume on the underlying is falling, so nothing forces an exit.",
        "inputs": [{"kind": "quote", "ref": "SPY 717/722 net quote", "time": "2026-12-11T18:14:00Z"}]})
    note("2026-12-11T20:30:00Z", "000000", "marks", {"at": "2026-12-11T20:30:00Z", "units": {k: {"value": float(v), "basis": "quote"} for k, v in MARKS.items()},
                                                    "shadow": {SHADOW_KEY: {"value": 2.45, "basis": "quote"}}})
    # the guard's own close of the QQQ unit: a request with why source guard, the account refused, the run says so
    r.append((ts("2026-12-11T20:45:30Z", "000000"), "note", {
        "msg": "close_request", "broker": BROKER, "client_order_id": "osp-2026-12-11-6-00000006", "intent": "close", "unit": QQQ_KEY, "qty": 2,
        "limit_net": 1.1, "reason": "guard: exit_by 2026-12-11 reached on 2026-12-11", "quotes": {}, "pot": {"session_date": "2026-12-11"},
        "why": {"kind": "exit_by", "rule": "exit_by 2026-12-11 is reached on 2026-12-11", "at": "2026-12-11T20:45:30Z", "mark": 1.2, "target_net": 0.7,
                "stop_net": 2.6, "exit_by": "2026-12-11", "source": "guard"}}))
    note("2026-12-11T20:46:00Z", "000000", "guard_run", {
        **{**guard, "activities_read": False}, "date": "2026-12-11", "at": "2026-12-11T20:46:00Z", "due": [QQQ_KEY],
        "skipped": [{"unit": QQQ_KEY, "price": "1.10", "price_basis": "mid", "qty": 2, "outcome": "refused", "client_order_id": "osp-2026-12-11-6-00000006",
                     "codes": ["adapter_refused"], "reasons": ["adapter_refused: broker: the account refused the close"]}],
        "codes": ["activities_unreadable", "due_left"], "outcome": "needs_owner"})
    if halt:
        act = {"id": "act-0001", "activity_type": "OPASN", "date": "2026-12-12", "symbol": occ("QQQ", EXP, "P", 600.0), "qty": "2"}
        note("2026-12-12T15:00:00Z", "000000", "assignment_seen", {"source": "spread_guard", "unit": QQQ_KEY, "activity": act,
                                                                    "activity_type": "OPASN", "symbol": act["symbol"], "at": "2026-12-12T15:00:00Z"})
        note("2026-12-12T15:00:00Z", "100000", "safety_latch_set", {"latch": "halt", "why": "an assignment, exercise or expiry was seen", "equity": 1990.0})
    return r


def ledger(halt=False):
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
        if sp["intent"] == "open":
            rows.append((ts(sent, "050000"), "decision", {
                "broker": BROKER, "client_order_id": coid(sp), "unit": key(sp), "qty": sp["qty"], "max_loss_usd": max_loss,
                "decision": decision(sp), "quotes": {"net": {"net_mid": s(abs(D(sp["lpx"] or "0") - D(sp["spx"] or "0")))}},
                "pot": {"session_date": sent[:10], "cash": 2000.0, "equity": 2000.0, "orders_today": 0}}))
        elif sp["intent"] == "close":
            rows.append((ts(sent.replace(":22Z", ":21Z"), "800000"), "note", {
                "msg": "close_request", "broker": BROKER, "client_order_id": coid(sp), "intent": "close", "unit": key(sp), "qty": sp["qty"],
                "limit_net": limit, "reason": "Taking one contract off after the mark held under the target for two reads and the bid thinned.",
                "quotes": {"net": {"net_mid": "2.45"}}, "pot": {"session_date": sent[:10], "cash": 1900.0, "equity": 2000.0, "orders_today": 3},
                "why": {"kind": "early", "rule": "none of target_net 3.2, stop_net 1.4 or exit_by 2027-01-08 is reached (mark 2.45)",
                        "at": "2026-12-11T19:03:21Z", "mark": 2.45, "target_net": 3.2, "stop_net": 1.4, "exit_by": "2027-01-08", "source": "session"}}))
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
    rows.extend(extras(halt))
    rows.sort(key=lambda r: r[0])
    return chain(rows)


def main():
    (OUT / "orders-options.json").write_text(js(orders()), encoding="utf-8")
    (OUT / "positions-options.json").write_text(js(positions()), encoding="utf-8")
    (OUT / "ledger-options.jsonl").write_text(ledger(), encoding="utf-8")
    (OUT / "ledger-options-halt.jsonl").write_text(ledger(halt=True), encoding="utf-8")
    print("wrote orders-options.json, positions-options.json, ledger-options.jsonl, ledger-options-halt.jsonl")


if __name__ == "__main__":
    main()

"""Writes the cockpit fixtures (spec 41, chunk 41.1): one small made-up history in the shapes the broker and the
ledgers really have. Run: python3 cockpit/test/fixtures/make_fixtures.py   (it writes next to itself and prints the
pots' numbers from the engine's own pots, which the README quotes). The ledgers are hash-chained, so they are written
by this script, not by hand. Every id and amount is made up; no key, secret or account number is in here.
"""
import json, sys, hashlib
from decimal import Decimal as D
from datetime import datetime, timezone
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from engine import ledger as L
OUT = ROOT / "cockpit" / "test" / "fixtures"
OUT.mkdir(parents=True, exist_ok=True)

def uid(prefix, n): return f"{prefix}-0000-4000-8000-{n:012d}"
def js(o): return json.dumps(o, indent=2) + "\n"
def s(x): return format(D(str(x)).normalize(), "f")

# ---- the history -----------------------------------------------------------------
NOW = "2026-12-12T23:30:00Z"
E1c, E1o = uid("e1000000", 1), uid("a1000000", 1)
E2c, E2o = uid("e1000000", 2), uid("a1000000", 2)
S1c, S1o, S1tp, S1sl = "dt-2026-12-11-1-" + uid("51000000", 1), uid("b1000000", 1), uid("b1000000", 2), uid("b1000000", 3)
S2c, S2o, S2sl, S2tp = "dt-2026-12-11-2-" + uid("51000000", 2), uid("b2000000", 1), uid("b2000000", 2), uid("b2000000", 3)
C1c = "cdt-2026-12-11-1-00000001"; C1o, C1so = uid("c1000000", 1), uid("c1000000", 2)
C2c = "cdt-2026-12-12-1-00000002"; C2o, C2so = uid("c2000000", 1), uid("c2000000", 2)
ASSET = {"QQQ": uid("5a000000", 1), "AAL": uid("5a000000", 2), "DAL": uid("5a000000", 3), "BTC/USD": uid("5a000000", 4), "ETH/USD": uid("5a000000", 5), "SPY": uid("5a000000", 6)}

def order(oid, coid, sym, side, created, filled_at, status, typ, tif, qty=None, notional=None, fq="0", fap=None,
          limit=None, stop=None, oc="", legs=None, asset_class="us_equity", intent=None):
    return {"id": oid, "client_order_id": coid, "created_at": created, "updated_at": filled_at or created,
            "submitted_at": created, "filled_at": filled_at, "expired_at": None, "canceled_at": (filled_at if status == "canceled" else None),
            "failed_at": None, "replaced_at": None, "replaced_by": None, "replaces": None, "asset_id": ASSET[sym], "symbol": sym,
            "asset_class": asset_class, "notional": notional, "qty": qty, "filled_qty": fq, "filled_avg_price": fap,
            "order_class": oc, "order_type": typ, "type": typ, "side": side,
            "position_intent": intent or ("buy_to_open" if side == "buy" else "sell_to_close"), "time_in_force": tif,
            "limit_price": limit, "stop_price": stop, "status": status, "extended_hours": False, "legs": legs,
            "trail_percent": None, "trail_price": None, "hwm": None}

def leg(oid, sym, typ, status, created, filled_at, qty, fq, fap, limit=None, stop=None):
    # a bracket leg: Alpaca gives it an id and a client_order_id of its own, with no track prefix
    return order(oid, oid.replace("0000-4000-8000", "1111-4111-8111"), sym, "sell", created, filled_at, status, typ, "gtc", qty=qty, fq=fq, fap=fap,
                 limit=limit, stop=stop, oc="bracket")

orders = [
    order(E1o, E1c, "QQQ", "buy", "2026-12-10T14:35:02.100000Z", "2026-12-10T14:35:04.300000Z", "filled", "market", "day", notional="500", fq="0.78125", fap="640"),
    order(S1o, S1c, "AAL", "buy", "2026-12-11T15:00:48.435820Z", "2026-12-11T15:01:49.374095Z", "filled", "market", "day", qty="45", fq="45", fap="12.67", oc="bracket", legs=[
        leg(S1tp, "AAL", "limit", "filled", "2026-12-11T15:00:48.435820Z", "2026-12-11T17:42:10.200000Z", "45", "45", "13.11", limit="13.11"),
        leg(S1sl, "AAL", "stop", "canceled", "2026-12-11T15:00:48.435820Z", "2026-12-11T17:42:10.250000Z", "45", "0", None, stop="12.45")]),
    order(S2o, S2c, "DAL", "buy", "2026-12-11T15:20:12.500000Z", "2026-12-11T15:20:50.100000Z", "filled", "market", "day", qty="5", fq="5", fap="50", oc="bracket", legs=[
        leg(S2tp, "DAL", "limit", "canceled", "2026-12-11T15:20:12.500000Z", "2026-12-11T18:05:33.400000Z", "5", "0", None, limit="54"),
        leg(S2sl, "DAL", "stop", "filled", "2026-12-11T15:20:12.500000Z", "2026-12-11T18:05:33.300000Z", "5", "5", "47.95", stop="48")]),
    order(E2o, E2c, "QQQ", "buy", "2026-12-11T14:35:02.400000Z", "2026-12-11T14:35:04.100000Z", "filled", "market", "day", notional="321", fq="0.5", fap="642"),
    order(C1o, C1c, "BTC/USD", "buy", "2026-12-11T19:30:05.761769Z", "2026-12-11T19:30:07.144823Z", "filled", "market", "gtc", qty="0.02", fq="0.02", fap="46800", asset_class="crypto", intent="buy_to_open"),
    order(C1so, C1c + "-stop", "BTC/USD", "sell", "2026-12-11T19:30:09.200000Z", "2026-12-11T20:41:11.300000Z", "filled", "stop_limit", "gtc", qty="0.01995", fq="0.01995", fap="46400", limit="46035", stop="46500", asset_class="crypto"),
    order(C2o, C2c, "ETH/USD", "buy", "2026-12-12T14:10:01.800000Z", "2026-12-12T14:10:03.200000Z", "filled", "market", "gtc", qty="0.5", fq="0.5", fap="1450", asset_class="crypto", intent="buy_to_open"),
    order(C2so, C2c + "-stop", "ETH/USD", "sell", "2026-12-12T14:10:06.100000Z", None, "new", "stop_limit", "gtc", qty="0.49875", fq="0", limit="1415.7", stop="1430", asset_class="crypto"),
]
orders.sort(key=lambda o: o["created_at"])   # oldest first, as the route asks
open_orders = [o for o in orders if o["status"] in ("new", "partially_filled", "accepted")]

fees = [
    {"id": "fee-0001", "activity_type": "FEE", "date": "2026-12-11", "net_amount": "-0.02", "symbol": "AAL", "qty": "-45", "per_share_amount": "0.000195", "description": "Regulatory fees on a sale"},
    {"id": "fee-0002", "activity_type": "FEE", "date": "2026-12-11", "net_amount": "-0.01", "symbol": "DAL", "qty": "-5", "per_share_amount": "0.000195", "description": "Regulatory fees on a sale"},
    {"id": "fee-0003", "activity_type": "CFEE", "date": "2026-12-11", "net_amount": "-2.34", "symbol": "BTC/USD", "qty": "-0.00005", "per_share_amount": "46800", "description": "Crypto fee, taken in the coin bought"},
    {"id": "fee-0004", "activity_type": "CFEE", "date": "2026-12-11", "net_amount": "-2.31", "symbol": "USD", "qty": "-2.31", "per_share_amount": "1", "description": "Crypto fee, taken in dollars on a sale"},
    {"id": "fee-0005", "activity_type": "CFEE", "date": "2026-12-12", "net_amount": "-1.8125", "symbol": "ETH/USD", "qty": "-0.00125", "per_share_amount": "1450", "description": "Crypto fee, taken in the coin bought"},
]

# ---- ledgers ----------------------------------------------------------------------
def chain(rows):
    prev, out = "0" * 64, []
    for i, (ts, kind, payload) in enumerate(rows, 1):
        rec = {"seq": i, "ts_utc": ts, "kind": kind, "payload": payload, "prev_hash": prev}
        rec["hash"] = L._hash(rec)
        prev = rec["hash"]
        out.append(rec)
    return "".join(L._canonical(r) + "\n" for r in out)

def ts(t, us="000000"): return t.replace("Z", f".{us}+00:00")
B = "alpaca_paper"
def intended(sym, px, qty, sig): return {"asset_class": "us_equity", "est_price": px, "order_type": "market", "qty": qty, "side": "buy", "signal_date": sig, "symbol": sym}
def efill(coid, oid, px, q): return {"broker": B, "client_order_id": coid, "cumulative_avg_price": px, "cumulative_qty": q, "order_id": oid, "price": px, "qty": q, "side": "buy", "status": "filled", "symbol": "QQQ"}
etf = [
    (ts("2026-12-10T14:30:01Z", "182000"), "decision", {"dry_run": False, "experiment": "0001", "intended_orders": [intended("QQQ", 640.0, 0.78125, "2026-12-09")], "signal_date": "2026-12-09", "source": "daily_paper_run", "strategy": "BuyAndHold", "symbol": "QQQ", "targets": {"QQQ": 1.0}}),
    (ts("2026-12-10T14:30:02Z", "002228"), "note", {"msg": "safety_peak", "peak_equity": 100000.0}),
    (ts("2026-12-10T14:35:02Z", "199966"), "order", {"broker": B, "client_order_id": E1c, "notional_usd": 500.0, "order": intended("QQQ", 640.0, 0.78125, "2026-12-09"), "sent_as": "notional"}),
    (ts("2026-12-10T14:35:05Z", "155411"), "fill", efill(E1c, E1o, 640.0, 0.78125)),
    (ts("2026-12-11T14:30:01Z", "182000"), "decision", {"dry_run": False, "experiment": "0001", "intended_orders": [intended("QQQ", 642.0, 0.5, "2026-12-10")], "signal_date": "2026-12-10", "source": "daily_paper_run", "strategy": "BuyAndHold", "symbol": "QQQ", "targets": {"QQQ": 1.0}}),
    (ts("2026-12-11T14:35:02Z", "399966"), "order", {"broker": B, "client_order_id": E2c, "notional_usd": 321.0, "order": intended("QQQ", 642.0, 0.5, "2026-12-10"), "sent_as": "notional"}),
    (ts("2026-12-11T14:35:05Z", "155411"), "fill", efill(E2c, E2o, 642.0, 0.5)),
    (ts("2026-12-11T23:47:33Z", "531000"), "reconcile", {"differences": [{"broker": None, "diff": "no starting-cash record: cannot reconcile", "item": "starting_cash", "ledger": None}], "fills": 2, "ledger_cash": None, "ledger_positions": {"QQQ": 1.28125}, "ok": False}),
]
DT = "alpaca_paper_dt"
def dtdecision(coid, sym, entry, stop, target, qty, reason, written, pot_cash, risk_qty, cap_qty, cash_qty, bid, ask, inputs):
    return {"basis": entry, "broker": DT, "cap_qty": cap_qty, "cap_usd": 1000.0, "cash_qty": cash_qty, "client_order_id": coid,
            "decision": {"entry": entry, "inputs": inputs, "reason": reason, "stop": stop, "symbol": sym, "target": target, "written_at": written},
            "float_backoff": 0, "notional_usd": round(entry * qty, 2), "pot": {"cash": pot_cash, "equity": 2000.0, "session_date": "2026-12-11", "trades_today": 0 if sym == "AAL" else 1},
            "qty": qty, "quote": {"ask": ask, "bid": bid, "quote_age_seconds": 0.2, "quote_time": "2026-12-11T10:00:48-05:00"}, "risk_qty": risk_qty, "risk_usd": 10.0}
def dtorder(coid, sym, px, qty, stop, target): return {"broker": DT, "client_order_id": coid, "order": {"asset_class": "us_equity", "est_price": px, "order_type": "market", "qty": qty, "side": "buy", "signal_date": None, "symbol": sym}, "sent_as": "bracket", "stop_price": stop, "target_price": target}
def dtbuy(coid, oid, sym, px, q): return {"broker": DT, "client_order_id": coid, "cumulative_avg_price": px, "cumulative_qty": float(q), "order_id": oid, "price": px, "qty": float(q), "side": "buy", "status": "filled", "symbol": sym}
def dtsell(coid, oid, sym, px, q, legname, fee): return {"broker": DT, "client_order_id": coid, "cumulative_avg_price": px, "cumulative_qty": float(q), "fee": fee, "leg": legname, "order_id": oid, "price": px, "qty": float(q), "side": "sell", "status": "filled", "symbol": sym}
def inputs(sym, t): return [{"kind": "scan", "ref": f"daytrade_data.py scan --top 10 ({sym} rank 3)", "time": "2026-12-11T14:50:23Z"}, {"kind": "bars", "ref": f"{sym} 5Min bars 09:30-09:55", "time": t}, {"kind": "quote", "ref": f"{sym} IEX quote", "time": t}]
stock = [
    (ts("2026-12-11T15:00:46Z", "100000"), "decision", dtdecision(S1c, "AAL", 12.67, 12.45, 13.11, 45, "catalyst: none. Opening-range breakout, long (fixture text).", "2026-12-11T15:00:46Z", 2000.0, 45, 78, 157, 12.66, 12.67, inputs("AAL", "2026-12-11T15:00:36Z"))),
    (ts("2026-12-11T15:00:48Z", "435820"), "order", dtorder(S1c, "AAL", 12.67, 45, 12.45, 13.11)),
    (ts("2026-12-11T15:00:49Z", "117630"), "note", {"broker": DT, "client_order_id": S1c, "msg": "order submitted, not yet filled", "order_id": S1o, "status": "pending_new"}),
    (ts("2026-12-11T15:01:49Z", "374095"), "fill", dtbuy(S1c, S1o, "AAL", 12.67, 45)),
    (ts("2026-12-11T15:10:48Z", "200000"), "refusal", {"broker": DT, "codes": ["price_moved"], "command": "buy", "decision": {"entry": 38.99, "inputs": inputs("ALK", "2026-12-11T15:10:33Z"), "reason": "catalyst: other (fixture text). Level setup, long.", "stop": 37.67, "symbol": "ALK", "target": 41.63, "written_at": "2026-12-11T15:10:48Z"}, "dry": False, "reasons": ["price_moved: the bid 37.32 is at or below the stop 37.67"], "source": "daytrade_order"}),
    (ts("2026-12-11T15:20:10Z", "100000"), "decision", dtdecision(S2c, "DAL", 50.0, 48.0, 54.0, 5, "catalyst: none. Level break, long, wide stop (fixture text).", "2026-12-11T15:20:10Z", 1429.85, 5, 20, 28, 49.99, 50.0, inputs("DAL", "2026-12-11T15:20:01Z"))),
    (ts("2026-12-11T15:20:12Z", "500000"), "order", dtorder(S2c, "DAL", 50.0, 5, 48.0, 54.0)),
    (ts("2026-12-11T15:20:50Z", "100000"), "fill", dtbuy(S2c, S2o, "DAL", 50.0, 5)),
    (ts("2026-12-11T17:42:10Z", "200000"), "fill", dtsell(S1c, S1tp, "AAL", 13.11, 45, "take_profit", 0.02)),
    (ts("2026-12-11T17:42:11Z", "000000"), "note", {"avg_price": 12.67, "broker": DT, "client_order_id": S1c, "filled_qty": 45.0, "legs": [{"filled_qty": 45.0, "order_id": S1tp, "role": "take_profit", "status": "filled"}, {"filled_qty": 0.0, "order_id": S1sl, "role": "stop_loss", "status": "canceled"}], "msg": "order_final", "order_id": S1o, "status": "filled"}),
    (ts("2026-12-11T18:05:33Z", "300000"), "fill", dtsell(S2c, S2sl, "DAL", 47.95, 5, "stop_loss", 0.01)),
    (ts("2026-12-11T18:05:34Z", "000000"), "note", {"avg_price": 50.0, "broker": DT, "client_order_id": S2c, "filled_qty": 5.0, "legs": [{"filled_qty": 0.0, "order_id": S2tp, "role": "take_profit", "status": "canceled"}, {"filled_qty": 5.0, "order_id": S2sl, "role": "stop_loss", "status": "filled"}], "msg": "order_final", "order_id": S2o, "status": "filled"}),
]
CD = "alpaca_paper_cdt"
def cdecision(coid, sym, entry, stop, target, qty, reason, written, cash, equity, bid, ask, n):
    return {"basis": s(entry), "broker": CD, "client_order_id": coid, "decided_by": "position_cap",
            "decision": {"entry": entry, "inputs": [{"kind": "quote", "ref": f"crypto_data.py quote {sym}", "time": written}, {"kind": "bars", "ref": f"crypto_data.py bars {sym} --minutes 60", "time": written}],
                         "reason": reason, "stop": stop, "symbol": sym, "target": target, "written_at": written},
            "pot": {"cash": s(cash), "equity": s(equity), "session_date": written[:10], "trades_today": n}, "qty": s(qty), "quote": {"ask": s(ask), "bid": s(bid), "time": written}}
def corder(coid, sym, px, qty): return {"broker": CD, "client_order_id": coid, "order": {"asset_class": "crypto", "est_price": px, "order_type": "market", "qty": float(qty), "side": "buy", "signal_date": None, "symbol": sym}, "qty_str": s(qty), "sent_as": "qty", "type": "market"}
def cfill(coid, oid, sym, px, q, side, fee, at): return {"broker": CD, "client_order_id": coid, "cumulative_avg_price": px, "cumulative_qty": float(q), "fee_usd": fee, "filled_at": at, "order_id": oid, "price": px, "qty": float(q), "side": side, "status": "filled", "symbol": sym}
def cstop(coid, oid, sym, qty, stop, limit): return {"broker": CD, "client_order_id": coid + "-stop", "limit_price": limit, "msg": "stop_placed", "order_id": oid, "parent_client_order_id": coid, "qty": qty, "stop_price": stop, "symbol": sym}
crypto = [
    (ts("2026-12-11T19:30:03Z", "700000"), "decision", cdecision(C1c, "BTC/USD", 46800.0, 46500.0, 47400.0, D("0.02"), "Range break, long (fixture text). Stop under the 60m low, target entry plus 2R.", "2026-12-11T19:30:03Z", 2000, 2000, 46790, 46800, 0)),
    (ts("2026-12-11T19:30:05Z", "761769"), "order", corder(C1c, "BTC/USD", 46800.0, D("0.02"))),
    (ts("2026-12-11T19:30:07Z", "144823"), "fill", cfill(C1c, C1o, "BTC/USD", 46800.0, D("0.02"), "buy", "2.34", "2026-12-11T19:30:07Z")),
    (ts("2026-12-11T19:30:09Z", "300000"), "note", cstop(C1c, C1so, "BTC/USD", "0.01995", "46500.0", "46035.0")),
    (ts("2026-12-11T20:41:11Z", "400000"), "fill", cfill(C1c + "-stop", C1so, "BTC/USD", 46400.0, D("0.01995"), "sell", "2.31", "2026-12-11T20:41:11Z")),
    (ts("2026-12-12T14:09:58Z", "100000"), "decision", cdecision(C2c, "ETH/USD", 1450.0, 1430.0, 1490.0, D("0.5"), "Pullback to support, long (fixture text). Stop 20 under, target 2R.", "2026-12-12T14:09:58Z", D("1987.37"), D("1987.37"), 1449.5, 1450, 0)),
    (ts("2026-12-12T14:10:01Z", "800000"), "order", corder(C2c, "ETH/USD", 1450.0, D("0.5"))),
    (ts("2026-12-12T14:10:03Z", "200000"), "fill", cfill(C2c, C2o, "ETH/USD", 1450.0, D("0.5"), "buy", "1.8125", "2026-12-12T14:10:03Z")),
    (ts("2026-12-12T14:10:06Z", "400000"), "note", cstop(C2c, C2so, "ETH/USD", "0.49875", "1430.0", "1415.7")),
    # an agent's early sell: the note is written before the send, and this send never reached the broker (no order with
    # this client_order_id), so ETH is still held. The pot reads target_sell as information only.
    (ts("2026-12-12T15:05:00Z", "000000"), "note", {"broker": CD, "cancelled_stop": None, "client_order_id": "cdt-2026-12-12-sell-0000000a", "early": True, "msg": "target_sell", "price": "1453.0", "qty": "0.49875", "reason": "Took profit early: momentum faded under the 60m high (fixture text).", "symbol": "ETH/USD", "target": "1490.0"}),
]
(OUT / "ledger-etf.jsonl").write_text(chain(etf))
(OUT / "ledger-stock.jsonl").write_text(chain(stock))
(OUT / "ledger-crypto.jsonl").write_text(chain(crypto))
loop = [
 {"date": "2026-12-10", "action": "kept", "rule_before": {"strategy": "buyhold", "symbol": "QQQ", "vol_target": 0.15}, "rule_after": {"strategy": "buyhold", "symbol": "QQQ", "vol_target": 0.15}, "reason": "Kept the rule (fixture text): two forward days, mostly noise.", "forward_days": 2, "attempt_count": 1},
 {"date": "2026-12-11", "action": "kept", "rule_before": {"strategy": "buyhold", "symbol": "QQQ", "vol_target": 0.15}, "rule_after": {"strategy": "buyhold", "symbol": "QQQ", "vol_target": 0.15}, "reason": "Kept the rule (fixture text): the evidence bar cannot be met yet.", "forward_days": 3, "attempt_count": 2},
]
(OUT / "loop-decisions.jsonl").write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in loop))

# ---- numbers from the engine's own pots, then the account that adds up to them ------
from engine import slice as eslice
from engine.daytrade import config as dtc, pot as dtpot
from engine.cryptotrade import config as cdc, pot as cdpot
now = datetime(2026, 12, 12, 23, 30, tzinfo=timezone.utc)
recs = lambda txt: [json.loads(l) for l in txt.splitlines()]
mark_q, mark_eth = 640.0, 1456.0
sl = eslice.slice_state(recs(chain(etf)), {"QQQ": 1.28125}, {"QQQ": mark_q})
dt = dtpot.compute(recs(chain(stock)), dtc.load(), now, {})
cd = cdpot.compute(recs(chain(crypto)), cdc.load(), now, {"ETH/USD": D(str(mark_eth))})
print("etf", sl["cash"], sl["equity"], sl["pnl_usd"])
print("stock", dt.cash, dt.equity, dt.realized_total, dt.unrealized, [(p.symbol, p.qty) for p in dt.positions])
print("crypto", cd.cash, cd.equity, cd.realized_total, cd.unrealized, [(p.symbol, p.qty, p.avg_entry) for p in cd.positions])
pnl = D(str(round(sl["pnl_usd"], 2))) + D(str(round(dt.equity - 2000, 2))) + (cd.equity - 2000)
print("pots pnl", pnl)

# ---- account, positions, clock, history, bars --------------------------------------
cash = D("100000") - D("821") + D(str(round(dt.equity - 2000, 2))) + D("-936") + D("923.37") - D("725")
mv_q, mv_e = D("1.28125") * D("640"), D("0.49875") * D("1456")
equity = cash + mv_q + mv_e
assert equity == D("100000") + pnl, (equity, pnl)
last_equity = D("100000") + D("-1") + D(str(round(dt.equity - 2000, 2))) + D("-12.63")
print("cash", cash, "equity", equity, "last_equity", last_equity)
f2 = lambda d: format(d.quantize(D("0.01")), "f")
account = {"id": uid("ac000000", 1), "account_number": "PA-FIXTURE", "status": "ACTIVE", "crypto_status": "ACTIVE", "currency": "USD",
    "buying_power": f2(cash), "regt_buying_power": f2(cash), "daytrading_buying_power": "0", "effective_buying_power": f2(cash),
    "non_marginable_buying_power": f2(cash), "cash": f2(cash), "accrued_fees": "0", "pending_transfer_in": "0",
    "portfolio_value": f2(equity), "pattern_day_trader": False, "trading_blocked": False, "transfers_blocked": False,
    "account_blocked": False, "created_at": "2026-12-01T00:00:00Z", "trade_suspended_by_user": False, "multiplier": "2",
    "shorting_enabled": False, "equity": f2(equity), "last_equity": f2(last_equity), "long_market_value": f2(mv_q + mv_e),
    "short_market_value": "0", "initial_margin": "0", "maintenance_margin": "0", "last_maintenance_margin": "0", "sma": "0", "daytrade_count": 0}
def pos(sym, cls, exch, qty, cost, mv, price, last, avg):
    upl = mv - cost
    return {"asset_id": ASSET[sym.replace("USD", "/USD") if cls == "crypto" else sym], "symbol": sym, "exchange": exch, "asset_class": cls, "avg_entry_price": avg,
            "qty": qty, "qty_available": qty, "side": "long", "market_value": f2(mv), "cost_basis": f2(cost), "unrealized_pl": f2(upl),
            "unrealized_plpc": format(upl / cost, ".10f"), "unrealized_intraday_pl": f2(upl), "unrealized_intraday_plpc": format(upl / cost, ".10f"),
            "current_price": price, "lastday_price": last, "change_today": format((D(price) - D(last)) / D(last), ".10f"), "asset_marginable": cls != "crypto"}
positions = [pos("QQQ", "us_equity", "NASDAQ", "1.28125", D("821"), mv_q, "640", "640", "640.78125"),
             pos("ETHUSD", "crypto", "CRYPTO", "0.49875", D("725"), mv_e, "1456", "1450", "1453.634085")]
clock = {"timestamp": "2026-12-12T18:30:00-05:00", "is_open": False, "next_open": "2026-12-14T09:30:00-05:00", "next_close": "2026-12-14T16:00:00-05:00"}
def epoch(d): return int(datetime.fromisoformat(d + "T05:00:00+00:00").timestamp())
eqs = [D("100000"), last_equity, equity]
history = {"timestamp": [epoch("2026-12-10"), epoch("2026-12-11"), epoch("2026-12-12")], "equity": [float(e) for e in eqs],
           "profit_loss": [float(e - 100000) for e in eqs], "profit_loss_pct": [float((e - 100000) / 100000) for e in eqs],
           "base_value": 100000.0, "base_value_asof": "2026-12-09", "timeframe": "1D"}
def bar(t, o, h, l, c, v, n): return {"t": t, "o": o, "h": h, "l": l, "c": c, "v": v, "n": n, "vw": round((h + l + c) / 3, 4)}
stock_bars = {"bars": {
    "SPY": [bar("2026-12-10T05:00:00Z", 700.0, 702.5, 698.9, 701.2, 41000000, 410000), bar("2026-12-11T05:00:00Z", 701.5, 704.0, 700.8, 703.5, 39000000, 395000)],
    "QQQ": [bar("2026-12-10T05:00:00Z", 639.0, 641.5, 637.8, 640.0, 21000000, 250000), bar("2026-12-11T05:00:00Z", 641.0, 643.2, 638.9, 640.0, 20000000, 240000)],
    "AAL": [bar("2026-12-10T05:00:00Z", 12.1, 12.2, 11.7, 11.81, 9000000, 60000), bar("2026-12-11T05:00:00Z", 12.6, 13.15, 12.55, 13.0, 11000000, 72000)],
    "DAL": [bar("2026-12-10T05:00:00Z", 50.2, 50.9, 49.8, 50.3, 5000000, 41000), bar("2026-12-11T05:00:00Z", 50.1, 50.4, 47.9, 48.3, 7000000, 52000)]},
    "next_page_token": None}
btc = [(19, 46790, 46830, 46770, 46810), (20, 46810, 46820, 46400, 46420), (21, 46420, 46440, 46380, 46400)]
eth = [(14, 1449.5, 1452.0, 1447.0, 1450.5), (15, 1450.5, 1455.0, 1448.0, 1453.0), (16, 1453.0, 1458.0, 1451.0, 1455.5), (17, 1455.5, 1457.0, 1452.0, 1454.0),
       (18, 1454.0, 1460.0, 1453.0, 1459.0), (19, 1459.0, 1461.0, 1455.0, 1457.0), (20, 1457.0, 1459.0, 1453.0, 1455.0), (21, 1455.0, 1458.0, 1452.0, 1456.0)]
crypto_bars = {"bars": {
    "BTC/USD": [bar(f"2026-12-11T{h:02d}:00:00Z", o, hi, lo, c, 12.5, 480) for h, o, hi, lo, c in btc],
    "ETH/USD": [bar(f"2026-12-12T{h:02d}:00:00Z", o, hi, lo, c, 150.0, 900) for h, o, hi, lo, c in eth]}, "next_page_token": None}

# ---- 5-minute bars for the session chart (/api/bars-intraday): made-up paths through the fills' own prices ------------
def _iso(ms): return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
def _ms(t): return int(datetime.fromisoformat(t.replace("Z", "+00:00")).timestamp() * 1000)
def intraday(points, start, end, step=300000):
    """points: [(iso time, price)] made-up path (every fill's time and price is one of them); returns 5-minute bars from
    start to end (exclusive) whose high and low take in every path point inside the bar, so a fill's price always lies
    within its own bar."""
    pts = sorted((_ms(t), float(p)) for t, p in points)
    def at(ms):
        if ms <= pts[0][0]: return pts[0][1]
        for (t0, p0), (t1, p1) in zip(pts, pts[1:]):
            if t0 <= ms <= t1: return p0 + (p1 - p0) * (ms - t0) / ((t1 - t0) or 1)
        return pts[-1][1]
    out, t = [], _ms(start)
    while t < _ms(end):
        inside = [p for (pt, p) in pts if t <= pt < t + step]
        o, c, mid = at(t), at(t + step - 1000), at(t + step // 2)
        k = (t // step) % 7
        dec = 2 if o < 1000 else 0
        wig = round(o * 0.0003 * (1 + k % 3), 6)
        hi = max([o, c, mid] + inside) + wig; lo = min([o, c, mid] + inside) - wig
        r = lambda v: round(v, 4 if o < 100 else 2)
        # a path point exactly on a bar edge must stay inside after rounding
        hi, lo = r(hi), r(lo)
        for p in inside:
            hi, lo = max(hi, r(p)), min(lo, r(p))
        o_, c_ = r(o), r(c)
        hi, lo = max(hi, o_, c_), min(lo, o_, c_)
        out.append(bar(_iso(t), o_, hi, lo, c_, 1000 + 37 * k, 40 + 3 * k)); t += step
    return out
def day_path(day, spec): return [(f"{day}T{h}:00Z" if len(h) == 5 else f"{day}T{h}Z", p) for h, p in spec]
D11, D12 = "2026-12-11", "2026-12-12"
intra_stock = {"bars": {
    "AAL": intraday(day_path(D11, [("14:30", 12.60), ("15:01:49", 12.67), ("16:30", 12.80), ("17:40", 13.10), ("17:42:10", 13.11), ("18:30", 13.05), ("20:55", 13.00)]), D11 + "T14:30:00Z", D11 + "T21:00:00Z"),
    "DAL": intraday(day_path(D11, [("14:30", 50.10), ("15:20:50", 50.00), ("16:30", 49.50), ("17:30", 49.00), ("18:00", 48.20), ("18:05:33", 47.95), ("18:30", 48.05), ("20:55", 48.30)]), D11 + "T14:30:00Z", D11 + "T21:00:00Z"),
    "QQQ": intraday(day_path("2026-12-10", [("14:30", 639.00), ("14:35:04", 640.00), ("18:00", 639.20), ("20:55", 640.00)]), "2026-12-10T14:30:00Z", "2026-12-10T21:00:00Z") +
           intraday(day_path(D11, [("14:30", 641.00), ("14:35:04", 642.00), ("16:00", 641.20), ("18:00", 639.50), ("20:55", 640.00)]), D11 + "T14:30:00Z", D11 + "T21:00:00Z")},
    "next_page_token": None}
intra_crypto = {"bars": {
    "BTC/USD": intraday(day_path(D11, [("13:00", 46700), ("19:00", 46790), ("19:30:07", 46800), ("20:00", 46810), ("20:35", 46600), ("20:40", 46510), ("20:41:11", 46400), ("20:55", 46420), ("21:00", 46400)]), D11 + "T13:00:00Z", D11 + "T21:00:00Z"),
    "ETH/USD": intraday(day_path(D12, [("13:00", 1448.0), ("14:00", 1449.5), ("14:10:03", 1450.0), ("15:00", 1450.5), ("16:00", 1453.0), ("17:00", 1455.5), ("18:00", 1454.0), ("19:00", 1459.0), ("20:00", 1457.0), ("21:00", 1455.0), ("22:00", 1456.0), ("23:25", 1456.0)]), D12 + "T13:00:00Z", D12 + "T23:30:00Z")},
    "next_page_token": None}
for name, obj in [("account", account), ("positions", positions), ("orders", orders), ("orders-open", open_orders), ("fees", fees), ("clock", clock),
                  ("account-history", history), ("bars-stock", stock_bars), ("bars-crypto", crypto_bars),
                  ("bars-intraday-stock", intra_stock), ("bars-intraday-crypto", intra_crypto)]:
    (OUT / f"{name}.json").write_text(js(obj))
print("pnl parts", {"etf": sl["pnl_usd"], "stock": float(dt.equity - 2000), "crypto": float(cd.equity - 2000)})

# real-money.json: the rows of the D1 table real_money (cockpit/schema.sql) as the Robinhood copy writes them, with the
# positions as a list (the fake DB of fixture-upstream.mjs turns them into positions_json). Two obviously fake accounts,
# last4 0000 and 1111. Times are hours before the fixtures' "now": account 0000 was copied 2 hours ago (fresh) and
# account 1111 40 hours ago (past the 36-hour stale mark); each has one or two older copies for the history.
from datetime import timedelta
_now = datetime.fromisoformat(NOW.replace("Z", "+00:00"))
def hours_ago(h): return (_now - timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M:%SZ")
def rcopy(h, label, last4, total, cash, eq, cr, positions): return {"as_of_utc": hours_ago(h), "account_label": label, "last4": last4, "total_value": total, "cash": cash, "equity_value": eq, "crypto_value": cr, "positions": positions}
real_rows = [
    rcopy(2, "Fixture account A", "0000", 1250.5, 250.5, 1000.0, 0.0, [{"symbol": "TEST", "quantity": 10, "value": 1000.0}]),
    rcopy(26, "Fixture account A", "0000", 1200.0, 250.5, 949.5, 0.0, [{"symbol": "TEST", "quantity": 10, "value": 949.5}]),
    rcopy(50, "Fixture account A", "0000", 1210.25, 250.5, 959.75, 0.0, [{"symbol": "TEST", "quantity": 10, "value": 959.75}]),
    rcopy(40, "Fixture account B", "1111", 800.0, 300.0, 0.0, 500.0, [{"symbol": "COIN", "quantity": 0.5, "value": 500.0}]),
    rcopy(64, "Fixture account B", "1111", 790.0, 300.0, 0.0, 490.0, [{"symbol": "COIN", "quantity": 0.5, "value": 490.0}]),
]
(OUT / "real-money.json").write_text(js({"rows": real_rows}))

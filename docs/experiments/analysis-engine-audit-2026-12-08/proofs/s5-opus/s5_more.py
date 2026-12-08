import os, shutil, json
from engine import sim_gap
from engine.ledger import Ledger
from engine.reconcile import reconcile, record_starting_cash

D = "/tmp/engine-audit-proofs/s5-opus/s5"
shutil.rmtree(D, ignore_errors=True); os.makedirs(D)

print("== sim_gap: order sent 2 days after its signal (stale bar allowed up to 5 days), filled 2026-12-10")
costs = {"half_spread_bps": 0.0, "slippage_bps": 0.0, "commission_usd": 0.0, "short_term_tax_rate": 0.0}
opens = {"SPY": [["2026-12-07", 100.0], ["2026-12-08", 100.0], ["2026-12-09", 105.0], ["2026-12-10", 110.0]]}
recs = [{"seq": 1, "ts_utc": "2026-12-09T23:43:00+00:00", "kind": "order", "payload": {"broker": "alpaca_paper",
         "client_order_id": "a", "order": {"symbol": "SPY", "side": "buy", "signal_date": "2026-12-07",
                                           "asset_class": "us_equity"}}},
        {"seq": 2, "ts_utc": "2026-12-10T23:43:00+00:00", "kind": "fill", "payload": {"broker": "alpaca_paper",
         "client_order_id": "a", "symbol": "SPY", "side": "buy", "qty": 1.0, "price": 110.0}}]
r = sim_gap.gap(recs, opens, costs)
print(" session", r["rows"][0]["session_date"], "sim", r["rows"][0]["sim_price"], "gap_bps", r["rows"][0]["gap_bps"],
      "| paper filled at the 2026-12-10 open (110): a same-session comparison gives 0 bps")

print("== ledger: two writers on one file")
p = D + "/l.jsonl"
a, b = Ledger(p), Ledger(p)
a.append("note", {"x": 1}); b.append("note", {"x": 2})
print(" seqs:", [json.loads(l)["seq"] for l in open(p)], "verify:", Ledger(p).verify())

print("== reconcile: buy 2 @100 fee 1, sell 1 @110 fee 1, start 1000")
p2 = D + "/r.jsonl"; L = Ledger(p2)
record_starting_cash(L, 1000)
L.append("fill", {"symbol": "SPY", "side": "buy", "qty": 2, "price": 100, "fee": 1})
L.append("fill", {"symbol": "SPY", "side": "sell", "qty": 1, "price": 110, "fee": 1})
rep = reconcile(L, {"SPY": 1}, 1000 - 201 + 109, 0.01, record=False)
print(" ok", rep.ok, rep.ledger_cash, rep.ledger_positions, "expected ok 908")
rep = reconcile(L, {"SPY": 1, "QQQ": 2}, 900, 0.01, record=False)
print(" mismatch:", rep.ok, rep.differences)

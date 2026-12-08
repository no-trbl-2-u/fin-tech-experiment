import os, shutil, sys
from datetime import date, datetime, timezone, timedelta
from types import SimpleNamespace as NS
sys.path.insert(0, "tests")
from helpers import relaxed_limits
from engine import envkeys, sim_gap
from engine.alpaca_adapter import AlpacaPaperBroker, request_fields, notional_usd, AdapterError
from engine.broker import Order
from engine.ledger import Ledger

D = "/tmp/engine-audit-proofs/s5-opus/s4"
shutil.rmtree(D, ignore_errors=True); os.makedirs(D)
ENV = {"APCA_API_KEY_ID": "dummy", "APCA_API_SECRET_KEY": "dummy"}

print("== envkeys: quoted value followed by a comment")
p = D + "/fake.env"
open(p, "w").write('ALPACA_API_KEY="PKABC" # paper key\nALPACA_API_SECRET=\'s3cr\' \n')
print(" read:", {k: ("<len %d>" % len(v), v[0], v[-1]) for k, v in envkeys.read_env_file(p).items()},
      "expected key len 5 starting P")
print("== envkeys: half pair in env, file has the other pair")
m = envkeys.with_env_file({"APCA_API_KEY_ID": "envhalf"}, D + "/none.env")
print(" resolve on half pair:", envkeys.resolve(m) == (None, None))

print("== request_fields")
o = Order("SPY", "buy", 0.29, est_price=100.0, signal_date=date(2026, 12, 7))
print(" frac buy:", request_fields(o, "c"))
print(" whole buy:", request_fields(Order("SPY", "buy", 3, est_price=100.0), "c"))
print(" frac sell:", request_fields(Order("SPY", "sell", 0.5, est_price=100.0), "c"))
print(" crypto buy:", request_fields(Order("BTC/USD", "buy", 0.001, est_price=90000.0, asset_class="crypto"), "c"))
print(" 0.0099*101:", notional_usd(Order("SPY", "buy", 0.0099, est_price=101.0)))
try:
    print(request_fields(Order("SPY", "buy", 0.0098, est_price=101.0), "c"))
except AdapterError as e:
    print(" under $1 refused:", e)

print("== refresh_pending partial fills: two deltas, prices back out cumulative avg")
class T:
    def __init__(s): s.acct = NS(equity="2000", cash="2000", last_equity="2000"); s.o = {}
    def get_account(s): return s.acct
    def get_all_positions(s): return []
    def submit_order(s, order_data):
        s.o[order_data[1]] = NS(id="o1", status="accepted", filled_qty="0", filled_avg_price=None); return s.o[order_data[1]]
    def get_order_by_client_id(s, c): return s.o[c]
    def cancel_order_by_id(s, oid): s.cancelled = oid
t = T(); led = Ledger(D + "/l.jsonl")
b = AlpacaPaperBroker(led, relaxed_limits(), 2000.0, client=t, env=ENV, stop_path=D + "/STOP",
                      request_builder=lambda o, c: ("REQ", c))
b.submit(Order("SPY", "buy", 4, est_price=100.0, signal_date=date(2026, 12, 7)))
c = next(iter(t.o))
t.o[c] = NS(id="o1", status="partially_filled", filled_qty="1", filled_avg_price="100")
print(" r1", b.refresh_pending(60))
t.o[c] = NS(id="o1", status="partially_filled", filled_qty="3", filled_avg_price="102")   # 2 more at 103
print(" r2", b.refresh_pending(60))
print(" r2 again (idempotent)", b.refresh_pending(60))
fills = [(r["payload"]["qty"], r["payload"]["price"]) for r in led if r["kind"] == "fill"]
print(" fills:", fills, "expected [(1,100),(2,103)]")
later = datetime.now(timezone.utc) + timedelta(hours=3)
t.o[c] = NS(id="o1", status="canceled", filled_qty="3", filled_avg_price="102")
print(" cancel_stale:", b.cancel_stale(60, now=later))
print(" open after cancel:", b._open_orders())

print("== sim_gap sign")
costs = {"half_spread_bps": 0.5, "slippage_bps": 1.0, "commission_usd": 0.0, "short_term_tax_rate": 0.24}
opens = {"SPY": [["2026-12-07", 99.0], ["2026-12-08", 100.0], ["2026-12-09", 110.0]]}
recs = [{"seq": 1, "kind": "order", "payload": {"broker": "alpaca_paper", "client_order_id": "a",
         "order": {"symbol": "SPY", "side": "buy", "signal_date": "2026-12-07", "asset_class": "us_equity"}}},
        {"seq": 2, "kind": "fill", "payload": {"broker": "alpaca_paper", "client_order_id": "a", "symbol": "SPY",
         "side": "buy", "qty": 2.0, "price": 100.10}},
        {"seq": 3, "kind": "order", "payload": {"broker": "alpaca_paper", "client_order_id": "b",
         "order": {"symbol": "SPY", "side": "sell", "signal_date": "2026-12-07", "asset_class": "us_equity"}}},
        {"seq": 4, "kind": "fill", "payload": {"broker": "alpaca_paper", "client_order_id": "b", "symbol": "SPY",
         "side": "sell", "qty": 1.0, "price": 99.90}}]
r = sim_gap.gap(recs, opens, costs)
for row in r["rows"]:
    print(" ", row["side"], "sim", row["sim_price"], "paper", row["paper_price"], "gap_usd", row["gap_usd"], "bps", row["gap_bps"], row["session_date"])
print(" expected buy sim 100.015 gap +0.17; sell sim 99.985 gap +0.085")

from engine.sim_gap import gap
from engine.broker import load_costs
costs=load_costs("/home/user/fin-tech-experiment/config/costs.yaml")
print({k:costs[k] for k in("half_spread_bps","slippage_bps")}, costs.get("crypto"))
opens={"SPY":[["2026-12-03",100.0],["2026-12-04",200.0],["2026-12-07",210.0]],"BTC/USD":[["2026-12-03",100.0],["2026-12-04",200.0],["2026-12-05",210.0]]}
def rec(kind,**p): return {"kind":kind,"payload":p}
L=[rec("order",order={"symbol":"SPY","side":"buy","qty":2,"asset_class":"us_equity","signal_date":"2026-12-04"},broker="alpaca_paper",client_order_id="a"),
   rec("fill",symbol="SPY",side="buy",qty=2,price=210.0,broker="alpaca_paper",client_order_id="a"),
   rec("order",order={"symbol":"SPY","side":"sell","qty":2,"asset_class":"us_equity","signal_date":"2026-12-04"},broker="alpaca_paper",client_order_id="b"),
   rec("fill",symbol="SPY",side="sell",qty=2,price=210.0,broker="alpaca_paper",client_order_id="b"),
   rec("order",order={"symbol":"BTC/USD","side":"buy","qty":1,"asset_class":"crypto","signal_date":"2026-12-04"},broker="alpaca_paper",client_order_id="c"),
   rec("fill",symbol="BTC/USD",side="buy",qty=1,price=210.0,broker="alpaca_paper",client_order_id="c")]
import json;r=gap(L,opens,costs); print(json.dumps(r["rows"],indent=0)); print(r["total_gap_usd"],r["left_out"])

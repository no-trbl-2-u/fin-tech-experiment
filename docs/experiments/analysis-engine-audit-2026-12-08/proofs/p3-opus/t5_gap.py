# The gap report prices a paper fill against `opens` from the NEWEST forward file. Bars are fetched with
# --adjustment all, so after a later ex-dividend every earlier open is scaled down; paper prices are not.
from engine import sim_gap
from engine.broker import load_costs
costs = load_costs("config/costs.yaml")
led = [{"seq": 1, "kind": "order", "payload": {"broker": "alpaca_paper", "client_order_id": "a",
        "order": {"symbol": "QQQ", "side": "buy", "qty": 3.0, "signal_date": "2026-12-03", "asset_class": "us_equity"}}},
       {"seq": 2, "kind": "fill", "payload": {"broker": "alpaca_paper", "client_order_id": "a",
        "symbol": "QQQ", "side": "buy", "qty": 3.0, "price": 600.09}}]   # paper paid exactly sim price on day
raw_open = 600.0
sim_px = raw_open * (1 + 1.5/1e4)
led[1]["payload"]["price"] = round(sim_px, 6)
day_of = sim_gap.gap(led, {"QQQ": [["2026-12-03", 599.0], ["2026-12-04", raw_open]]}, costs)
# QQQ goes ex-dividend later (say 0.15% of price): Alpaca's 'all' adjustment scales earlier prices by 0.9985
f = 1 - 0.0015
later = sim_gap.gap(led, {"QQQ": [["2026-12-03", 599.0*f], ["2026-12-04", raw_open*f], ["2026-12-22", 610.0]]}, costs)
print("gap read from the file of the fill's day:", day_of["rows"][0]["gap_bps"], "bps")
print("same fill, read from a file after a 0.15% dividend:", later["rows"][0]["gap_bps"], "bps; total", later["total_gap_usd"])

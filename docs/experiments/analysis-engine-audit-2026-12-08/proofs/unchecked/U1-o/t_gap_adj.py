"""Same paper fill, gap report run before and after a 0.35% SPY dividend is folded into the adjusted opens."""
from engine import sim_gap
C = {"half_spread_bps": 0.5, "slippage_bps": 1.0, "commission_usd": 0.0, "short_term_tax_rate": 0.24}
recs = [{"kind": "order", "payload": {"broker": "alpaca_paper", "client_order_id": "a",
         "order": {"symbol": "SPY", "side": "buy", "qty": 2, "signal_date": "2026-12-03", "asset_class": "us_equity"}}},
        {"kind": "fill", "payload": {"broker": "alpaca_paper", "client_order_id": "a", "symbol": "SPY",
         "side": "buy", "qty": 2, "price": 700.105}}]   # paper paid open 700 + 1.5 bps: no real gap
raw = {"SPY": [["2026-12-03", 698.0], ["2026-12-04", 700.0]]}
f = 1 - 0.0035                                           # adjustment=all factor after a later ex-dividend date
adj = {"SPY": [[d, o * f] for d, o in raw["SPY"]]}
for name, o in (("before ex-date", raw), ("after ex-date (re-fetched, adjusted)", adj)):
    x = sim_gap.gap(recs, o, C)["rows"][0]
    print(name, "sim", x["sim_price"], "gap_bps", x["gap_bps"])

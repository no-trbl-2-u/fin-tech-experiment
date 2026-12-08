from engine import sim_gap
C = {"half_spread_bps": 0.5, "slippage_bps": 1.0, "commission_usd": 0.0, "short_term_tax_rate": 0.24,
     "crypto": {"fee_taker_bps": 25, "fee_maker_bps": 15, "half_spread_bps": 5, "slippage_bps": 5}}
def order(c, sym, side, sig, ac="us_equity"):
    return {"kind": "order", "payload": {"broker": "alpaca_paper", "client_order_id": c,
            "order": {"symbol": sym, "side": side, "qty": 2, "signal_date": sig, "asset_class": ac}}}
def fill(c, sym, side, q, px):
    return {"kind": "fill", "payload": {"broker": "alpaca_paper", "client_order_id": c, "symbol": sym,
            "side": side, "qty": q, "price": px}}
opens = {"SPY": [["2026-12-03", 199.0], ["2026-12-04", 200.0], ["2026-12-07", 201.0]],
         "BTC/USD": [["2026-12-05", 100000.0], ["2026-12-06", 101000.0]]}
recs = [order("a", "SPY", "buy", "2026-12-03"), fill("a", "SPY", "buy", 2, 200.13),
        order("b", "SPY", "sell", "2026-12-04"), fill("b", "SPY", "sell", 2, 200.90),
        order("c", "BTC/USD", "buy", "2026-12-05", "crypto"), fill("c", "BTC/USD", "buy", 0.01, 101200.0)]
r = sim_gap.gap(recs, opens, C)
for x in r["rows"]: print(x["symbol"], x["side"], x["session_date"], x["sim_price"], x["gap_bps"], x["gap_usd"])
print("total", r["total_gap_usd"], "left", r["left_out"])
# expected: buy sim 200.03 gap +0.20 (+5.0 bps); sell sim 201*(1-.00015)=200.96985, gap (200.96985-200.90)*2=+0.1397
# crypto sim 101000*1.001=101101, gap (101200-101101)*0.01=+0.99

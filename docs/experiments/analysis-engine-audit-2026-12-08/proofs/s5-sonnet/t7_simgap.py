from engine.sim_gap import gap
costs={"half_spread_bps":0.5,"slippage_bps":1.0,"commission_usd":0.0,"short_term_tax_rate":0.24}
opens={"SPY":[["2026-12-03",100.0],["2026-12-04",101.0],["2026-12-07",102.0]]}
def rec(seq,kind,payload): return {"seq":seq,"kind":kind,"payload":payload}
orders=[rec(1,"order",{"broker":"alpaca_paper","client_order_id":"a","order":{"symbol":"SPY","side":"buy","qty":1,"asset_class":"us_equity","signal_date":"2026-12-03"}}),
 rec(3,"order",{"broker":"alpaca_paper","client_order_id":"b","order":{"symbol":"SPY","side":"sell","qty":1,"asset_class":"us_equity","signal_date":"2026-12-04"}})]
f=[rec(2,"fill",{"broker":"alpaca_paper","client_order_id":"a","symbol":"SPY","side":"buy","qty":2,"price":101.0}),
   rec(4,"fill",{"broker":"alpaca_paper","client_order_id":"b","symbol":"SPY","side":"sell","qty":2,"price":102.0})]
r=gap(orders+f,opens,costs)
for x in r["rows"]: print(x["side"],x["session_date"],x["sim_price"],x["gap_bps"],x["gap_usd"])
# hand: buy sim=101*(1.00015)=101.01515 ; paper 101 -> gap -0.01515*2=-0.0303 ; sell sim=102*(1-.00015)=101.9847 ; paper 102 -> paper sold higher => gap negative -(102-101.9847)*2=-0.0306
# a fill with no coid, fill on a different symbol
r=gap(orders+[rec(5,"fill",{"broker":"alpaca_paper","symbol":"SPY","side":"buy","qty":1,"price":100})],opens,costs)
print(r["left_out"][0]["reason"], r["fills_left_out"], r["total_gap_usd"])
# order filled days after signal: fill belongs to session day 12-03->12-04; sim uses next listed

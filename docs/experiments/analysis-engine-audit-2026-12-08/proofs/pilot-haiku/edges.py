from datetime import date, timedelta
from engine.data import SessionClock, build_bar
from engine.strategies import VolTarget, BuyAndHold, TrendSMADaily, Context, TrendSMAWeekly
from engine import metrics as M
clk = SessionClock(asset_class="crypto")
def series(closes, start=date(2021,1,1), sym="BTC/USD"):
    return tuple(build_bar(sym, start+timedelta(days=i), c, c, c, c, 1.0, clk) for i, c in enumerate(closes))
ctx = Context(None, False, True)
flat = series([100.0]*40)
print("VolTarget flat (zero vol) scale:", VolTarget(BuyAndHold("BTC/USD")).scale(flat, ctx), "(cap at 1.0, full weight)")
print("VolTarget with too few bars scale:", VolTarget(BuyAndHold("BTC/USD")).scale(series([100.0]*10), ctx))
print("TrendSMADaily 200 days with 199 closes:", TrendSMADaily("BTC/USD", 200).target_weights(series([100.0]*199), ctx))
print("basket_ranks tie check (two identical baskets):", M.basket_ranks([M.loss_basket([(date(2020,1,1)+timedelta(days=i), 100+i) for i in range(30)])]*2))
c1 = [(date(2020,1,1)+timedelta(days=i), 100+i) for i in range(30)]
c2 = [(date(2020,1,1)+timedelta(days=i), 100-i*0.5) for i in range(30)]
print("ranks of (rising, falling) baskets:", M.basket_ranks([M.loss_basket(c1), M.loss_basket(c2)]))
print("ulcer/tuw on 2 points:", M.ulcer_index([100,90]), M.time_under_water([100,90]))

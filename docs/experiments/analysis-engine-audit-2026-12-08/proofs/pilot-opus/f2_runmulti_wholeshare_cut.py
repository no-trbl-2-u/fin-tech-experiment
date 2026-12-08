# run_multi fractional=False: a switch buy cut to cash after sells is floored to 6 decimals, not whole shares,
# so the broker (whole-shares mode) refuses the whole buy and the account sits in cash.
from common import *
from engine.backtest import run_multi
ds = wdays(date(2021,1,4), 6)
# Strategy: day0 -> hold A, day2 -> switch to B
class Sw:
    def target_weights(self, bars, ctx):
        n = len({b.date for b in bars})
        return {"A": 1.0, "B": 0.0} if n < 3 else {"A": 0.0, "B": 1.0}
# A gaps down 10% at the open of the switch-fill day (ds[3]), so the sells raise less cash than sized
a = bars("A", ds, [100,100,100,90,90,90], opens=[100,100,100,90,90,90])
b = bars("B", ds, [33,33,33,33,33,33])
br, led = broker(10_000, fractional=False)
curve = run_multi(Sw(), {"A": a, "B": b}, br, led, ds[0], ds[-1], fractional=False)
print("notes:", [n for n in recs(led,'note')])
print("refusals:", [ (r['reasons'], r['order']['qty']) for r in recs(led,'refusal')])
print("fills:", [(f['symbol'], f['side'], f['qty'], f['date']) for f in recs(led,'fill')])
print("positions at end:", br.positions(), "cash", round(br.cash(),2))
# expected: A sold 99 sh @90 -> cash ~ 10000-9900+8910 = 9010 -> B whole shares floor(9010/(33*1.005)) = 271

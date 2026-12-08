# run(): targets unchanged -> no new orders. A buy refused once (whole-share mode, gap > 0.5% buffer)
# is never retried, so BuyAndHold sits in cash for the entire backtest.
from common import *
from engine.backtest import run
from engine.strategies import BuyAndHold
ds = wdays(date(2021,1,4), 60)
closes = [100.0 + i for i in range(60)]
opens = list(closes); opens[1] = 102.0  # +2% gap over signal close 100
br, led = broker(10_000, fractional=False)
curve = run(BuyAndHold("SPY"), bars("SPY", ds, closes, opens), br, led, ds[0], ds[-1], fractional=False)
print("refusals:", [r['reasons'] for r in recs(led,'refusal')])
print("fills:", len(recs(led,'fill')), "end equity", curve[-1].equity, "bench-ish", 10_000*closes[-1]/closes[0])
br, led = broker(10_000, fractional=True)
curve = run(BuyAndHold("SPY"), bars("SPY", ds, closes, opens), br, led, ds[0], ds[-1])
print("fractional: fills", [(f['qty'],f['price']) for f in recs(led,'fill')], "notes", recs(led,'note'), "end", round(curve[-1].equity,2))

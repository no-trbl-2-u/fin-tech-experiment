import sys; sys.path[:0]=['tests','.']
exec(open('docs/experiments/analysis-engine-audit-2026-12-08/proofs/pilot-sonnet/t1.py').read().split('# A:')[0])
from engine.metrics import compute, benchmark_curve
n=250
closes=[100*1.0028**i for i in range(n)]            # ~ +100% over 250 sessions
opens=[closes[0]]+closes[:-1]                       # no gap: open = prior close
bars=mk('SPY',date(2020,1,6),closes,opens=opens)
for kw in ({}, dict(half_spread_bps=5,slippage_bps=5)):
    b,led=mkb(**kw)
    cur=run(BuyAndHold('SPY'),bars,b,led,bars[0].date,bars[-1].date)
    bc=benchmark_curve(bars,[p.date for p in cur],10000)
    print(kw,'strat',compute(cur)['total_return'],'bench',compute(bc)['total_return'],'cash idle',b.cash(), b.positions())

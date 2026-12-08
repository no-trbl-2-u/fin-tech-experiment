import sys; sys.path[:0]=['tests','.']
exec(open('docs/experiments/analysis-engine-audit-2026-12-08/proofs/pilot-sonnet/t1.py').read().split('# A:')[0])
import json
# Rotate with flip-flop trend; two symbols
class Flip:
    symbol='A'
    def target_weights(s,bars,ctx):
        a=[b for b in bars if b.symbol=='A']
        return {'A':1.0 if a[-1].close>=100 else 0.0}
closesA=[100,100,90,90,100,100]; opensA=[100,100,95,90,95,100]
A=mk('A',date(2020,1,6),closesA,opens=opensA)
B=mk('B',date(2020,1,6),[50]*6,opens=[50,50,50,50,50,50])
b,led=mkb(half_spread_bps=10,slippage_bps=5)
cur=run_multi(Rotate(Flip(),'B'),{'A':A,'B':B},b,led,A[0].date,A[-1].date)
print(b.positions(),b.cash(),[round(p.equity,2) for p in cur])
for l in open(led.path):
    r=json.loads(l)
    if r['kind'] in('fill','refusal','note'): print(r['kind'],{k:v for k,v in r['payload'].items() if k in('date','side','symbol','qty','price','reasons','msg','sized_qty','sim_date')})
# misaligned
B2=B[:-1]
try: run_multi(Rotate(Flip(),'B'),{'A':A,'B':B2},*mkb(),A[0].date,A[-1].date)
except Exception as e: print(type(e).__name__,e)

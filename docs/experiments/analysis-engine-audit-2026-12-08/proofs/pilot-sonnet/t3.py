import sys; sys.path[:0]=['tests','.']
from datetime import date, timedelta
from engine import metrics as M
import math
d0=date(2020,1,1)
def cv(vals): return [(d0+timedelta(days=i),v) for i,v in enumerate(vals)]
c=M.compute(cv([100,110,99,121]))
print(c)
# hand: total .21 ; mdd (110-99)/110=.1 ; rets .1,-.1,.2222
rets=[.1,-.1,121/99-1]; m=sum(rets)/3; sd=math.sqrt(sum((r-m)**2 for r in rets)/2)
print('vol exp',sd*math.sqrt(252),'cagr exp',1.21**(365.25/3)-1)
print('two pts',M.compute(cv([100,101])))
# cvar
print(M.cvar([-.1]*1+[0.01]*19), M.cvar([-.1,-.05]+[.01]*18), M.cvar([.01]*20))
# window returns & basket len 22
v=[100*1.001**i for i in range(22)]
print(M.loss_basket(cv(v)))
v=[100*1.001**i for i in range(21)]
print(M.loss_basket(cv(v)))
# tuw
print(M.time_under_water([100,90,95,100,99,98,101]))  # exp 2? points below peak: 90,95 (run2), then 100 resets; 99,98 run2
print(M.ulcer_index([100,90]), math.sqrt((0+.01)/2))
# after tax
print(M.after_tax_return(100,120,20,.25), M.after_tax_return(100,90,-10,.25))
# benchmark_curve
class B: 
    def __init__(s,d,c): s.date=d;s.close=c
print(M.benchmark_curve([B(d0,10),B(d0+timedelta(1),11)],[d0,d0+timedelta(1)],1000))
# intervals determinism / L<block
v=[100*(1+0.01*((-1)**i)) for i in range(30)]
print(M.basket_intervals(cv(v),n=20,block=21)['cvar95'])
# crypto vol
print(M.compute(cv([100,101,100,102]),365)['volatility'])
# nan equity
for bad in ([100,float('nan')],[100,0]):
    try: M.compute(cv(bad))
    except Exception as e: print('err',e)
# numpy float
import numpy as np
try: M.compute(cv(list(np.array([100.,101.,102.]))));print('np float ok')
except Exception as e: print('np err',e)
try: M.compute(cv(list(np.array([100,101,102]))));print('np int ok')
except Exception as e: print('np int err',e)

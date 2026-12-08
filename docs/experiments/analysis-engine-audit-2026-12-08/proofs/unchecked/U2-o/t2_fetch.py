import sys, math
sys.path.insert(0, "/home/user/fin-tech-experiment/scripts")
from datetime import date, timedelta
import fetch_option_bars as f
from engine import options as opt
print("third fridays", f.expiries())
print("windows", [f.window(e) for e in f.expiries()][:2], f.window(f.expiries()[-1]))
print("occ", f.occ_symbol("SPY", date(2024,3,15), "C", 512.0), opt.parse_occ(f.occ_symbol("SPY", date(2024,3,15), "P", 512.5)))
# synthetic NYSE calendar: weekdays minus 2023 holidays in Oct-Dec and 2024 Jan
hol = {date(2023,11,23), date(2023,12,25), date(2024,1,1), date(2024,1,15)}
d=f.SPY_START; sess=[]
while d <= date(2024,1,31):
    if d.weekday()<5 and d not in hol: sess.append(d)
    d+=timedelta(days=1)
spy={x: 400+math.sin(i) for i,x in enumerate(sess)}
s,e = f.window(f.expiries()[0])
win=[x for x in sess if s<=x<=e]
for W in (20,60):
    ok=0
    for x in win:
        hist=[spy[y] for y in sess if y<x]
        try: opt.realised_vol(hist, W); ok+=1
        except opt.OptionsError: pass
    print(f"window {W}: first contract window {s}..{e} has {len(win)} sessions, priceable {ok}")
print("closes before first window day:", len([y for y in sess if y<s]))
# Hull checks and parity
print("Hull call", opt.bs_price("C",42,40,0.5,0.1,0.2), "put", opt.bs_price("P",42,40,0.5,0.1,0.2))
c=opt.bs_price("C",100,95,0.3,0.04,0.3); p=opt.bs_price("P",100,95,0.3,0.04,0.3)
print("parity err", c-p-(100-95*math.exp(-0.04*0.3)))
print("parse", opt.parse_occ("SPY240315C00500000"), opt.parse_occ("brkb 241220P00412500"))
for bad in ("SPY241320C00500000","SPY240315X00500000","SPY240315C0050000","SPY240315C00000000"):
    try: print("BAD accepted", opt.parse_occ(bad))
    except opt.OptionsError as e: print("refused", bad)
import statistics
cl=[100*math.exp(0.01*((-1)**i)*i/10) for i in range(30)]
r=[math.log(cl[i+1]/cl[i]) for i in range(29)][-10:]
print("rv", opt.realised_vol(cl,10), statistics.stdev(r)*math.sqrt(252))
print("fees sell 2 @1.5", opt.fees("sell",2,1.5,{"commission_per_contract":0,"orf_per_contract":0.015,"occ_per_contract":0.025,"cat_per_contract":0.0003,"taf_per_contract_sell":0,"sec_fee_rate_sell":0.0000206}), "exp", 2*0.0403+0.0000206*300)

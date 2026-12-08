exec(open("t1.py").read().split("b,days=run(")[0])
px=[100,101,100,102,101,103,102,104]
def setup(n=7):
    b=mk(); d=date(2024,1,2); days=[]
    while len(days)<8:
        if d.weekday()<5: days.append(d)
        d+=timedelta(1)
    for i in range(n):
        bb=bar("SPY",days[i],px[i],px[i]); b.begin_session(bb); b.mark_close(bb)
    return b,days
# A: padded buy, compact sell
b,days=setup()
bb=bar("SPY",days[7],104,104); b.begin_session(bb)
print(b.submit(Order("SPY   240119C00100000","buy",1,None,"us_option",signal_date=days[6])))
print("pos",b.positions())
print("compact sell:",b.submit(Order("SPY240119C00100000","sell",1,None,"us_option",signal_date=days[6])))
# B: zero-priced buy with caller est_price on expiry day (OTM)
b,days=setup(8)   # last day days[7]=Jan 11 ; expiry Jan 11 call strike 200
b2=mk()
for i in range(7):
    x=bar("SPY",days[i],px[i],px[i]); b2.begin_session(x); b2.mark_close(x)
x=bar("SPY",days[7],104,104); b2.begin_session(x)
r=b2.submit(Order("SPY240111C00200000","buy",50,0.05,"us_option",signal_date=days[6]))
print(r, "cash",b2.cash(),"eq",b2.equity())
# C: sell-side sec fee / buy fee notional
print(opt.fees("sell",3,2.0,cfg["fees"]), "expect", 3*(0.015+0.025+0.0003)+0.0000206*3*100*2.0)
print(opt.fill_price(2.0,"buy","far",0.063),opt.fill_price(2.0,"sell","far",0.063))

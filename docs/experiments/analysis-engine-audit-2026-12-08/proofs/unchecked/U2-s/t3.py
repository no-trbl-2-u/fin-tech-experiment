exec(open("t2.py").read().split("# A:")[0])
px=[100,101,100,102,101,103,102,100]
b=mk(); d=date(2024,1,2); days=[]
while len(days)<9:
    if d.weekday()<5: days.append(d)
    d+=timedelta(1)
for i in range(7):
    x=bar("SPY",days[i],px[i],px[i]); b.begin_session(x); b.mark_close(x)
# days[7]=Jan 11 : call strike 100 expires that day; open 100.01
x=bar("SPY",days[7],100.01,103); b.begin_session(x)
sym="SPY240111C00100000"
r=b.submit(Order(sym,"buy",10,None,"us_option",signal_date=days[6])); print(r)
print("BS 1-day ATM mid per share:", round(opt.bs_price("C",100.01,100,1/365,0,0.2),3))
b.mark_close(x)
x=bar("SPY",days[8],103,103); b.begin_session(x); print("cash",b.cash(),"pos",b.positions())

import math
from datetime import date
from engine import options as o
S,K,T,r,v=100,100,1,0.05,0.2
c=o.bs_price("C",S,K,T,r,v); p=o.bs_price("P",S,K,T,r,v)
print("call",c,"expect 10.4506; put",p,"expect 5.5735")
print("parity",c-p-(S-K*math.exp(-r*T)))
for (s,k,t,rr,vv) in [(100,80,0.3,0.03,0.25),(100,130,0.1,0.0,0.4),(50,50,1e-6,0.05,0.3)]:
    d=o.bs_price("C",s,k,t,rr,vv)-o.bs_price("P",s,k,t,rr,vv)-(s-k*math.exp(-rr*t)); print("parity",d)
# zero vol, zero time
print("vol0 call",o.bs_price("C",100,95,1,0.05,0),"expect",100-95*math.exp(-.05))
print("vol0 put OTM fwd",o.bs_price("P",100,95,1,0.05,0))
print("T0",o.bs_price("P",90,100,0,0.05,0.2))
# deep OTM -> zero price
print("deep OTM call",o.bs_price("C",500,800,5/365,0.05,0.1), "fill buy",o.fill_price(o.bs_price("C",500,800,5/365,0.05,0.1),"buy","far",0.063))
print("deep OTM put tiny vol", o.bs_price("P",500,300,5/365,0.05,0.05))
# deep ITM no issue
print("deep ITM call",o.bs_price("C",500,100,0.5,0.05,0.2),"intrinsic fwd",500-100*math.exp(-.025))
# day count: expiry 2024-06-21 from 2024-03-22 -> 91 days
print("years",o.years_to_expiry(date(2024,3,22),date(2024,6,21)), 91/365)
# realised vol hand check
import random
cl=[100,101,99,102,100]; rets=[math.log(cl[i+1]/cl[i]) for i in range(4)]; m=sum(rets)/4
exp=math.sqrt(sum((x-m)**2 for x in rets)/3*252); print("rv",o.realised_vol(cl,4),exp)
print("annual_rate",o.annual_rate(0.0002), 252*math.log(1.0002))
# fill/fees
print("buy","far",o.fill_price(10,"buy","far",.063),o.fill_price(10,"sell","half",.063))
# dividend effect: SPY q ~1.3%: BS with continuous yield
def bsq(right,S,K,T,r,v,q):
    sd=v*math.sqrt(T); d1=(math.log(S/K)+(r-q+.5*v*v)*T)/sd; d2=d1-sd; N=o._ncdf
    return S*math.exp(-q*T)*N(d1)-K*math.exp(-r*T)*N(d2) if right=="C" else K*math.exp(-r*T)*N(-d2)-S*math.exp(-q*T)*N(-d1)
for (right,Kk,T) in [("C",480,30/365),("C",480,90/365),("P",480,30/365),("P",480,90/365)]:
    a=o.bs_price(right,480,Kk,T,0.05,0.15); b=bsq(right,480,Kk,T,0.05,0.15,0.013)
    print("q=1.3%",right,T*365,"model",round(a,3),"with div",round(b,3),"pct",round(100*(a/b-1),2))
# American: CRR binomial
def crr(right,S,K,T,r,v,q,n,amer):
    dt=T/n;u=math.exp(v*math.sqrt(dt));d=1/u;pu=(math.exp((r-q)*dt)-d)/(u-d);disc=math.exp(-r*dt)
    vals=[max((S*u**j*d**(n-j)-K)*(1 if right=="C" else -1),0) for j in range(n+1)]
    for i in range(n-1,-1,-1):
        vals=[disc*(pu*vals[j+1]+(1-pu)*vals[j]) for j in range(i+1)]
        if amer: vals=[max(vals[j],(S*u**j*d**(i-j)-K)*(1 if right=="C" else -1)) for j in range(i+1)]
    return vals[0]
for (right,Kk,T) in [("P",480,30/365),("P",540,30/365),("P",600,30/365),("P",480,90/365),("C",480,90/365),("C",430,90/365)]:
    e=crr(right,480,Kk,T,0.05,0.15,0.013,1500,False); a=crr(right,480,Kk,T,0.05,0.15,0.013,1500,True)
    print("American prem",right,Kk,round(T*365),"euro",round(e,3),"amer",round(a,3),"pct",round(100*(a/e-1),2))

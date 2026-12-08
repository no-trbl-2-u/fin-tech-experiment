import math
from datetime import date
from engine import options as opt

def ncdf(x): return 0.5*math.erfc(-x/math.sqrt(2))

print("== Hull textbook: S=42,K=40,r=.1,s=.2,T=.5 -> C=4.7594, P=0.8086")
print(round(opt.bs_price("C",42,40,.5,.1,.2),4), round(opt.bs_price("P",42,40,.5,.1,.2),4))
print("== S=K=100,T=1,r=.05,s=.2 -> C=10.4506 P=5.5735")
print(round(opt.bs_price("C",100,100,1,.05,.2),4), round(opt.bs_price("P",100,100,1,.05,.2),4))

print("== put-call parity max error over grid")
err=0
for S in (50,90,100,110,200):
    for K in (60,100,150):
        for T in (0.01,0.1,1,3):
            for r in (-0.01,0,0.05):
                for v in (0.01,0.2,0.8):
                    c=opt.bs_price("C",S,K,T,r,v); p=opt.bs_price("P",S,K,T,r,v)
                    err=max(err,abs(c-p-(S-K*math.exp(-r*T))))
print("parity max err", err)
print("== zero vol: C(S=100,K=100,T=1,r=.05) expect 100-100e^-.05 =", 100-100*math.exp(-.05), opt.bs_price("C",100,100,1,.05,0))
print("   P zero vol r=.05 K=110 expect", 110*math.exp(-.05)-100, opt.bs_price("P",100,110,1,.05,0))
print("== small vol limit continuity", opt.bs_price("C",100,100,1,.05,1e-9))
print("== T=0 intrinsic C 105/100 expect 5:", opt.bs_price("C",105,100,0,.05,.2), " P:", opt.bs_price("P",105,100,0,.05,.2))
print("== deep ITM call S=1000 K=1 T=1 r=.05 expect 1000-e^-.05 =", 1000-math.exp(-.05), opt.bs_price("C",1000,1,1,.05,.2))
print("== deep OTM call S=1 K=1000:", opt.bs_price("C",1,1000,1,.05,.2))
print("== years_to_expiry 2024-01-01 -> 2024-12-31 expect 365/365=1:", opt.years_to_expiry(date(2024,1,1),date(2024,12,31)))
print("== annual_rate(0.0002) expect 252 ln(1.0002)=", 252*math.log(1.0002), opt.annual_rate(0.0002))

print("== realised vol: alternating +-1% log returns, window 4")
import statistics
closes=[100]
for i in range(10): closes.append(closes[-1]*math.exp(0.01 if i%2==0 else -0.01))
rets=[math.log(closes[i+1]/closes[i]) for i in range(len(closes)-1)][-4:]
print("expected", statistics.stdev(rets)*math.sqrt(252), "got", opt.realised_vol(closes,4))

print("== expiry-day pricing: today==expiry, ATM, spot 500, realised vol 15%")
c=opt.Contract("SPY",date(2024,6,21),"C",500.0)
cl=[500*math.exp(0.0095*((-1)**i)) for i in range(70)]
print("model_price on expiry day:", opt.model_price(c,500.0,date(2024,6,21),cl,0.05,60,0.01425,"add"))
v=opt.realised_vol(cl,60)
print("BS value with 6.5h left (1/252 yr of trading):", opt.bs_price("C",500,500,1/252,0.05,v))
print("fill price buy far:", opt.fill_price(opt.model_price(c,500.0,date(2024,6,21),cl,0.05,60,0.01425,"add"),"buy","far",0.063))
print("day before expiry model:", opt.model_price(c,500.0,date(2024,6,20),cl,0.05,60,0.01425,"add"))

print("== fill_price + fees: mid 2.00 buy far hs .063 -> 2.126; sell -> 1.874")
print(opt.fill_price(2.0,"buy","far",.063), opt.fill_price(2.0,"sell","far",.063))
fc={"commission_per_contract":0,"orf_per_contract":.015,"occ_per_contract":.025,"cat_per_contract":.0003,"taf_per_contract_sell":0,"sec_fee_rate_sell":.0000206}
print("fees sell 3 @1.874 expect", 3*.0403+.0000206*3*100*1.874, opt.fees("sell",3,1.874,fc))

print("== dividend yield ignored: Merton with q=1.3% vs code, SPY 500 ATM 45d, r=5%, vol 15%")
def merton(right,S,K,T,r,q,v):
    d1=(math.log(S/K)+(r-q+.5*v*v)*T)/(v*math.sqrt(T)); d2=d1-v*math.sqrt(T)
    if right=="C": return S*math.exp(-q*T)*ncdf(d1)-K*math.exp(-r*T)*ncdf(d2)
    return K*math.exp(-r*T)*ncdf(-d2)-S*math.exp(-q*T)*ncdf(-d1)
T=45/365
for right in "CP":
    a=opt.bs_price(right,500,500,T,.05,.15); b=merton(right,500,500,T,.05,.013,.15)
    print(right,"code",round(a,4),"with q",round(b,4),"rel diff %.2f%%"%(100*(a-b)/b))

print("== American early exercise premium (CRR tree, 2000 steps), no dividend, r=5%, vol 15%, 45d")
def crr(right,S,K,T,r,v,n,american,q=0.0):
    dt=T/n; u=math.exp(v*math.sqrt(dt)); d=1/u; p=(math.exp((r-q)*dt)-d)/(u-d); df=math.exp(-r*dt)
    vals=[max((S*u**j*d**(n-j)-K) if right=="C" else (K-S*u**j*d**(n-j)),0) for j in range(n+1)]
    for i in range(n-1,-1,-1):
        vals=[df*(p*vals[j+1]+(1-p)*vals[j]) for j in range(i+1)]
        if american:
            vals=[max(vals[j], (S*u**j*d**(i-j)-K) if right=="C" else (K-S*u**j*d**(i-j))) for j in range(i+1)]
    return vals[0]
for K in (500,520,550):
    e=crr("P",500,K,T,.05,.15,1500,False); am=crr("P",500,K,T,.05,.15,1500,True)
    print("put K",K,"euro",round(e,4),"amer",round(am,4),"premium %.3f%%"%(100*(am-e)/e))

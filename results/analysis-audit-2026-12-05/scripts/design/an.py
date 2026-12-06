import csv, math, sys, random, statistics as st
R='/home/user/fin-tech-experiment/data/verified/'
CUT='2024-12-02'
def load(n):
    rows=[(r['date'],float(r['close']),float(r['open'])) for r in csv.DictReader(open(R+n))]
    return [r for r in rows if r[0]<=CUT]
spy=load('spy_daily.csv'); qqq=load('qqq_daily.csv'); btc=load('btc_usd_daily.csv'); eth=load('eth_usd_daily.csv')
def rets(x): return [(x[i][0],x[i][1]/x[i-1][1]-1) for i in range(1,len(x))]
def mdd(v):
    p=v[0];w=0
    for a in v: p=max(p,a); w=max(w,(p-a)/p)
    return w
def curve(r): 
    v=[1.0]
    for _,x in r: v.append(v[-1]*(1+x))
    return v
for n,x in [('SPY',spy),('QQQ',qqq),('BTC',btc),('ETH',eth)]:
    r=rets(x); rr=[a for _,a in r]
    worst=min(r,key=lambda t:t[1]); v=curve(r)
    s=sorted(rr); cvar=sum(s[:max(1,int(len(s)*.05))])/max(1,int(len(s)*.05))
    print(n,'first',x[0][0],'days',len(rr),'worstday',worst,'days<=-5%',sum(1 for a in rr if a<=-.05),'days<=-10%',sum(1 for a in rr if a<=-.10),'maxDD',round(mdd(v),3),'CVaR5',round(cvar,4))
print('SPY gate DD limit 0.75*maxDD =',round(.75*mdd(curve(rets(spy))),3))
# power: weekly-26 trend on QQQ excess vs SPY (approx; signal = prior-week close > mean of last 26 weekly closes, hold QQQ else cash)
q=qqq; dates=[d for d,_,_ in q]; cl=[c for _,c,_ in q]
import datetime
def wk(d): return datetime.date.fromisoformat(d).isocalendar()[:2]
wclose={} # week -> last index
for i,d in enumerate(dates): wclose[wk(d)]=i
widx=sorted(wclose.values())
sig=[0]*len(dates)
for k in range(26,len(widx)):
    m=sum(cl[widx[j]] for j in range(k-25,k+1))/26
    on=1 if cl[widx[k]]>m else 0
    end=widx[k+1] if k+1<len(widx) else len(dates)-1
    for i in range(widx[k]+1,end+1): sig[i]=on
sd={d:i for i,d in enumerate(dates)}
spyr=dict(rets(spy)); qr=dict(rets(qqq))
ex=[];st_r=[];sp_r=[]
for d,i in sd.items():
    if i==0 or d not in spyr: continue
    r=sig[i-1]*qr[d] if i>0 else 0   # position decided at i-1 close
    st_r.append(r); sp_r.append(spyr[d]); ex.append(r-spyr[d])
n=len(ex); mu=sum(ex)/n; sdv=st.stdev(ex)
print('trend_w26 QQQ approx: days',n,'mean daily excess vs SPY',mu,'ann excess',mu*252,'daily TE',sdv,'ann TE',sdv*math.sqrt(252))
print('strategy vol ann',st.stdev(st_r)*math.sqrt(252),'SPY vol',st.stdev(sp_r)*math.sqrt(252), 'strat mdd',mdd(curve(list(zip(range(n),st_r)))),'spy mdd (same dates)',mdd(curve(list(zip(range(n),sp_r)))))
def days_needed(z,sd_,mean): return math.ceil((z*sd_/mean)**2)
nd=st.NormalDist()
for m in (1,10,30):
    zc=nd.inv_cdf(1-.05/(2*m))
    for pw in (.5,.8,.9):
        z=zc+(nd.inv_cdf(pw) if pw>.5 else 0)
        d=days_needed(z,sdv,mu) if mu>0 else None
        print('rules_tried',m,'power',pw,'days',d,'months',round(d/21,1) if d else None)
# excess return needed: what true annual excess is detectable in 63 trading days (3 months) at 80% power, 1 rule
for days in (21,63,126,252):
    zz=nd.inv_cdf(.975)+nd.inv_cdf(.8)
    mind=zz*sdv/math.sqrt(days)*252
    print('days',days,'min detectable ann excess vs SPY (80% pw, 1 rule, TE from trend_w26)',round(mind,3))
# fluke pass rate of a zero-edge 0.6*SPY (rest cash) strategy vs gate over rolling windows
ret_s=[a for _,a in rets(spy)]
for W in (21,63,126,252):
    ok=0;tot=0;okr=0
    for s0 in range(0,len(ret_s)-W,5):
        w=ret_s[s0:s0+W]
        sv=[1];bv=[1]
        for x in w: sv.append(sv[-1]*(1+.6*x)); bv.append(bv[-1]*(1+x))
        rr=sv[-1]>=bv[-1]; dd=mdd(sv)<=.75*mdd(bv)
        tot+=1; ok+= rr and dd; okr+=rr
    print('window',W,'zero-edge 60% beta strategy passes gate in',round(ok/tot,3),'return-only',round(okr/tot,3))

from h import *
import statistics
# luck: known leads. bench flat 0; rule leads alternating 0.002,0.001 over 20 days -> 19 leads
n=20
b=[0.0]*n
lead=[0.0]+[0.002 if i%2 else 0.001 for i in range(n-1)]
f=fwd(n,[(R1,True,lead)],b)
dd=[dec("2026-12-03","kept",R1,R1,160)]
c=ls.score(dd,f)["luck"]
leads=lead[1:]
m=sum(leads)/len(leads); s=statistics.stdev(leads)
print("hand mean",m,"sd",s,"t",m/(s/len(leads)**.5))
print({k:c[k] for k in("lead_days","mean_daily_lead","daily_lead_stdev","critical_value","t_statistic","verdict","days_needed","months_needed","days_needed_floor")})
print("z160",statistics.NormalDist().inv_cdf(1-0.05/320))
# n days vs returns: n=60 -> 59 leads; verdict gate uses n
n=60
lead=[0.0]+[0.002+0.0005*((-1)**i) for i in range(n-1)]
f=fwd(n,[(R1,True,lead)],[0.0]*n)
c=ls.score([dec("2026-12-03","kept",R1,R1,1)],f)["luck"]
print("n=60 lead_days",c["lead_days"],c["verdict"])
# annualised return
f=fwd(20,[(R1,True,[0.0]+[0.003]*19)],[0.0]*20)
c=ls.score([],f)["luck"]
print("ret",c["forward_return"],"per year",c["forward_return_per_year"], "span days", (date.fromisoformat(f['last_date'])-date.fromisoformat(f['forward_start'])).days)

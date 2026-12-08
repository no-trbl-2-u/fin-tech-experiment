from h import *
n=10
rets=[0.01]*n
f=fwd(n,[(R1,True,rets)],[0.0]*n)
r=f["results"][0]; e0=r["curve"][0][1]; e1=r["curve"][-1][1]
r.update(realised_pnl=150.0,start_equity=e0,end_equity=e1)
f["benchmark_result"]={"realised_pnl":0.0,"start_equity":2000.0,"end_equity":2200.0}
a=ls.after_tax(f,(0.3,None))
print("rule before/after",a["entries"][0]["return_before_tax"],a["entries"][0]["return_after_tax"],"hand",round(e1/e0-1,6),round((e1-45)/e0-1,6))
print("bench",a["benchmark"])
# stale / inconsistent end_equity vs curve not detected
r["end_equity"]=e1*2
a=ls.after_tax(f,(0.3,None)); print("end_equity doubled vs curve ->",a["entries"][0]["return_before_tax"], "curve says", round(e1/e0-1,6))
# loss gives no credit
r["end_equity"]=e1; r["realised_pnl"]=-500
print("neg pnl after",ls.after_tax(f,(0.3,None))["entries"][0]["return_after_tax"])
# benchmark start_equity differs from benchmark curve first point (2000 vs curve first)
print("bench curve first",f["benchmark_curve"][0][1])

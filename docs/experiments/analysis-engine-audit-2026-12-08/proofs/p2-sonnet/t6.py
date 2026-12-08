from h import *
import copy, tempfile, os, json
random.seed(7)
n=90
ds=days(n)
RS=[R1,R2,{"symbol":"QQQ","strategy":"tsmom","months":12}]
rets=[[random.gauss(0.001*(i+1),0.01) for _ in range(n)] for i in range(3)]
bm=[random.gauss(0.0005,0.008) for _ in range(n)]
f=fwd(n,[(RS[i],i==0,rets[i]) for i in range(3)],bm)
f["results"].append({"kind":"ai_trader","rule":None,"label":"AI trader","current":False,"curve":curve(ds,[0.0005]*n),"decisions":3,"fills":2,"refusals":0})
# hand change test
d=[dec(ds[1],"changed",RS[1],RS[0],5)]
c=ls.score(d,f)["changes"][0]
hand=lambda r,i: math.prod(1+x for x in r[i+1:])-1
print("new",c["new_rule"]["return"],round(hand(rets[0],1),6),"old",c["old_rule"]["return"],round(hand(rets[1],1),6),"bench",c["benchmark"]["return"],round(hand(bm,1),6))
# overfit section
cnt={"n":143,"distinct":20,"effective":8,"cut":0.7}
o=ls.overfit_section(f,ds,ls.load_forward(f)[2],cnt)
for r in o["rules"]: print(r["label"],r["sharpe_ann"],r["dsr_at_n"],r["dsr_at_n_effective"])
print("pbo",o["pbo"],o["pbo_blocks"])
# hand annualised sharpe rule0
r0=[ls.load_forward(f)[2][ls.loop_log.rule_key(R1)]]
e=r0[0]; rr=[e[i]/e[i-1]-1 for i in range(1,len(e))]
m=sum(rr)/len(rr); s=(sum((x-m)**2 for x in rr)/(len(rr)-1))**.5
print("hand sharpe ann", m/s*252**.5)
# full main
d_=tempfile.mkdtemp(); json.dump(f,open(d_+"/f.json","w"))
open(d_+"/tax.yaml","w").write("short_term_tax_rate: 0.3\n")
rc=ls.main(["--decisions",d_+"/none","--forward",d_+"/f.json","--out",d_+"/o.json","--tax",d_+"/tax.yaml","--trials",d_+"/tr.jsonl"])
print("rc",rc)

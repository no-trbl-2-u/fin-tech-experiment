from common import *
import importlib.util
spec=importlib.util.spec_from_file_location("pm",ROOT+"/scripts/loop_postmortem.py"); pm=importlib.util.module_from_spec(spec); spec.loader.exec_module(pm)
from engine import regime
days=sessions(30)
bench=[[d,100.0+i] for i,d in enumerate(days)]
# hand curve: 100,95,96,100.5,90,91 then up
vals=[100,95,96,100.5,90,91]+[92+i for i in range(24)]
cur=[[d,v] for d,v in zip(days,vals)]
eps=regime.episodes(cur, regime.tags(bench))
print("episodes:", [(e['peak'],e['trough'],e['recovered'],e['depth'],e['sessions_down']) for e in eps])
# expected: peak d0 (100) trough d1 (95) depth .05 rec d3 ; peak d3 100.5 trough d4 (90) depth .104478 recovered at later >=100.5
w=regime.worst_days(cur,bench,regime.tags(bench))
print("worst:", [(x['date'],x['return']) for x in w][:3], "expect d4 -0.1045, d1 -0.05, ...")
# rule change between runs: previous belongs to rule A, now rule B
def doc(rule_idx, vals):
    return {"forward_start":days[0],"last_date":days[-1],"days":len(days),"benchmark":"SPY","benchmark_curve":bench,
            "results":[{"rule":RULES[rule_idx],"current":True,"curve":[[d,v] for d,v in zip(days,vals)]}]}
A=pm.build(doc(0,vals))
B_vals=[100,99,98,97,96,95]+[96+i for i in range(24)]
B=pm.build(doc(1,B_vals), A)
print("prev rule", A['label'], "now", B['label'], "since_last:", B['since_last'])
# same day rerun
A2=pm.build(doc(0,vals), A)
print("same-day rerun since_last:", A2['since_last']['new_worst_days'], A2['since_last']['new_episodes'], "(first run said", A['since_last']['new_worst_days'], A['since_last']['new_episodes'],")")
# two current rules same key? / no current
d=doc(0,vals); d["results"][0]["current"]=False
try: pm.build(d)
except ValueError as e: print("no current ->", e)
# curve shorter than bench
d=doc(0,vals); d["results"][0]["curve"]=d["results"][0]["curve"][:-1]
try: pm.build(d)
except ValueError as e: print("short ->",e)
# unknown regimes under 20
print("regimes first/last", A["regimes"][0], A["regimes"][19], A["regimes"][20], A["regimes"][-1])

import sys, json
sys.path.insert(0, "scripts")
import crosscheck_gap as cg
lim = {"max_return_gap_pts":1.0,"max_drawdown_gap_pts":3.0}
def ours(cagr, dd, start="2016-01-04", end="2024-11-29"):
    return cg.ours_from_result({"start":start,"end":end,"metrics":{"strategy":{"cagr":cagr,"max_drawdown":dd}}})
# exactly 1.0 / 3.0 point gaps, as the owner would type them (3 decimals)
bad=[]
import itertools
for a in range(1000, 1600, 7):
    for g in (1.0,):
        o=ours(a/1000/100, 0.3374); q=cg.qc_from_numbers(str(a/1000-g), "33.74")
        v=cg.check(o,q,lim)
        if v["verdict"]=="BLOCK" and abs(v["return_gap_pts"]-g)<1e-9: bad.append((a/1000, v["return_gap_pts"]))
print("exact-1.0-gap cases blocked by float error:", len(bad), bad[:3])
bad2=[]
for a in range(100, 700, 3):
    o=ours(0.1, a/1000/1); q=cg.qc_from_numbers("10.0", f"{a/10-3:.1f}")
    v=cg.check(o,q,lim)
    if v["verdict"]=="BLOCK" and abs(v["drawdown_gap_pts"]-3.0)<1e-9: bad2.append((a/10, v["drawdown_gap_pts"]))
print("exact-3.0-gap dd cases blocked:", len(bad2), bad2[:3])
# windows differ: ours 2016-2024 vs QC any
print("window mismatch not checked:", cg.check(ours(0.1487,0.3374,"2020-01-02","2020-12-31"), cg.qc_from_numbers("14.5","33.0"), lim)["verdict"])
# QC fraction typed instead of percent
print("qc 0.145 (fraction):", cg.check(ours(0.1487,0.3374), cg.qc_from_numbers("0.145","0.33"), lim)["verdict"])
# QC drawdown given as fraction 0.337 : dd 0.337% vs 33.74 -> BLOCK (safe)
# comma decimal
try: print("qc '14,5' ->", cg.qc_from_numbers("14,5","33,7"))
except Exception as e: print("comma", e)
# ours drawdown negative handled
print(ours(0.1487,-0.3374))
# QC drawdown reported as fraction in JSON e.g. 0.337 (not %) accepted
print("qc dd .337 accepted:", cg.qc_from_numbers("14.5","0.337"))
# ours with cagr key but capital different: run_backtest doesn't record? fine
# ours file from run_backtest has holdout? holdout_hits when 'end' beyond
try: ours(0.1,0.3,"2016-01-04","2025-03-31")
except Exception as e: print("holdout end:", e)
# ours result without end/start keys:
print("no dates:", cg.ours_from_result({"metrics":{"strategy":{"cagr":0.1,"max_drawdown":0.3}}}))

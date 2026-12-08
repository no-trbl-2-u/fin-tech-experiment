import sys; sys.path.insert(0,"/home/user/fin-tech-experiment/scripts")
import crosscheck_gap as c
lim={"max_return_gap_pts":1.0,"max_drawdown_gap_pts":3.0}
# ours 11.9 vs QC 12.9 : gap exactly 1.0 by hand
for o,q in [(11.9,12.9),(0.1+0.2,0.0),(13.9,12.9),(12.9,11.9),(10.3,9.3)]:
    print(o,q,abs(o-q),c.check((o,10.0),(q,10.0),lim)["verdict"])
# via file path: ours cagr fraction
ours=c.ours_from_result({"metrics":{"strategy":{"cagr":0.119,"max_drawdown":0.337}}}); print(ours)
qc=c.qc_from_numbers("12.9%","33.7%"); print(qc, c.check(ours,qc,lim)["verdict"])

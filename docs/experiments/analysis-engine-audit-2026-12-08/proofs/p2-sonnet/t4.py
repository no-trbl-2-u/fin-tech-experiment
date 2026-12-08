from h import *
from engine import trials, loop_log
import tempfile,os
random.seed(5)
def mk(n):
    r=[random.gauss(0.001,0.01) for _ in range(n)]
    return r
base30=mk(30)
RA={"symbol":"QQQ","strategy":"buyhold"}; RB={"symbol":"QQQ","strategy":"trend","months":10}
def fw(n):
    return fwd(n,[(RA,True,base30[:n]),(RB,False,base30[:n])],[0.0]*n)
d=tempfile.mkdtemp(); p=d+"/t.jsonl"
# day 1 registry: 5 days
trials.append(p, trials.from_forward(fw(5)))
c5=loop_log.trial_counts(p, trials.from_forward(fw(30)))
print("registry from day 5, pending day 30 (series perfectly identical):",c5)
p2=d+"/t2.jsonl"
c30=loop_log.trial_counts(p2, trials.from_forward(fw(30)))
print("fresh registry, day 30:",c30)
# N growth per daily run: does rule key bloat?
print("lines", len(trials.read(p)))

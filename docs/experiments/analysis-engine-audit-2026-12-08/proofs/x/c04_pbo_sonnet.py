import math, random, itertools
from statistics import NormalDist
from engine import overfit as o
ND=NormalDist()
# PSR hand value: SR=0.1,T=251,skew=-0.5,kurt=4 sr*=0.05
sr,T,sk,ku=0.1,251,-0.5,4.0
den=1-sk*sr+(ku-1)/4*sr**2
want=ND.cdf((sr-0.05)*math.sqrt(T-1)/math.sqrt(den))
print("psr", o.psr(sr,0.05,T,sk,ku), want)
# E[max] N=100 var=1: textbook ~ 2.5 (known value 2.5066..)
print("emax N=100", o.expected_max_sharpe(1.0,100), "MC:", end=" ")
random.seed(1); m=0; R=20000
for _ in range(R): m+=max(random.gauss(0,1) for _ in range(100))
print(m/R)
# skew_kurt of normal ~ (0,3)
r=[random.gauss(0,1) for _ in range(200000)]; print("skew,kurt",o.skew_kurt(r))
# DSR with N=1? n<2 None
print("dsr_of n=1:", o.dsr_of(r[:100],[r[:100],r[100:200]],1))
# CSCV: pure noise PBO~0.5
random.seed(2)
M=[[random.gauss(0,0.01) for _ in range(160)] for _ in range(20)]
c=o.cscv(M,16); print("noise pbo",c["pbo"],c["pbo_le_median"],c["n_combos"],c["median_logit"])
# one dominant trial -> PBO 0
M2=[row[:] for row in M]; M2[0]=[0.01+random.gauss(0,0.002) for _ in range(160)]
print("dominant pbo", o.cscv(M2,16)["pbo"])
# anti-persistent: trial rank flips -> PBO 1: trial i has +mu in first half days, -mu second half
T=160; M3=[]
for i in range(5):
    M3.append([ (0.01 if (d<80)==(i%2==0) else -0.01)+ (i+1)*1e-5*((d*7919)%13-6) for d in range(T)])
print("flip pbo", o.cscv(M3,16)["pbo"])
# odd N, rank exactly middle -> logit 0. N=3: trials identical OOS ordering? Construct N=3 pure noise
random.seed(3)
M4=[[random.gauss(0,0.01) for _ in range(160)] for _ in range(3)]
c=o.cscv(M4,16); print("N=3 pbo(<0)",c["pbo"],"(<=0)",c["pbo_le_median"])
# remainder days: T=165 -> which dropped?
M5=[[0.0]*165 for _ in range(2)]
M5[0]=[random.gauss(0,.01) for _ in range(165)]; M5[1]=[random.gauss(0,.01) for _ in range(165)]
c=o.cscv(M5,16); print({k:c[k] for k in("block_days","days_used","days_dropped")})
# Is the last 5 days used? make last 5 days huge for trial0
M6=[row[:] for row in M5]
for d in range(160,165): M6[0][d]=100.0
print("same result if last days changed:", o.cscv(M5,16)["median_logit"]==o.cscv(M6,16)["median_logit"])
# first days
M7=[row[:] for row in M5]
for d in range(0,5): M7[0][d]=100.0
print("same if first days changed:", o.cscv(M5,16)["median_logit"]==o.cscv(M7,16)["median_logit"])
print("pbo_of blocks", o.pbo_of([[random.gauss(0,1) for _ in range(80)] for _ in range(3)])["blocks"], o.pbo_of([[random.gauss(0,1) for _ in range(79)] for _ in range(3)])["blocks"], o.pbo_of([[random.gauss(0,1) for _ in range(19)] for _ in range(3)]))

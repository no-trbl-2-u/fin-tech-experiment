import random, itertools, math
from engine import overfit as o
rng=random.Random(7)
# calibration on noise: PBO should be near 0.5 (N even so no median tie)
for N,T,S in ((10,320,8),(4,160,8)):
    ps=[]
    for _ in range(40):
        M=[[rng.gauss(0,0.01) for _ in range(T)] for _ in range(N)]
        ps.append(o.pbo_of(M)["pbo"])
    print(f"noise N={N} T={T}: mean PBO {sum(ps)/len(ps):.3f} (expect ~0.5)")
# one real edge: PBO should be ~0
M=[[rng.gauss(0,0.01) for _ in range(320)] for _ in range(9)]+[[rng.gauss(0.003,0.01) for _ in range(320)]]
print("one strong edge PBO (expect ~0):", o.pbo_of(M)["pbo"])
# brute-force independent reference for a small case
def ref(M,S):
    n,T=len(M),len(M[0]); L=T//S; off=T-L*S
    def sh(r):
        m=sum(r)/len(r); v=sum((x-m)**2 for x in r)/(len(r)-1); return m/math.sqrt(v)
    out=[]
    for ins in itertools.combinations(range(S),S//2):
        oos=[b for b in range(S) if b not in ins]
        pick=lambda row,bl:[x for b in bl for x in row[off+b*L:off+(b+1)*L]]
        si=[sh(pick(r,ins)) for r in M]; b=si.index(max(si))
        so=[sh(pick(r,oos)) for r in M]
        rank=sorted(so).index(so[b])+1
        w=rank/(n+1); out.append(math.log(w/(1-w)))
    return sum(1 for v in out if v<0)/len(out)
M=[[rng.gauss(0,0.01) for _ in range(83)] for _ in range(5)]
print("CSCV vs brute force:", o.cscv(M,8)["pbo"], ref(M,8))
# PBO blocks choice & short series
print("pbo_of T=19 ->", o.pbo_of([[0.01,-0.01]*9+[0.0]]*2))
print("pbo_of T=20 blocks ->", o.pbo_of([[rng.gauss(0,1) for _ in range(20)] for _ in range(3)])["blocks"])

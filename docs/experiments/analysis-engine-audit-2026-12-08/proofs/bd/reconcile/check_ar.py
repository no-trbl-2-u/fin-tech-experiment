import os as _os
_BD = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # the proofs/bd folder
"""Table 5 null cells differ (A: S0,K20,rho.99; B: S0.7,K5,rho.9). Run both cells, normal and AR(+0.1), through A's design code (identical to B's on identical curves, see check_iii.py)."""
import sys, numpy as np
sys.path.insert(0,(_BD + '/a'))
import lib as LA
BND=LA.load_bounds(); C=LA.C
PATHS=1000; T=1000
des=['B1|m=K','B2|H=504|m=K','B4|L=252|m=K','B5|tau=0.5|m=K','B5|tau=1.0|m=K','B8|B2 H=504|lag=5|m=K']
for cellname,(S,K,rho) in (('A cell S0 K20 rho.99',(0.0,20,0.99)),('B cell S0.7 K5 rho.9',(0.7,5,0.9))):
    for dist in ('normal','ar'):
        rng=np.random.default_rng(31001); rng2=np.random.default_rng(531001)
        acc={}; left=PATHS; batch=max(20,2000//(K+1))
        while left:
            Pn=min(batch,left)
            eq=LA.gen_paths(rng,rng2,Pn,K+1,T,T,[S]*(K+1),rho,dist,0.1)
            for lab,f in LA.run_designs(eq,BND).items():
                if lab in des: acc.setdefault(lab,[]).append(f.min(axis=1))
            left-=Pn
        print(cellname,dist,'  '.join(f"{d.split('|')[0]+d.split('|')[1][:9]}: {100*np.mean(np.concatenate(acc[d])<=1000):.1f}" for d in des),flush=True)

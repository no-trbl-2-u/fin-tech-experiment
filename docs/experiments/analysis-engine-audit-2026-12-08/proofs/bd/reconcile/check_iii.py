import os as _os
_BD = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # the proofs/bd folder
"""Near-cash (case iii): 2 near-cash definitions x 2 rule-in-force Sharpes, scored by both implementers' own design code on identical curves."""
import sys, numpy as np
sys.path.insert(0,(_BD + '/a')); sys.path.insert(1,(_BD + '/b'))
import lib as LA, bdlib as LB
C=LA.C; P,T=300,1000
BND=LA.load_bounds()
def curve(r): 
    e=np.concatenate([np.full((r.shape[0],1),2000.0),2000.0*np.cumprod(1+r,axis=1)],axis=1); return np.round(e,2)
rows=[]
for S in (0.0,0.7):
    rng=np.random.default_rng(777)
    e0=C.gen_equity(rng,P,1,T,[S],0.0)[:,0,:]
    for name,rc in (('A: mean 2e-5, sd 1e-6',2e-5+1e-6*rng.standard_normal((P,T-1))),('B: mean 1e-4, sd 2e-4',rng.normal(1e-4,2e-4,(P,T-1)))):
        eq=np.stack([e0,curve(rc)],1)
        fa=LA.run_designs(eq,BND)
        fb=LB.evaluate(eq,1)
        l5=float(np.mean((eq[:,1,250]/2000-1)>(eq[:,0,250]/2000-1)))
        out=[]
        for da,db in (('B0|N=K+1','B0|N=2'),('B1|m=K','B1|m=K'),('B2|H=504|m=K','B2|H=504|m=K'),('B4|L=252|m=K','B4|L=252|m=K'),('B5|tau=1.0|m=K','B5|lead=1.0|m=K'),('B9|p=0.95','B9|post>=0.95')):
            pa=float(np.mean(fa[da][:,0]<=1000)); pb=float(np.mean(fb[db][:,0]<=1000))
            out.append(f'{da}: A {pa:.2f} / B {pb:.2f}')
        print(f'rule in force S={S}; near-cash {name}; limb5 holds at 250: {l5:.2f}\n   '+'  '.join(out),flush=True)

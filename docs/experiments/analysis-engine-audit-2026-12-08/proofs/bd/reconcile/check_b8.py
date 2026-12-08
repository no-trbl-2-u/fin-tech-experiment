import os as _os
_BD = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # the proofs/bd folder
"""Cheap confirmation of the B8 cause: A divides the Newey-West sums by n-1, B by n. Run both implementers' statistic on the same synthetic curves."""
import sys, numpy as np, importlib.util
sys.path.insert(0,(_BD + '/a'))
sys.path.insert(1,(_BD + '/b'))
import lib as LA
import bdlib as LB
rng=np.random.default_rng(424242)
eq=LA.C.gen_equity(rng,60,2,700,[0.7,1.0],0.5)
sa=LA.stats(eq,nw_lags=(5,),win=0)
zb,_=LB.nw_z(eq,504,lag=5)
na=sa['n']            # returns counts for A's axis
za=sa['zNW5'][:,0,:]  # (P, len(n))
# B's axis: n = 59 .. H-1(=503 returns)? index i <-> n=i+59
nb=np.arange(zb.shape[2])+59
idx_a=[int(np.where(na==n)[0][0]) for n in nb]
za_al=za[:,idx_a]; zb0=zb[:,0,:]
ratio=zb0/za_al
for n in (59,100,200,400,503):
    j=n-59
    print(n,'median zB/zA',np.nanmedian(ratio[:,j]),'sqrt(n/(n-1))',np.sqrt(n/(n-1)),'sqrt((n)/(n-1)) variants max dev',np.nanmax(np.abs(ratio[:,j]-np.sqrt(n/(n-1)))))
print('max abs deviation of ratio from sqrt(n/(n-1)) over all n,paths:',np.nanmax(np.abs(ratio-np.sqrt(nb/(nb-1))[None,:])))

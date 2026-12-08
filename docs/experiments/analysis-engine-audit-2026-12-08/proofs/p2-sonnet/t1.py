from h import *
random.seed(1)
# n=0 and n=1
for n in (0,1,2):
    rets=[0.01]*n
    f=fwd(n,[(R1,True,rets)],rets)
    try:
        c=ls.score([],f)
        print(n,"luck fr",c["luck"]["forward_return"],"baseline",c["baselines"]["entries"],c["luck"]["sentence"][:60])
    except Exception as e: print(n,"EXC",type(e).__name__,e)
# main exit code on n=0
import json,tempfile,os
f=fwd(0,[(R1,True,[])],[])
d=tempfile.mkdtemp(); json.dump(f,open(d+"/f.json","w"))
try: print("main rc",ls.main(["--decisions",d+"/none","--forward",d+"/f.json","--out",d+"/o.json"]))
except Exception as e: print("main EXC",type(e).__name__,e)

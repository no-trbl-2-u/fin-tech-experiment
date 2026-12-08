import sys, json
from datetime import date
from pathlib import Path
sys.path.insert(0,"/home/user/fin-tech-experiment/scripts"); sys.path.insert(0,"/home/user/fin-tech-experiment")
import loop_generate as lg
exec(open(__import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)),"t_e2e.py")).read().split("# 1 determinism")[0])
t=box(); a=args(t,"2026-12-07"); a[a.index("--generated")+1]=str(t/"candidates.yaml")
before=(t/"candidates.yaml").read_text()
rc=lg.main(a); after=(t/"candidates.yaml").read_text()
print("rc",rc,"candidates file changed:",before!=after, "lines",len(before.splitlines()),"->",len(after.splitlines()))
# generated path == archive path
t=box(); a=args(t,"2026-12-07"); a[a.index("--archive")+1]=str(t/"generated.yaml")
rc=lg.main(a); print("archive==generated rc",rc,(t/"generated.yaml").exists())
# symlink alias to rules
t=box(); (t/"link.yaml").symlink_to(t/"rules.yaml"); a=args(t,"2026-12-07"); a[a.index("--generated")+1]=str(t/"link.yaml")
rc=lg.main(a); print("generated==rules rc",rc)

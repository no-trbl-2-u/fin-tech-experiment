import sys, os, tempfile
sys.path.insert(0, ".")
from scripts import forward_sim as fs
t = tempfile.mkdtemp()
open(t+"/r.yaml","w").write("symbol: QQQ\nstrategy: trend\nmonths: 10\nset_on: 2026-12-04\nreason: x\n")
open(t+"/c.yaml","w").write("- {symbol: QQQ, strategy: trend}\n- {symbol: QQQ, strategy: trend, months: 10}\n")
for c in fs.candidates(t+"/c.yaml", t+"/r.yaml"): print(c)

import sys, tempfile, os, shutil
from pathlib import Path
R="/home/user/fin-tech-experiment"
sys.path.insert(0,R)
from engine.ledger import Ledger
from engine import ledger_branch as lb
t=Path(tempfile.mkdtemp())
old=str(t/"old.jsonl"); L=Ledger(old)
for i in range(3): L.append("note",{"i":i})
shutil.copy(old,t/"new.jsonl"); shutil.copy(old+".head",str(t/"new.jsonl")+".head")
L2=Ledger(str(t/"new.jsonl"))
for i in range(2): L2.append("note",{"j":i})
os.remove(old+".head")
new=str(t/"new.jsonl")
print("A extension", lb.prepare_update(old,new), "exit", lb.main([old,new]))
# B: incoming is empty (run lost its ledger) while the branch has 3 records
e=t/"empty.jsonl"; e.write_bytes(b"")
print("B empty new:", lb.prepare_update(old,str(e)), "exit", lb.main([old,str(e)]))
# H: new has no .head; trailing tail cut by new? new = old only (equal) -> no new
# I: new ledger head record behind (head stale) still accepted? head older than file is allowed
open(new+".head","w").write(open(old.replace("old","old")+"","r").read()[:0])

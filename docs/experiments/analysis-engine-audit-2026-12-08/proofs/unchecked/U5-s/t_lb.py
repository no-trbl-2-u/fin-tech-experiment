import sys, tempfile, os
from pathlib import Path
R="/home/user/fin-tech-experiment"
sys.path.insert(0,R)
from engine.ledger import Ledger
from engine import ledger_branch as lb
t=Path(tempfile.mkdtemp())
def mk(name,n):
    L=Ledger(str(t/name))
    for i in range(n): L.append("note",{"i":i})
    return str(t/name)
old=mk("old.jsonl",3)
# remove head beside old to mimic the branch (only ledger.jsonl is pushed)
os.remove(old+".head")
new=mk("new.jsonl",5)
print("A extension", lb.prepare_update(old,new), lb.main([old,new]))
# empty new with non-empty old
e=t/"empty.jsonl"; e.write_bytes(b"")
print("B empty new vs old of 3:", lb.prepare_update(old,str(e)), "exit", lb.main([old,str(e)]))
# shorter valid new (truncated)
short=mk("short.jsonl",2)
print("C shorter new:", lb.prepare_update(old,short))
# old exists but zero bytes (remote truncated to empty): any new accepted
z=t/"zero.jsonl"; z.write_bytes(b"")
print("D old empty:", lb.prepare_update(str(z),new))
# old path missing
print("E old missing:", lb.prepare_update(str(t/"nope"),new))
# new = different chain same length as old+? reorder: swap lines of new
lines=open(new,"rb").read().splitlines(True)
sw=t/"swap.jsonl"; sw.write_bytes(b"".join([lines[1],lines[0]]+lines[2:])); 
print("F reorder:", lb.prepare_update(old,str(sw)))
# old w/o trailing newline, new = old+"\n"
ob=open(old,"rb").read().rstrip(b"\n"); p=t/"o2.jsonl"; p.write_bytes(ob); n2=t/"n2.jsonl"; n2.write_bytes(ob+b"\n")
print("G newline-only:", lb.prepare_update(str(p),str(n2)))
# CRLF new

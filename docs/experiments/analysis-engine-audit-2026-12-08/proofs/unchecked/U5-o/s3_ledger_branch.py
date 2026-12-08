import os, sys, tempfile, shutil
from engine.ledger import Ledger
from engine.ledger_branch import prepare_update
D = tempfile.mkdtemp(dir=os.path.dirname(os.path.abspath(__file__)))
old = f"{D}/old/ledger.jsonl"; new = f"{D}/new/ledger.jsonl"; os.makedirs(f"{D}/old"); os.makedirs(f"{D}/new")
L = Ledger(new)
for i in range(3): L.append("note", {"i": i})
shutil.copy(new, old)
for i in range(3, 5): L.append("note", {"i": i})
print("extension:", prepare_update(old, new))
print("equal:", prepare_update(old, old))
lines = open(new, "rb").read().splitlines(keepends=True)
def w(p, ls): open(p, "wb").write(b"".join(ls))
x = f"{D}/x.jsonl"
w(x, lines[:3] + [lines[4], lines[3]]); print("reorder appended:", prepare_update(old, x))
w(x, lines[:2] + lines[3:]); print("drop old line:", prepare_update(old, x))
w(x, lines[:2]); print("truncated new:", prepare_update(old, x))
print("no old (first run):", prepare_update(f"{D}/missing.jsonl", new))
w(x, lines[:5] + [lines[4]]); print("duplicate last:", prepare_update(old, x))
w(x, [l.replace(b"\n", b"\r\n") for l in lines]); print("crlf:", prepare_update(None, x))

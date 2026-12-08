import tempfile, os
from engine.ledger import Ledger
tmp = tempfile.mkdtemp(); p = tmp + "/l.jsonl"
a, b = Ledger(p), Ledger(p)
a.append("note", {"x": 1}); b.append("note", {"x": 2})
print("verify after two writers:", Ledger(p).verify(), "(expect (True,None))")
# partial last line (crash mid write)
p2 = tmp + "/m.jsonl"; l = Ledger(p2); l.append("note", {"x":1})
with open(p2, "a") as f: f.write('{"seq":2,"ts')
try: Ledger(p2).append("note", {"y":1}); print("append ok")
except Exception as e: print("append after torn line:", type(e).__name__)

import os, tempfile, shutil
from engine.safety import Safety, latch_path
from engine.tax import load_rate
from engine.stop import is_stopped
from tests.helpers import relaxed_limits
S = "/tmp/engine-audit-proofs/s2-opus/work"
shutil.rmtree(S, ignore_errors=True); os.makedirs(S)
class L(list):
    path = S + "/ledger.jsonl"
    def append(self, kind, payload): super().append({"kind": kind, "payload": payload})
led = L(); s = Safety(led, relaxed_limits(permanent_stop_usd=50))
for eq, exp in ((100, (False,False)), (84, (True,False)), (89, (True,False)), (91, (False,False)), (120,(False,False)), (93, (True, True))):
    o = s.observe(eq, max(0, 100-eq))
    print("safety eq", eq, "derisk/halt", (o["derisk"], o["halt_latched"]), "expected", exp, "peak", o.get("peak_equity"), "perm", o["permanent_stop_latched"])
# tax
def w(name, text):
    p = os.path.join(S, name); open(p, "w").write(text); return p
for t in ("short_term_tax_rate: 0.3\n", "short_term_tax_rate: 1" + "0"*400 + "\n", "short_term_tax_rate: .nan\n",
          "short_term_tax_rate: 30%\n", "- 1\n", "short_term_tax_rate: true\n", "short_term_tax_rate: 1.5\n"):
    try: print("tax", repr(t[:40]), load_rate(w("t.yaml", t)))
    except Exception as e: print("tax", repr(t[:40]), "RAISED", type(e).__name__, e)
try: print("tax dir", load_rate(S))
except Exception as e: print("tax dir RAISED", type(e).__name__)
open(os.path.join(S,"bin.yaml"),"wb").write(b"\xff\xfe\x00bad")
try: print("tax binary", load_rate(os.path.join(S,"bin.yaml")))
except Exception as e: print("tax binary RAISED", type(e).__name__)
# stop
p = os.path.join(S, "STOP")
print("stop absent", is_stopped(p), "(False)")
open(p,"w").close(); print("stop present", is_stopped(p), "(True)"); os.remove(p)
os.symlink(os.path.join(S, "nowhere"), p); print("stop dangling symlink present", is_stopped(p), "(fail closed: True)"); os.remove(p)
print("stop parent missing", is_stopped(os.path.join(S, "nodir", "STOP")), "(True)")
os.makedirs(p); print("stop is a directory", is_stopped(p), "(True)"); os.rmdir(p)
print("stop None", is_stopped(None), "stop empty", is_stopped(""))

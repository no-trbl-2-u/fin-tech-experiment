from h import *
import tempfile, json, os
from engine import loop_log
d=tempfile.mkdtemp()
def w(lines,end="\n"):
    p=d+"/dec.jsonl"; open(p,"w").write("\n".join(json.dumps(x) for x in lines)+end); return p
a=dec("2026-12-04","kept",R1,R1,10); b=dec("2026-12-05","kept",R1,R1,10)
for name,ls_ in [("dup",[a,a]),("ooo",[b,a]),("count down",[dec("2026-12-04","kept",R1,R1,10),dec("2026-12-05","kept",R1,R1,9)]),("ok",[a,b])]:
    try: print(name,len(loop_log.read(w(ls_))))
    except Exception as e: print(name,"rej",str(e)[:80])
# no trailing newline: read ok
print("no newline:",len(loop_log.read(w([a],end=""))))
# empty file
open(d+"/e","w").write(""); print("empty",loop_log.read(d+"/e"))
# decision attempt_count 0 rules_tried
f=fwd(25,[(R1,True,[0.001+0.0005*(i%3) for i in range(25)])],[0.0]*25)
c=ls.score([dec("2026-12-04","kept",R1,R1,0)],f)["luck"]; print("tried 0:",c["critical_value"],c["rules_tried"])

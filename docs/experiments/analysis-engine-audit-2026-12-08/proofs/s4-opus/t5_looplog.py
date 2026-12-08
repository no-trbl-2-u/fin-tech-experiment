import os, tempfile, threading
from datetime import date, datetime, timezone, timedelta
from engine import loop_log
D = tempfile.mkdtemp()
p = os.path.join(D, "decisions.jsonl")
R = {"symbol": "QQQ", "strategy": "buyhold", "vol_target": 0.15}
def dec(day, n): return {"date": day, "action": "kept", "rule_before": R, "rule_after": R, "reason": "x", "forward_days": 1, "attempt_count": n}
loop_log.append(p, dec("2026-12-05", 10))
orig = loop_log._load; bar = threading.Barrier(2)
def slow(path):
    r = orig(path); bar.wait(); return r
loop_log._load = slow
ts = [threading.Thread(target=loop_log.append, args=(p, dec("2026-12-06", 11 + i))) for i in range(2)]
[t.start() for t in ts]; [t.join() for t in ts]
loop_log._load = orig
print(open(p).read())
try:
    print(len(loop_log.read(p)))
except loop_log.LoopLogError as e:
    print("file now unreadable:", e)
# rewrite / out-of-order
q = os.path.join(D, "d2.jsonl")
loop_log.append(q, dec("2026-12-05", 10))
for bad in (dec("2026-12-04", 11), dec("2026-12-05", 11), dec("2026-12-06", 9)):
    try: loop_log.append(q, bad); print("accepted", bad["date"], bad["attempt_count"])
    except loop_log.LoopLogError as e: print("refused:", e)
# datetime date passed
try: loop_log.append(q, dec(datetime(2026,12,7,1,0,tzinfo=timezone.utc), 12)); print("datetime accepted")
except loop_log.LoopLogError as e: print("datetime refused:", e)

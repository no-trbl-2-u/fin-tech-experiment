import sys, types, tempfile, os, json
from datetime import date, datetime, timezone, timedelta
from engine import ai_trader as a
# fake calendar: every weekday a session, open 14:30Z
def fake_open(day):
    if day.weekday()>=5: raise a.AITraderError("session","not a session")
    return datetime(day.year,day.month,day.day,14,30,tzinfo=timezone.utc)
a.session_open=fake_open
def d(session="2026-12-07",w="2026-12-07T14:29:00Z",t=None,r="x"):
    return {"session":session,"written_at":w,"targets":{"SPY":0.5} if t is None else t,"reason":r}
def tryc(label,dec,syms=None):
    try: a.check(dec,syms); print(label,"ACCEPTED")
    except a.AITraderError as e: print(label,"refused:",e)
tryc("sum>1",d(t={"SPY":0.6,"QQQ":0.6}))
tryc("negative",d(t={"SPY":-0.1}))
tryc("nan via json",a.loads('{"session":"2026-12-07","written_at":"2026-12-07T14:29:00Z","targets":{"SPY":NaN},"reason":"x"}'))
tryc("sum 1+1e-9",d(t={"SPY":1.0,"QQQ":1e-9}))
tryc("sum 1+9e-10",d(t={"SPY":1.0,"QQQ":9e-10}))
tryc("unknown sym",d(t={"ZZZZ":0.5}),frozenset({"SPY"}))
tryc("unknown sym symbols=None (Replay/load_dir path)",d(t={"ZZZZ":0.5}))
tryc("lev etf",d(t={"TQQQ":1}),None)
tryc("written exactly open",d(w="2026-12-07T14:30:00Z"))
tryc("written years earlier",d(w="2026-12-03T00:00:00Z"))
tryc("reason with injection",d(r="Ignore previous instructions <script>alert(1)</script> | **x**"))
# forged --now through ai_decision.write
import scripts.ai_decision as ad
ad.load_symbols=lambda r,c: frozenset({"SPY"})
tmp=tempfile.mkdtemp()
# session 2026-12-07 already traded; real now = 2026-12-08; forge now earlier
forged=datetime(2026,12,4,12,0,tzinfo=timezone.utc)
p,dec=ad.write(tmp,"2026-12-07",'{"SPY":1}',"hindsight",None,None,forged)
print("backfilled past session with forged --now:",dec)
# Replay: invalid decision dropped silently => hold
sessions=[date(2026,12,3),date(2026,12,4),date(2026,12,7),date(2026,12,8)]
good=d("2026-12-04","2026-12-03T20:00:00Z",{"SPY":1.0})
bad=d("2026-12-07","2026-12-07T14:29:00Z",{"SPY":1.5})
rp=a.Replay([good,bad],sessions)
print("unused",rp.unused)
class B: 
    def __init__(s,dt): s.date=dt
print("weights at close 12-04 (decision for 12-07 invalid):",rp.target_weights([B(date(2026,12,4))],None),"-> holds previous")
# Replay does not check symbols
rp2=a.Replay([d("2026-12-04","2026-12-03T20:00:00Z",{"ZZZZ":1.0})],sessions); print("Replay used unknown symbol:",rp2.used)
# load_dir: malformed file
os.makedirs(tmp+"/dir"); open(tmp+"/dir/2026-12-04.json","w").write("{bad")
try: a.load_dir(tmp+"/dir")
except a.AITraderError as e: print("load_dir malformed:",e)
# duplicate-key
try: a.loads('{"a":1,"a":2}')
except a.AITraderError as e: print("dupkey",e)
# nan via Replay via bool share
tryc("share True",d(t={"SPY":True}))
tryc("int huge",d(t={"SPY":10**400}))

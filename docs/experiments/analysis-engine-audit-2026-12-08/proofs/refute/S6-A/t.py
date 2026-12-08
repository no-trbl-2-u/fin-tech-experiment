import sys, tempfile, json, os
from datetime import date, datetime, timezone, timedelta
sys.path.insert(0,"/home/user/fin-tech-experiment"); sys.path.insert(0,"/home/user/fin-tech-experiment/scripts")
from engine import ai_trader
# fake XNYS: weekdays open 14:30Z (EST), no holidays
def fake_open(day):
    if day.weekday()>=5: raise ai_trader.AITraderError("session", f"{day} is not an XNYS session")
    return datetime(day.year,day.month,day.day,14,30,tzinfo=timezone.utc)
ai_trader.session_open = fake_open
import ai_decision
d=tempfile.mkdtemp()
rules=os.path.join(d,"r.yaml"); open(rules,"w").write(open("/home/user/fin-tech-experiment/config/paper_rules.yaml").read())
cands=os.path.join(d,"c.yaml"); open(cands,"w").write(open("/home/user/fin-tech-experiment/config/candidates.yaml").read())
ai=os.path.join(d,"ai")
# session Dec 8 2026 (Tue) has closed; today real clock is later. Backdate with --now.
for sess,now in [("2026-12-07",None),("2026-12-07","2026-12-07T14:29:00Z"),("2026-12-04","2026-12-04T10:00:00Z")]:
    argv=["--dir",ai,"--session",sess,"--targets",'{"SPY":1.0}',"--reason","hindsight","--rules",rules,"--candidates",cands]
    if now: argv+=["--now",now]
    print(sess,now,"exit",ai_decision.main(argv))
print(os.listdir(ai))
print(len(ai_trader.load_dir(ai)),"loaded:", open(os.path.join(ai,"2026-12-04.json")).read())

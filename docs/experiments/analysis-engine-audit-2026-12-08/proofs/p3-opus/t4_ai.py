import sys, tempfile, json, io, contextlib
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
from harness import *
from engine import ai_trader
import ai_decision
# exchange_calendars is not installed here: stub the open as 14:30 UTC (EST) on weekdays.
def fake_open(day):
    if day.weekday() >= 5: raise ai_trader.AITraderError("session", f"{day} is not an XNYS session")
    return datetime(day.year, day.month, day.day, 14, 30, tzinfo=timezone.utc)
ai_trader.session_open = fake_open
ai_decision.ai_trader.session_open = fake_open

# (1) --now lets a file be written for a session that already opened, with a written_at before the open
d = tempfile.mkdtemp(dir="/tmp/engine-audit-proofs/p3-opus/work")
real_now = datetime(2026,12,8,20,0,tzinfo=timezone.utc)      # after the 12-08 open and close
ai_decision._utcnow = lambda: real_now
args = ["--dir", d, "--session", "2026-12-08", "--targets", '{"QQQ": 1.0}', "--reason", "x",
        "--rules", "config/paper_rules.yaml",
        "--candidates", "config/candidates.yaml"]
print("without --now exit", ai_decision.main(args))
rc = ai_decision.main(args + ["--now", "2026-12-08T14:29:00Z"])
print("with --now (clock is 20:00Z, after the open) exit", rc, open(f"{d}/2026-12-08.json").read().replace("\n"," "))
print("load_dir accepts it:", [x["session"] for x in ai_trader.load_dir(d)])

# (2) a decision naming a symbol that is no longer fetched drops the whole AI track
days = weekdays(date(2025,1,2), date(2026,12,8))
bars = tempfile.mkdtemp(dir="/tmp/engine-audit-proofs/p3-opus/work"); write(bars, "SPY", days); write(bars, "QQQ", days)
ad = tempfile.mkdtemp(dir="/tmp/engine-audit-proofs/p3-opus/work")
for s, t in (("2026-12-04", {"QQQ":1.0}), ("2026-12-07", {"DIA":0.5, "QQQ":0.5}), ("2026-12-08", {"QQQ":1.0})):
    Path(ad, f"{s}.json").write_text(json.dumps({"session": s, "written_at": s+"T12:00:00Z", "targets": t, "reason": "r"}))
res = fs.simulate([({"symbol":"QQQ","strategy":"buyhold"}, True)], bars, LIMITS, COSTS, now=now_after(date(2026,12,8)), ai_dir=ad)
print("AI entry present:", any(r.get("kind")=="ai_trader" for r in res["results"]), "| note:", res["ai_trader_note"])

import sys, tempfile, os, json, io, contextlib
from datetime import date, datetime, timezone, timedelta
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
import mk
from engine import ai_trader
# fake XNYS: Mon-Fri sessions, open 14:30Z
def fake_open(day):
    if day.weekday() >= 5:
        raise ai_trader.AITraderError("session", f"{day} is not an XNYS session")
    return datetime(day.year, day.month, day.day, 14, 30, tzinfo=timezone.utc)
ai_trader.session_open = fake_open
from scripts import ai_decision as ad, forward_sim as fs
from engine.governor import load_limits
from engine.broker import load_costs
limits = load_limits("config/limits.yaml"); costs = load_costs("config/costs.yaml")

tmp = tempfile.mkdtemp()
rules = os.path.join(tmp, "r.yaml"); cands = os.path.join(tmp, "c.yaml")
open(rules, "w").write("symbol: QQQ\nstrategy: buyhold\nset_on: 2026-12-04\nreason: x\n")
open(cands, "w").write("- {symbol: SPY, strategy: buyhold}\n")
dd = os.path.join(tmp, "ai")
def cli(*a):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = ad.main(list(a))
    return rc, out.getvalue().strip(), err.getvalue().strip()
base = ["--dir", dd, "--rules", rules, "--candidates", cands, "--reason", "r"]
# normal
print(cli(*base, "--session", "2026-12-09", "--targets", '{"SPY":1}', "--now", "2026-12-08T22:00:00Z")[:1])
# twice
print("twice:", cli(*base, "--session", "2026-12-09", "--targets", '{"QQQ":1}', "--now", "2026-12-08T22:01:00Z")[0])
# late (real clock): session already opened
print("late real clock:", cli(*base, "--session", "2026-12-07", "--targets", '{"QQQ":1}')[:1])
# late but backdated with --now
rc = cli(*base, "--session", "2026-12-07", "--targets", '{"QQQ":1}', "--now", "2026-12-07T09:00:00Z")
print("late with --now backdate:", rc[0], rc[1][:90])
print(open(os.path.join(dd, "2026-12-07.json")).read())
# written long before: session far ahead
print("far future session:", cli(*base, "--session", "2026-12-31", "--targets", '{"QQQ":1}')[:2])
# written_at far in the past via --now (before the previous session's data exists)
print("--now year 2026-01-01 for session 12-10:", cli(*base, "--session", "2026-12-10", "--targets", '{"QQQ":1}', "--now", "2026-01-01T00:00:00Z")[0])
# --now in the future after open refused
print("--now after open:", cli(*base, "--session", "2026-12-11", "--targets", '{"QQQ":1}', "--now", "2026-12-11T15:00:00Z")[:1])
# non-session day (Saturday)
print("saturday:", cli(*base, "--session", "2026-12-12", "--targets", '{"QQQ":1}', "--now", "2026-12-10T00:00:00Z")[:1])
# half-written file => whole log refused
open(os.path.join(dd, "2026-12-10.json"), "w").write('{"session": "2026-12-10", "writ')
try:
    ai_trader.load_dir(dd)
except Exception as e:
    print("half-written file -> load_dir raises:", e)
print("rerun same session with half-written:", cli(*base, "--session", "2026-12-10", "--targets", '{"QQQ":1}', "--now", "2026-12-09T20:00:00Z")[:2])

# replay vs buyhold equality, using the good files only
os.remove(os.path.join(dd, "2026-12-10.json"))
d = tempfile.mkdtemp()
for s, b in (("SPY",100),("QQQ",300)):
    mk.write(d, s, mk.series(date(2025,1,1), date(2026,12,10), mk.wave(b)))
# decision for 12-04 SPY 1.0
dd2 = os.path.join(tmp, "ai2"); os.makedirs(dd2)
json.dump({"session":"2026-12-04","written_at":"2026-12-03T22:00:00Z","targets":{"SPY":1.0},"reason":"r"}, open(os.path.join(dd2,"2026-12-04.json"),"w"))
res = fs.simulate([({"symbol":"SPY","strategy":"buyhold"}, True)], d, limits, costs, now=datetime(2026,12,20,tzinfo=timezone.utc), ai_dir=dd2)
ai = [r for r in res["results"] if r.get("kind")=="ai_trader"]
print("AI entry scored:", bool(ai), "note:", res["ai_trader_note"])
print("AI curve == SPY hold curve:", ai and ai[0]["curve"] == res["results"][0]["curve"])
# a symbol not fetched (removed from candidates since): QQQ named by a decision, bars file absent
d3 = tempfile.mkdtemp(); mk.write(d3, "SPY", mk.series(date(2025,1,1), date(2026,12,10), mk.wave(100)))
dd3 = os.path.join(tmp, "ai3"); os.makedirs(dd3)
json.dump({"session":"2026-12-04","written_at":"2026-12-03T22:00:00Z","targets":{"QQQ":1.0},"reason":"r"}, open(os.path.join(dd3,"2026-12-04.json"),"w"))
res = fs.simulate([({"symbol":"SPY","strategy":"buyhold"}, True)], d3, limits, costs, now=datetime(2026,12,20,tzinfo=timezone.utc), ai_dir=dd3)
print("QQQ bars not fetched ->", [r.get("kind") for r in res["results"]], res["ai_trader_note"])
# one late file anywhere kills the whole log
dd4 = os.path.join(tmp, "ai4"); os.makedirs(dd4)
json.dump({"session":"2026-12-04","written_at":"2026-12-03T22:00:00Z","targets":{"SPY":1.0},"reason":"r"}, open(os.path.join(dd4,"2026-12-04.json"),"w"))
json.dump({"session":"2026-12-07","written_at":"2026-12-07T15:00:00Z","targets":{"SPY":1.0},"reason":"r"}, open(os.path.join(dd4,"2026-12-07.json"),"w"))
res = fs.simulate([({"symbol":"SPY","strategy":"buyhold"}, True)], d, limits, costs, now=datetime(2026,12,20,tzinfo=timezone.utc), ai_dir=dd4)
print("one late file ->", [r.get("kind") for r in res["results"]], res["ai_trader_note"])

import sys, tempfile, json
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
from harness import *
from engine import ai_trader
import ai_decision
def fake_open(day):
    if day.weekday() >= 5: raise ai_trader.AITraderError("session", "not a session")
    return datetime(day.year, day.month, day.day, 14, 30, tzinfo=timezone.utc)
ai_trader.session_open = ai_decision.ai_trader.session_open = fake_open
ai_decision._utcnow = lambda: datetime(2026,12,8,22,40,tzinfo=timezone.utc)   # Tue evening; next session Wed 12-09
base = ["--targets", '{"QQQ": 1.0}', "--reason", "x", "--rules", "config/paper_rules.yaml",
        "--candidates", "config/candidates.yaml"]
d = tempfile.mkdtemp(dir="/tmp/engine-audit-proofs/p3-opus/work")
print("session two weeks ahead, exit", ai_decision.main(["--dir", d, "--session", "2026-12-22"] + base))
# half-written file (process killed after the exclusive create, before the write finished)
Path(d, "2026-12-09.json").write_text('{"session": "2026-12-09", "writt')
print("rerun for 12-09, exit", ai_decision.main(["--dir", d, "--session", "2026-12-09"] + base))
try:
    ai_trader.load_dir(d); print("load_dir ok")
except ai_trader.AITraderError as e:
    print("load_dir refuses the whole folder:", e)

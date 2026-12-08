import sys, json, tempfile
from datetime import date
from pathlib import Path
sys.path.insert(0,"/home/user/fin-tech-experiment/scripts"); sys.path.insert(0,"/home/user/fin-tech-experiment")
import loop_generate as lg
exec(open(__import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)),"t_e2e.py")).read().split("# 1 determinism")[0])
t=box(); write_csv(t/"qqq.csv",start=date(2024,9,2),seed=0.0015)   # QQQ file starts late
rc=lg.main(args(t,"2026-12-07"))
for l in (t/"log"/"generated.jsonl").read_text().splitlines():
    d=json.loads(l); print(d["key"],d["window"],round(d["sharpe"],2))
for l in (t/"log"/"trials.jsonl").read_text().splitlines():
    d=json.loads(l); print("T",d["key"],d["window"])

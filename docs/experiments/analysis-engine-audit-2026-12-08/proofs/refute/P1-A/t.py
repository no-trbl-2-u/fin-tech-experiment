import sys, tempfile, pathlib
sys.path.insert(0,"/home/user/fin-tech-experiment/scripts")
import loop_decision as ld
b=pathlib.Path(tempfile.mkdtemp())
HOLD="symbol: QQQ\nstrategy: buyhold\nvol_target: 0.15\nset_on: 2026-12-04\nset_by: claude\nreason: \"start\"\n"
WK="symbol: QQQ\nstrategy: trend_weekly\nweeks: 26\nset_on: 2026-12-07\nset_by: claude\nreason: \"x\"\n"
(b/"hold.yaml").write_text(HOLD);(b/"wk.yaml").write_text(WK)
def run(after):
    return ld.main(["--log",str(b/"d.jsonl"),"--date","2026-12-07","--before",str(b/"hold.yaml"),"--after",str(b/after),"--reason","r","--forward-days","3","--new-rules-tried","0","--first-count","154"])
print("run1 kept, exit",run("hold.yaml"))
print("run2 change attempted same day, exit",run("wk.yaml"))
print("lines:",len((b/"d.jsonl").read_text().splitlines()))
# control: next day same change -> bar must refuse
def run3(): return ld.main(["--log",str(b/"d.jsonl"),"--date","2026-12-08","--before",str(b/"hold.yaml"),"--after",str(b/"wk.yaml"),"--reason","r","--forward-days","3","--new-rules-tried","0"])
print("next day, exit",run3())

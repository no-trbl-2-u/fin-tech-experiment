import sys, os, tempfile, yaml
sys.path.insert(0, "tests")   # run from the repo root
from datetime import date
from synth import weekdays, write_csv
from helpers import COSTS_PATH, relaxed_limits
from engine import grid
t = tempfile.mkdtemp(prefix="rvb-")
dates = weekdays(date(2018,1,2), 2200)   # to ~ 2026-09
print("last synth date", dates[-1])
closes=[100+(i%200)*0.3+i*0.02 for i in range(len(dates))]
from pathlib import Path; write_csv(Path(t)/"spy.csv", dates, closes)
lim=relaxed_limits(); lim.pop("daily_loss_stop_usd"); lim["daily_loss_stop_pct"]=50
open(os.path.join(t,"limits.yaml"),"w").write(yaml.safe_dump(lim))
for end in ("2026-12-02","2026-12-05","2030-01-01"):
    spec=grid.load_spec({"symbols":["SPY"],"csv":os.path.join(t,"spy.csv"),"window":{"start":"2018-01-02","end":end},
      "strategies":[{"name":"buyhold"}],"limits":os.path.join(t,"limits.yaml"),"costs":COSTS_PATH})
    # which dates exist around the cutoff
    ds=[d for d in dates if date(2024,11,25)<=d<=date(2024,12,5)]
    print(end,"bars near cutoff",[str(d) for d in ds])
    print("  tuning_end_for ->", grid.tuning_end_for(spec, dates))
# full run: check last curve date and meta
spec=grid.load_spec({"symbols":["SPY"],"csv":os.path.join(t,"spy.csv"),"window":{"start":"2018-01-02","end":"2026-12-02"},
      "strategies":[{"name":"buyhold"}],"limits":os.path.join(t,"limits.yaml"),"costs":COSTS_PATH,"loss_bootstrap":{"n":5}})
r=grid.run_grid(spec)
print("end", r["results"][0]["metrics"]["end"], r["meta"]["tuning_end"], r["meta"]["holdout_starts_after"])
# duplicates -> attempt_count
spec=grid.load_spec({"symbols":["SPY"],"csv":os.path.join(t,"spy.csv"),"window":{"start":"2018-01-02","end":"2026-12-02"},
      "strategies":[{"name":"buyhold"},{"name":"buyhold"},{"name":"trend","months":[6,6]}],"limits":os.path.join(t,"limits.yaml"),"costs":COSTS_PATH})
print("dup specs combos:", len(grid.expand(spec)))

from engine import trials
spec=grid.load_spec({"symbols":["SPY"],"csv":os.path.join(t,"spy.csv"),"window":{"start":"2018-01-02","end":"2026-12-02"},
      "strategies":[{"name":"buyhold"},{"name":"buyhold"}],"limits":os.path.join(t,"limits.yaml"),"costs":COSTS_PATH,"loss_bootstrap":{"n":5}})
r=grid.run_grid(spec)
print("grid with buyhold listed twice: attempt_count", r["meta"]["attempt_count"], "grid_size", r["meta"]["grid_size"],
      "| results", len(r["results"]), "| identical total_return:", r["results"][0]["metrics"]["total_return"]==r["results"][1]["metrics"]["total_return"],
      "| registry lines after dedupe:", len(trials.new_lines([], trials.from_grid(r))))

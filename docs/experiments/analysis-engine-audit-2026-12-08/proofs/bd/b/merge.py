import json, glob
recs = []
for f in sorted(glob.glob("stage_*.json")):
    if f in ("stage_floor.json",): continue
    r = json.load(open(f)); recs += r if isinstance(r, list) else []
fl = json.load(open("stage_floor.json"))
json.dump(dict(records=recs, floor=fl, checks=json.load(open("checks.json")), repro=json.load(open("repro_check.json")), size=json.load(open("size_check.json")), size_statistic_level=json.load(open("size_check2.json"))), open("results.json", "w"))
print(len(recs), "records")

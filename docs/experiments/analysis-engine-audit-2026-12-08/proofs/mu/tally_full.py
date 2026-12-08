"""Tally of the full mutation run (section MU, full run). Run from the repo root:
python3 docs/experiments/analysis-engine-audit-2026-12-08/proofs/mu/tally_full.py

Reads full_run.tsv (all 3,203 points), survivors.json and classify.py (the 202 survivors of the
sample) and classify_full.tsv (the other 502 survivors). Prints the per-module table and the
severity counts. Reads files only; runs no mutant."""
import collections, csv, json, pathlib, re

HERE = pathlib.Path(__file__).parent
mods = collections.OrderedDict()
for x in csv.DictReader(open(HERE / "full_run.tsv"), delimiter="\t", quoting=csv.QUOTE_NONE):
    d = mods.setdefault(x["module"], dict(points=0, killed=0, survived=0, a=0, b=0))
    d["points"] += 1
    d["killed" if x["result"] == "killed" else "survived"] += 1

table = (HERE / "classify.py").read_text().split('"""')[1]
sev_old = collections.defaultdict(list)
for line in table.strip().splitlines():
    m = re.match(r"(\S+) (\d+) (\S+) \| ([ab]) (\d) \|", line)
    if m:
        sev_old[(m[1], m[2], m[3])].append((m[4], int(m[5])))

sev = collections.Counter()
for x in json.load(open(HERE / "survivors.json"))["survivors"]:
    mods[x["module"]][x["class"]] += 1
    if x["class"] == "b":
        seen = sev_old.get((x["module"].split("/")[-1][:-3], str(x["line"]), x["kind"]))
        sev[next((s for c, s in seen if c == "b"), 2) if seen else 2] += 1  # unlisted: b2, as classify.py says
new = 0
for x in csv.DictReader(open(HERE / "classify_full.tsv"), delimiter="\t", quoting=csv.QUOTE_NONE):
    mods[x["module"]][x["class"]] += 1
    new += 1
    if x["class"] == "b":
        sev[int(x["sev"])] += 1

tot = dict(points=0, killed=0, survived=0, a=0, b=0)
print("| Module | Points | Killed | Survived | Kill % | Harmless | Real gaps |")
print("|---|---|---|---|---|---|---|")
for m, d in mods.items():
    assert d["a"] + d["b"] == d["survived"], (m, d)
    for k in tot:
        tot[k] += d[k]
    print(f"| `{m}` | {d['points']:,} | {d['killed']:,} | {d['survived']} | {round(100 * d['killed'] / d['points'])} | {d['a']} | {d['b']} |")
print(f"| Total | {tot['points']:,} | {tot['killed']:,} | {tot['survived']} | {round(100 * tot['killed'] / tot['points'])} | {tot['a']} | {tot['b']} |")
print("real gaps by severity:", dict(sorted(sev.items())), "| survivors read after the sample:", new)

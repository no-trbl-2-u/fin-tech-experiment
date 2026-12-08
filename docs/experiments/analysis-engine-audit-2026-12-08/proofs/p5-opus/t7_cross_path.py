import shutil
from pathlib import Path
from engine import trials
S = Path("/tmp/engine-audit-proofs/p5-opus/t2"); R = S / "res"; R.mkdir(exist_ok=True)
for n in ("g1", "g3"): shutil.copy(S / f"{n}.json", R / f"grid-{n}.json")
reg = str(S / "trials.jsonl")
print("before", trials.counts(trials.read(reg))["n"], "added from stored files:", len(trials.append(reg, trials.from_results_dir(str(R)))))

import os, subprocess, tempfile, hashlib
from pathlib import Path
from engine import provenance
D = Path(tempfile.mkdtemp())
for d in ("engine", "scripts", "config"): (D / d).mkdir()
(D / "engine" / "a.py").write_text("x=1\n"); (D / "config" / "costs.yaml").write_text("a: 1\n")
g = lambda *a: subprocess.run(["git", "-c", "user.email=a@b", "-c", "user.name=a", *a], cwd=D, capture_output=True)
g("init", "-q"); g("add", "."); g("commit", "-qm", "i")
provenance.ROOT = D
print("clean:", provenance.engine_dirty())
(D / "engine" / "new.py").write_text("y=2\n"); print("untracked engine file:", provenance.engine_dirty()); os.remove(D / "engine" / "new.py")
(D / "config" / "costs.yaml").write_text("a: 2\n"); print("config/costs.yaml changed:", provenance.engine_dirty())
csv = D / "x.csv"; csv.write_text("date\n"); lim = D / "config" / "costs.yaml"
p = provenance.pins([str(csv), csv, "./" + os.path.relpath(csv)], lim)
print("data_sha256 keys:", list(p["data_sha256"]), "commit:", p["engine_commit"][:8])

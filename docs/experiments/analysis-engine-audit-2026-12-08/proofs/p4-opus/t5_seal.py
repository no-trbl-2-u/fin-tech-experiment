"""Seal: half-applied run and re-run; made-up CSV rows only."""
import builtins
import os
import sys
import tempfile

sys.path.insert(0, ".")
sys.path.insert(0, "scripts")
import seal_holdout  # noqa: E402
from engine import holdout  # noqa: E402

d = tempfile.mkdtemp(dir="/tmp/engine-audit-proofs/p4-opus")
os.makedirs(f"{d}/data/verified")
csv = f"{d}/data/verified/zzz_daily.csv"
rows = ["date,open,high,low,close,volume", "2024-12-02,1,1,1,1,1", "2024-12-03,2,2,2,2,2", "2025-01-02,3,3,3,3,3"]
open(csv, "w").write("\n".join(rows) + "\n")
sealed = f"{d}/data/sealed/holdout.csv"

# 1) crash after the sealed append, before the tuning CSV is rewritten
real_open = builtins.open


def failing_open(p, mode="r", *a, **k):
    if str(p) == csv and "w" in mode:
        raise OSError("disk full (simulated)")
    return real_open(p, mode, *a, **k)


builtins.open = failing_open
try:
    seal_holdout.seal([csv], sealed, root=d)
except OSError as e:
    print("run 1 failed:", e)
builtins.open = real_open
print("after crash: tuning rows", len(open(csv).read().splitlines()) - 1, "| sealed rows",
      len(open(sealed).read().splitlines()) - 1)
n = seal_holdout.seal([csv], sealed, root=d)
print("re-run reports", n, "| sealed file now:", open(sealed).read().splitlines())

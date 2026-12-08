import sys, os, tempfile
sys.path.insert(0,"scripts"); sys.path.insert(0,".")
import alerts, yaml
d=tempfile.mkdtemp(dir="/tmp/engine-audit-proofs/p4-sonnet/work")
print("run succeeded, artifact download failed (no ledger):", alerts.main(["--ledger",d+"/incoming/ledger.jsonl","--baseline",d+"/incoming/remote-ledger.jsonl","--stop-path","/nonexistent-ok","--title-out",d+"/t","--body-out",d+"/b"]))
w=yaml.safe_load(open(".github/workflows/paper-run.yml"))
for j,v in w["jobs"].items(): print(j,"needs=",v.get("needs"),"if=",v.get("if"))

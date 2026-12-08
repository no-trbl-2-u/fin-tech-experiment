import subprocess, tempfile, os, sys, json
R="/home/user/fin-tech-experiment"
env=dict(os.environ,PYTHONDONTWRITEBYTECODE="1",PYTHONPATH=R)
d=tempfile.mkdtemp()
def w(n,t): open(f"{d}/{n}","w").write(t)
rule=lambda s,sym="QQQ",extra="": f"symbol: {sym}\nstrategy: {s}\n{extra}"
w("A.yaml",rule("buyhold",extra="vol_target: 0.15\n"))
w("B.yaml",rule("buyhold","SPY"))
w("fwd.json",json.dumps({"days":3,"benchmark_curve":[["2026-12-03",1],["2026-12-04",1.01],["2026-12-07",1.02]],"results":[],"shadow":None}))
def run(date,before,after,extra=()):
    p=subprocess.run([sys.executable,f"{R}/scripts/loop_decision.py","--log",f"{d}/log.jsonl","--date",date,"--before",f"{d}/{before}","--after",f"{d}/{after}","--reason","x","--forward",f"{d}/fwd.json","--new-rules-tried","0","--first-count","154",*extra],env=env,capture_output=True,text=True)
    print(date,before,after,"exit",p.returncode,(p.stdout+p.stderr).strip()[:300])
run("2026-12-04","A.yaml","A.yaml")          # kept, day 1
run("2026-12-07","A.yaml","B.yaml")          # change refused
print("log lines:",sum(1 for _ in open(f"{d}/log.jsonl")))
# agent forgets restore: pc/paper_rules.yaml = B pushed; next day before.yaml copied = B
run("2026-12-08","B.yaml","B.yaml")          # next day
for l in open(f"{d}/log.jsonl"): j=json.loads(l); print(j["date"],j["action"],j["rule_before"],j["rule_after"])

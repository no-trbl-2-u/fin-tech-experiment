import sys; sys.path.insert(0,"scripts")
import loop_fence as F
C=F.Change
def refused(paths, st="M"):
    try:
        return bool(F.problems([C(st,tuple(paths))]))
    except F.BadInput as e: return "BAD:"+str(e)[:40]
cases={
 "config/limits.yaml":True,"Config\\Limits.YAML":True,"./config//limits.yaml":True,"config/x/../limits.yaml":True,
 "config/limits.yaml ":True,"config/limits.yaml.":True,"config/lim​its.yaml":True,
 "docs/adr/0099-new.md":True,"docs/ADR/sub/deep/x.md":True,"docs/adr":True,"docs":True,"config":True,".github":True,".github/workflows":True,
 ".github/workflows/daily-sim.yml":True,".github/workflows/Tests.yml":True,".claude/settings.json":True,"CHARTER.md":True,"charter.md":True,
 ".claude/settings.local.json":False,".claude/skills/daily-loop/SKILL.md":False,"scripts/loop_decision.py":False,"engine/governor.py":False,
 "config/costs.yaml":False,"docs/specs/loop-fence.md":False,"docs/adr-notes.md":False,".github/workflows/march.yml":False,
 "config/limits.yaml.example":False,"x/config/limits.yaml":False,
 "config/limitsé.yaml":False, "docs/adr /x":False,
 # NFD vs NFC irrelevant. Windows ADS:
 "config/limits.yaml::$DATA":None,"config/limits.yaml:s":None,"CONFIG~1/LIMITS~1.YAM":None,
}
for p,exp in cases.items():
    r=refused([p]); flag="" if exp is None else ("OK" if r==exp else "MISMATCH")
    print(f"{flag:9}{r!s:10}{p!r}")
print("rename out:", refused(["config/limits.yaml","tmp/x"],"R100"), "rename in:", refused(["tmp/x","config/limits.yaml"],"R090"), "copy:", refused(["config/paper_rules.yaml","a"],"C75"))
print("type change:", refused(["config/paper_rules.yaml"],"T"))
for b in ["paper-ledger","origin/paper-ledger","refs/heads/paper-config","Paper-Config","daily-sim/","nexus/paper-ledger","paper-ledger-notes","HEAD:paper-config","paper-config@{1}","refs/remotes/origin/daily-sim"]:
    print("branch",b, F.protected_branch(b))
print("rev_name", F._rev_name("origin/paper-config~2"), F._rev_name("refs/heads/daily-sim^{commit}"), F._rev_name("HEAD:paper-config"))
# stdin
import io
for txt in ["M\tconfig/limits.yaml\n","M\tdocs/readme.md\n","", 'M\t"caf\\303\\251.md"\n', "M\tconfig/limits.yaml\r\n", "﻿M\tCHARTER.md\n"]:
    try: print(repr(txt)[:40], F.main(["--stdin"], stdin=io.StringIO(txt)))
    except SystemExit as e: print("exit",e)

from common import *
fd=fwd(70)
ev=LD.evidence([], RULES[0], RULES[1], fd, counted())
for k,v in ev["limbs"].items(): print(k, v["ok"], v["value"], (v["note"] or "")[:70])
print("PASSED", ev["passed"])
# fragile null
fd2=fwd(70, fragile_val=None); 
for r in fd2["results"]: pass
fd2["results"][1]["fragile"]=None
ev=LD.evidence([], RULES[0], RULES[1], fd2, counted())
print("fragile=None limb:", ev["limbs"]["not_fragile"])
fd3=fwd(70); fd3["results"][1]["fragile"]=True
print("fragile=True limb ok:", LD.evidence([], RULES[0], RULES[1], fd3, counted())["limbs"]["not_fragile"]["ok"])
# 60 dates
fd4=fwd(60)
ev=LD.evidence([], RULES[0], RULES[1], fd4, counted())
print("60 dates challenger_sessions:", ev["limbs"]["challenger_sessions"], "returns", 59)
fd5=fwd(59)
print("59 dates:", LD.evidence([], RULES[0], RULES[1], fd5, counted())["limbs"]["challenger_sessions"]["ok"])

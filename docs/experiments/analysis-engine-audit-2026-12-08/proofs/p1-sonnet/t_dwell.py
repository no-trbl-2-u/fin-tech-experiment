from common import *
fd=fwd(70); days=[d for d,_ in fd["benchmark_curve"]]
def line(date,act="changed"): return {"date":date,"action":act}
for k in (-19,-20,-21,-22):
    ex=[line(days[k])]
    ev=LD.evidence(ex,RULES[0],RULES[1],fd,counted())["limbs"]
    print("last change on days[%d]: dwell=%s ok=%s ; budget=%s ok=%s"%(k,ev["dwell"]["value"],ev["dwell"]["ok"],ev["change_budget"]["value"],ev["change_budget"]["ok"]))

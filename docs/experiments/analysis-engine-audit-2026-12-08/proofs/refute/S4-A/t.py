import tempfile, os
from engine import paper_rules as pr
def L(txt):
    d=tempfile.mkdtemp(); p=os.path.join(d,"r.yaml"); open(p,"w").write(txt); return pr.load(p)
base="symbol: QQQ\nset_on: 2026-12-04\nreason: x\n"
def show(name,txt):
    try:
        r=L(txt); print(name,"ACCEPTED",pr.label(r),type(pr.build(r)).__name__, getattr(pr.build(r),'__dict__',{}))
    except Exception as e: print(name,"REJECTED",type(e).__name__,e)
show("trend+weeks","strategy: trend\nweeks: 26\n"+base)
show("trend_weekly+months","strategy: trend_weekly\nmonths: 6\n"+base)
show("buyhold+months","strategy: buyhold\nmonths: 6\n"+base)
show("tsmom+weeks","strategy: tsmom\nweeks: 6\n"+base)
show("trend+regimes","strategy: trend\nregimes: [up-calm]\n"+base)
show("dup","strategy: trend\nmonths: 6\nmonths: 12\n"+base)
show("010","strategy: trend\nmonths: 010\n"+base)
show("typo","strategy: trend\nmonth: 6\n"+base)

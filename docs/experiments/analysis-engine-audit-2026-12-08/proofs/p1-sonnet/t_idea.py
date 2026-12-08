from common import *
import importlib.util, io, contextlib, hashlib
spec=importlib.util.spec_from_file_location("li",ROOT+"/scripts/loop_idea.py"); li=importlib.util.module_from_spec(spec); spec.loader.exec_module(li)
tmp=tempfile.mkdtemp(dir="/tmp/engine-audit-proofs/p1-sonnet")
def run(*a):
    o=io.StringIO(); e=io.StringIO()
    with contextlib.redirect_stdout(o), contextlib.redirect_stderr(e): rc=li.main(list(a))
    return rc,o.getvalue().strip(),e.getvalue().strip()
CAND="""# Candidates

## Pending

(empty - populated by expand)

## Promoted

### [x] [score 7.0] old
- kind: product
"""
def idea(name="range_filter", day="2026-12-07", **kw):
    d={"date":day,"title":"Hold QQQ only while range is narrow","strategy_name":name,"rule":"Hold QQQ while range under 8%.","evidence":"On 9 of 12 forward days trend rules were flat.","source":None,"test":"Backtest QQQ daily bars.","test_window_end":"2024-12-02","symbols":["QQQ"]}
    d.update(kw); return d
def setup(c=CAND):
    d=tempfile.mkdtemp(dir=tmp); open(d+"/C.md","w",newline="").write(c); return d
def put(d,obj): p=d+"/idea.json"; open(p,"w").write(json.dumps(obj)); return p
d=setup(); log=d+"/log/ideas.jsonl"
print("1", run("--idea",put(d,idea()),"--log",log,"--candidates",d+"/C.md","--date","2026-12-07"))
print(open(d+"/C.md").read())
print("log:",open(log).read().strip())
# 2 same again
print("2", run("--idea",put(d,idea()),"--log",log,"--candidates",d+"/C.md","--date","2026-12-07")[:2])
# 3 cap boundaries
for day,name in [("2026-12-13","a_one"),("2026-12-14","a_two")]:
    print("3",day, run("--idea",put(d,idea(name,day)),"--log",log,"--candidates",d+"/C.md","--date",day)[:2])
# 4 hostile
d2=setup(); log2=d2+"/log/ideas.jsonl"
h=idea("evil", title="x | `y` [a](http://z.com) <b>hi</b> # h \\ ", rule="- kind: product", evidence="9 days. www.evil.com a@b.co ![i](x) &amp; ~~s~~ * _ {{x}} ·field(", source="https://x.org/a_b")
print("4", run("--idea",put(d2,h),"--log",log2,"--candidates",d2+"/C.md","--date","2026-12-07")[:2])
print("\n".join(l for l in open(d2+"/C.md").read().splitlines() if "evil" in l or "title" in l or "rationale" in l or "- rule" in l or "###" in l))
# 5 future date wedge
d3=setup(); log3=d3+"/log/ideas.jsonl"
print("5a", run("--idea",put(d3,idea("typo","2027-12-07")),"--log",log3,"--candidates",d3+"/C.md","--date","2027-12-07")[:2])
print("5b", run("--idea",put(d3,idea("real","2026-12-14")),"--log",log3,"--candidates",d3+"/C.md","--date","2026-12-14"))
# 6 candidates without trailing newline / pending last
d4=setup("# C\n\n## Pending"); print("6", run("--idea",put(d4,idea()),"--log",d4+"/l.jsonl","--candidates",d4+"/C.md","--date","2026-12-07")[:2]); print(repr(open(d4+"/C.md").read()))
# 7 name already a row but with different case/format -> dup?
d5=setup(CAND.replace("(empty - populated by expand)","### [ ] [score 5.0] t\n  - strategy name: Range_Filter\n")); 
print("7", run("--idea",put(d5,idea()),"--log",d5+"/l.jsonl","--candidates",d5+"/C.md","--date","2026-12-07")[:2])
# 8 unicode symbol
print("8", run("--idea",put(d5,idea("uni",symbols=["ＱＱＱ"])),"--log",d5+"/l2.jsonl","--candidates",d5+"/C.md","--date","2026-12-07")[:2])

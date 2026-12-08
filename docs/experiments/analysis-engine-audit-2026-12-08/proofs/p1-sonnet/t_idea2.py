exec(open(__import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "t_idea.py")).read().split("d=setup(); log=")[0])
cases=[("title","x | `y` [a](http://z.com) <b>hi</b> # h \\"),("rule","- kind: product"),("evidence","9 days. www.evil.com a@b.co ![i](x) &amp; ~~s~~ * _ {{x}} ·field("),("source","https://x.org/a_b")]
for k,v in cases:
    d2=setup(); log2=d2+"/log/ideas.jsonl"
    rc,o,e=run("--idea",put(d2,idea("evil",**{k:v})),"--log",log2,"--candidates",d2+"/C.md","--date","2026-12-07")
    print(k,rc,e[:150])
    if rc==0: print([l for l in open(d2+"/C.md").read().splitlines() if l.startswith("###") and "evil" not in l or "rationale" in l or "- rule" in l or "[score 5.0]" in l])

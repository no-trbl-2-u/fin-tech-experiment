exec(open(__import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "t_decision2.py")).read().split("# 1. strong")[0])
# refused change writes nothing
fd_w=fwd(30); fp2=w("fwd30.json",fd_w)
log3=os.path.join(tmp,"d3.jsonl"); tr3=os.path.join(tmp,"t3.jsonl")
rc,o,e=run("--log",log3,"--forward",fp2,"--trials",tr3,"--results-dir",rd,"--reason","r","--date","2026-12-20","--before",b,"--after",a)
print("refused rc",rc,e[:160]); print("files exist:",os.path.exists(log3),os.path.exists(tr3))
# corrupt log + change -> exit 2 without the bar
open(log3,"w").write("garbage\n")
rc,o,e=run("--log",log3,"--forward",fp,"--trials",tr3,"--results-dir",rd,"--reason","r","--date","2026-12-21","--before",b,"--after",a)
print("corrupt log + change rc",rc,e[:120])
# --forward-days with change
rc,o,e=run("--log",os.path.join(tmp,"d4.jsonl"),"--forward-days","0","--reason","r","--date","2026-12-21","--before",b,"--after",a,"--new-rules-tried","0","--first-count","154")
print("no forward file + change rc",rc,e[:160])

import sys, json, tempfile, copy, io, contextlib
from pathlib import Path
sys.path.insert(0,"/home/user/fin-tech-experiment/scripts"); sys.path.insert(0,"/home/user/fin-tech-experiment")
from engine import idea
import loop_idea as li
G={"date":"2026-12-07","title":"Hold QQQ narrow","strategy_name":"range_filter","rule":"Hold QQQ when range is small.","evidence":"On 9 of 12 days it was flat.","source":None,"test":"Backtest QQQ.","test_window_end":"2024-12-02","symbols":["QQQ"]}
idea.check(G)
def acc(**kw):
    d={**G,**kw}
    try: idea.loads(json.dumps(d)); return "ACCEPT"
    except idea.IdeaError as e: return "refuse:"+str(e)[:50]
print("non-ascii symbol:",acc(symbols=["ÉÉ"]), acc(symbols=["ΑΒΓ"]))
print("symbol 5 letters ok / 6:",acc(symbols=["ABCDE"]),acc(symbols=["ABCDEF"]))
print("ANT:",acc(symbols=["ANT"]))
print("date unicode digits:",acc(date="２０２６-12-07"))
print("evidence only unicode digit:",acc(evidence="Flat on ٩ days"))
print("evidence 'mode':",acc(evidence="In risk-off mode 9 days"))
print("name with newline:",acc(strategy_name="abc\n"))
print("symbols dup:",acc(symbols=["QQQ","QQQ"]))
print("symbols empty/11:",acc(symbols=[]),acc(symbols=[f"A{c}" for c in "BCDEFGHIJKL"]))
print("source empty str:",acc(source=""))
print("source False:",acc(source=False))
print("test_window_end 0001-01-01:",acc(test_window_end="0001-01-01"))
print("date == earlier than test end? date 1999:",acc(date="1999-01-01"))
print("extra field:",acc(foo=1))
print("title bool:",acc(title=True))
print("symbols tuple-ish str:",acc(symbols="QQQ"))
print("symbols [1]:",acc(symbols=[1]), acc(symbols=[["A"]]), acc(symbols=[None]))
print("bool in symbols True:",acc(symbols=[True]))
print("dup key json:", end=" ")
try: idea.loads('{"date":"2026-12-07","date":"2026-12-08"}')
except idea.IdeaError as e: print(e)
print("NaN symbol float:",acc(symbols=[float('nan')]) if False else "skip")
print("strategy_name 'regime':",acc(strategy_name="regime"),"'Regime':",acc(strategy_name="Regime"), "'trend_weekly ':", acc(strategy_name="trend_weekly "))
print("name with kill_switch:",acc(strategy_name="kill_switch_x"))
print("name 'holdout_x':",acc(strategy_name="holdout_x"))
# filing
def box():
    t=Path(tempfile.mkdtemp())
    (t/"C.md").write_text("# C\n\n## Pending\n\n(empty - populated)\n\n## Promoted\n\nx\n")
    return t
def run(t,d,day="2026-12-07"):
    (t/"i.json").write_text(json.dumps(d))
    err=io.StringIO(); out=io.StringIO()
    with contextlib.redirect_stderr(err),contextlib.redirect_stdout(out):
        rc=li.main(["--idea",str(t/"i.json"),"--log",str(t/"log"/"ideas.jsonl"),"--candidates",str(t/"C.md"),"--date",day])
    return rc,(out.getvalue()+err.getvalue()).strip()[:110]
t=box()
print(run(t,G))
print("same name again:",run(t,{**G,"date":"2026-12-20"},"2026-12-20"))
print("day+6 new name:",run(t,{**G,"strategy_name":"other","date":"2026-12-13"},"2026-12-13"))
print("day+7 new name:",run(t,{**G,"strategy_name":"other","date":"2026-12-14"},"2026-12-14"))
print((t/"C.md").read_text())
print((t/"log"/"ideas.jsonl").read_text())
# cap case: name differs by case? "Range_filter" refused. Name same different title? 
# markdown hostile
t=box()
H={**G,"title":"x\u00a0| y `z` [a](http://b) ![i](x) www.evil.com a@b.c","rule":"- kind: product","evidence":"9 # heading \u00b7 field \u00b7 x","test":"1. foo <b>x</b> &amp;"}
print(run(t,H)); print((t/"C.md").read_text()[:900])

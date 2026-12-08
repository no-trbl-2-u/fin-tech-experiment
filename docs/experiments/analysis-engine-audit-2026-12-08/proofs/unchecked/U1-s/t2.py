exec(open("t1.py").read().split("for fr in")[0])
tmp=pathlib.Path(tempfile.mkdtemp()); led=Ledger(tmp/"l.jsonl")
br=SimBroker(10000,limits,costs,led,fractional=False)
curve=run_multi(Sw(),{"SPY":A,"QQQ":B},br,led,D[0],D[-1],fractional=False)
print("cash",br.cash(),"pos",br.positions(),"eq",br.equity())
for r in led:
    if r["kind"] in("fill","refusal","note"): print("  ",r["kind"],{k:v for k,v in r["payload"].items() if k in("symbol","side","qty","price","reasons","msg","sized_qty","date")})

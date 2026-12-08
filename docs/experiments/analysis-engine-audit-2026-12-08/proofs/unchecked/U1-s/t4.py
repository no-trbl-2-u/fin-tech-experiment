exec(open("t1.py").read().split("D=days(8)")[0])
D=days(6)   # Mon..Fri, then Mon
def mk(sym):
    return [Bar(sym,d,100.0,100.0,100.0,100.0,1e6,datetime(d.year,d.month,d.day,21,tzinfo=timezone.utc)) for d in D]
class Cash:
    def target_weights(self,b,c): return {"SPY":0.0,"QQQ":0.0}
rates={d:0.0001 for d in D}
tmp=pathlib.Path(tempfile.mkdtemp()); led=Ledger(tmp/"l.jsonl")
br=SimBroker(10000,limits,costs,led,cash_rate=rates)
curve=run_multi(Cash(),{"SPY":mk("SPY"),"QQQ":mk("QQQ")},br,led,D[0],D[-1])
print([ (p.date.isoformat(),round(p.equity,4)) for p in curve]); print("interest",br.interest, "expect",10000*(1.0001**5-1), D)

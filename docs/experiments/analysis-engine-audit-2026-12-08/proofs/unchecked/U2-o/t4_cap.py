exec(open(__import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)),"t1_broker.py")).read().split("print(\"days\"")[0])
import engine.broker as eb
LIM2 = relaxed_limits(allowed_asset_classes=["us_equity","us_option"], max_position_pct=1)
t=tempfile.mkdtemp()
b=SimBroker(100000, LIM2, costs(), Ledger(os.path.join(t,"l.jsonl")), options=OPTS)
for i in range(7): day_run(b,i)
def go(b):
    out=[]
    for s in ("SPY240315C00098000","SPY 240315C00098000","SPY  240315C00098000","spy240315c00098000"):
        out.append((s, b.submit(Order(s,"buy",2,asset_class="us_option",signal_date=D[6]))))
    out.append(("compact again", b.submit(Order("SPY240315C00098000","buy",2,asset_class="us_option",signal_date=D[6]))))
    return out
for s,r in day_run(b,7,go): print(repr(s), type(r).__name__, getattr(r,"reasons",""))
tot=sum(b.positions().values()); print("positions", b.positions(), "contracts", tot, "value", tot*100*4.0, "cap 1% equity ~", b.equity()*0.01)

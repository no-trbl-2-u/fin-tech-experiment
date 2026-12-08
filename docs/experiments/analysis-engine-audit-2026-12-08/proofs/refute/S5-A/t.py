import tempfile, os, types
from engine.alpaca_adapter import AlpacaPaperBroker
from engine.governor import load_limits
from engine.ledger import Ledger
from engine.safety import Safety
from engine.broker import Order
R="/home/user/fin-tech-experiment"
lim=load_limits(R+"/config/limits.yaml")
class C:
    def __init__(s,eq,last,pos=None): s.eq,s.last,s.pos=eq,last,pos or {}
    def get_account(s): return types.SimpleNamespace(equity=str(s.eq),cash=str(s.eq),last_equity=str(s.last))
    def get_all_positions(s): return [types.SimpleNamespace(symbol=k,qty=v) for k,v in s.pos.items()]
    def submit_order(s,order_data): return types.SimpleNamespace(id="x",status="accepted",filled_qty="0",filled_avg_price=None)
def run(eq,last,qty,sym="SPY"):
    d=tempfile.mkdtemp(); led=Ledger(d+"/l.jsonl")
    b=AlpacaPaperBroker(led,lim,2000.0,client=C(eq,last),env={"APCA_API_KEY_ID":"k","APCA_API_SECRET_KEY":"s"},stop_path=d+"/STOP",safety=Safety(led,lim))
    st=b._gov_state()
    o=Order(symbol=sym,side="buy",qty=qty,est_price=500.0,asset_class="us_equity",order_type="market")
    r=b.submit(o); return st, (getattr(r,"source",None), getattr(r,"reasons",None)), os.listdir(d)
# slice lost 100% ($2000) from 100k account
for eq,last in [(98000,100000),(100000-1000,100000)]:
    st,res,files=run(eq,last,2)
    print(eq,"loss",st["cumulative_loss_usd"],"today",st["today_loss_usd"],"derisk",st["derisk"],res,[f for f in files if "latch" in f])
# oversize 50x: buy $100k SPY / $24k of non-ETF
print(run(100000,100000,200)[1], run(100000,100000,48,"XYZ")[1])

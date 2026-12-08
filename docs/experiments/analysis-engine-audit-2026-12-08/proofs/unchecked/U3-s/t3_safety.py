import os, shutil, tempfile
from engine.ledger import Ledger
from engine.safety import Safety, HALT, PERMANENT_STOP
from engine.governor import check
limits=dict(permanent_stop_usd=600,mode="paper",armed=False,allow_short=False,allowed_asset_classes=["us_equity"],
 blocked_symbols=[],max_position_pct=100,max_orders_per_day=10,daily_loss_stop_pct=50,max_order_pct=100,index_etf_symbols=["SPY"])
A=tempfile.mkdtemp(); B=tempfile.mkdtemp()
la=Ledger(os.path.join(A,"ledger.jsonl")); s=Safety(la,limits)
print("run1 equity 2000:",s.observe(2000.0,0.0))
r=s.observe(1500.0,500.0)            # 25% below peak -> halt
print("run2 equity 1500:",r)
print("latch files A:",sorted(f for f in os.listdir(A) if "latch" in f))
# CI persists only ledger.jsonl (paper-run.yml persist-ledger): copy it to a fresh dir
shutil.copy(os.path.join(A,"ledger.jsonl"),os.path.join(B,"ledger.jsonl"))
shutil.copy(os.path.join(A,"ledger.jsonl.head"),os.path.join(B,"ledger.jsonl.head"))
lb=Ledger(os.path.join(B,"ledger.jsonl")); s2=Safety(lb,limits)
print("ledger has latch note:",any(r["kind"]=="note" and r["payload"].get("msg")=="safety_latch_set" for r in lb))
r3=s2.observe(1900.0,100.0)          # recovered to 5% below peak
print("run3 (fresh dir, same ledger) equity 1900:",r3)
# same run with the latch file kept
r4=s.observe(1900.0,100.0)
print("run3 (latch kept) equity 1900:",r4)

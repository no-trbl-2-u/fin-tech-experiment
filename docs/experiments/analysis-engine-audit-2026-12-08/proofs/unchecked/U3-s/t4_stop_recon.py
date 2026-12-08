import os, tempfile, math
from engine.stop import is_stopped
from engine.ledger import Ledger
from engine.reconcile import reconcile, record_starting_cash
d=tempfile.mkdtemp()
p=os.path.join(d,"STOP")
print("absent:",is_stopped(p))
open(p,"w").close(); print("file:",is_stopped(p)); os.remove(p)
os.mkdir(p); print("dir:",is_stopped(p)); os.rmdir(p)
os.symlink(os.path.join(d,"nowhere"),p); print("dangling symlink (lexists=%s):"%os.path.lexists(p),is_stopped(p))
os.remove(p)
print("empty:",is_stopped(""),"nul:",is_stopped("a\0b"),"None:",is_stopped(None),"parent missing:",is_stopped(os.path.join(d,"x","STOP")))
# reconcile
led=Ledger(os.path.join(d,"l.jsonl")); record_starting_cash(led,2000)
led.append("fill",{"symbol":"SPY","side":"buy","qty":2.0,"price":500.0,"fee":0.0})
r=reconcile(led,{"SPY":2.0},1000.0,0.01,record=False); print("exact:",r.ok)
r=reconcile(led,{"SPY":2.0},float("nan"),0.01,record=False); print("broker cash NaN ->ok:",r.ok,r.differences)
r=reconcile(led,{"SPY":2.0},900.0,float("nan"),record=False); print("tolerance NaN, cash off 100 ->ok:",r.ok)
r=reconcile(led,{"SPY":2.0},900.0,-1,record=False); print("neg tolerance:",r.ok)
r=reconcile(led,{"SPY":2.0000009},1000.0,0.01,record=False); print("qty off 9e-7:",r.ok)
r=reconcile(led,{"SPY":2.0,"QQQ":float("nan")},1000.0,0.01,record=False); print("broker holds QQQ NaN ->ok:",r.ok)
r=reconcile(led,{"SPY":1.0},1000.0,0.01,record=False); print("qty off 1:",r.ok,r.differences)

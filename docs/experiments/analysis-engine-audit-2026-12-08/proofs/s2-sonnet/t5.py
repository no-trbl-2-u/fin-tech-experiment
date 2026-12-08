import os, tempfile
from common import *
from engine.stop import is_stopped
d=tempfile.mkdtemp()
os.symlink(os.path.join(d,"nowhere"), os.path.join(d,"STOP"))
print("dangling symlink STOP ->", is_stopped(os.path.join(d,"STOP")), "(lexists:", os.path.lexists(os.path.join(d,"STOP")),")")
# tax: loss then gain across years nets
b, led = mk()
b._realised=-100.0; print(b.tax_report())
b2,_=mk(cash_rate={D1:0.0}); b2._realised=-100.0; b2._interest=100.0; print(b2.tax_report())

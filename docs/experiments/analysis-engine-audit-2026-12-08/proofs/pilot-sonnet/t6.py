import sys,os,tempfile; sys.path[:0]=['tests','.']
from engine import data
from datetime import date,datetime,timezone,timedelta
def w(txt):
    p=os.path.join(tempfile.mkdtemp(),'x.csv'); open(p,'w').write(txt); return p
H="date,open,high,low,close,volume\n"
# high<low, open outside range
b=data.load_bars_csv(w(H+"2020-01-02,100,90,110,200,5\n2020-01-03,100,101,99,100,5\n"))
print('accepted incoherent bar:',b[0].open,b[0].high,b[0].low,b[0].close)
for name,t in [('dup',H+"2020-01-02,1,1,1,1,1\n2020-01-02,1,1,1,1,1\n"),('desc',H+"2020-01-03,1,1,1,1,1\n2020-01-02,1,1,1,1,1\n"),
  ('nan',H+"2020-01-02,1,1,1,nan,1\n"),('hdr',"Date,open,high,low,close,volume\n2020-01-02,1,1,1,1,1\n"),('hdr2',"date,open,high,low,close,adj,volume\n"),
  ('empty',H)]:
    try: print(name,len(data.load_bars_csv(w(t)))); 
    except Exception as e: print(name,type(e).__name__,e)
# gate
bars=b
g=data.ClockGate(bars)
k=bars[0].known_at; print(k)
print(len(g.visible(k-timedelta(seconds=1))),len(g.visible(k)))
try: g.visible(datetime(2020,1,3))
except Exception as e: print(type(e).__name__)
# crypto clock
c=data.SessionClock(asset_class='crypto'); print(c.close(date(2020,1,4)), c.close(date(2020,1,5)))
# rate loader
r=data.load_rate_csv(w("date,rf\n2020-01-02,0.0001\n2025-01-02,0.0001\n")); print(r)
# tuning loader clamp
t=data.load_tuning_bars(w(H+"2024-12-02,1,1,1,1,1\n2024-12-03,1,1,1,1,1\n")); print([x.date for x in t])
# DST check of fallback
cl=data.SessionClock(use_calendar=False)
print(cl.close(date(2020,3,6)),cl.close(date(2020,3,9)))
